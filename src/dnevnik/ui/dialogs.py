"""Forme: firma, pošiljka (nova, izmena, kopija), kurirska služba, primalac, promena statusa."""

from __future__ import annotations

from datetime import date

import wx

from dnevnik.dates import DateError
from dnevnik.db.models import Company, Courier, DeliveryStatus, PickupStatus, PostagePayer, Recipient, RecipientKind
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.money import MoneyError, format_amount, parse_amount
from dnevnik.services import ValidationError, pricing
from dnevnik.services.companies import (
    CompanyInput,
    company_to_input,
    create_company,
    list_companies,
    update_company,
)
from dnevnik.services.couriers import CourierInput, courier_to_input, create_courier, list_couriers, update_courier
from dnevnik.services.recipients import (
    find_recipient,
    returned_counts,
    RecipientInput,
    create_recipient,
    recipient_addresses,
    recipient_label,
    recipient_to_input,
    search_recipients,
    update_recipient,
)
from dnevnik.services.places import suggest_places
from dnevnik.services.settings import get_setting, set_setting
from dnevnik.services.shipments import ShipmentInput, create_shipment, sent_on_pickup, update_shipment
from dnevnik.services.tracking import compact, format_digit_count, recognize_courier
from dnevnik.ui.appearance import error_text
from dnevnik.ui.widgets import DateField, SuggestionPopup, date_row, screen_area


def show_errors(parent: wx.Window, errors: list[str]) -> None:
    wx.MessageBox("\n".join(errors), tr("Proverite unete podatke"), wx.OK | wx.ICON_WARNING, parent)


def confirm(parent: wx.Window, message: str, title: str = tr("Potvrda")) -> bool:
    """Pitanje Da/Ne; podrazumevano je „Ne“ da slučajan Enter ništa ne promeni."""
    return wx.MessageBox(message, title, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent) == wx.YES


open_file = wx.LaunchDefaultApplication  # zamenjivo u testovima


def offer_open(parent: wx.Window, path, message: str, title: str) -> bool:
    """Posle snimanja izveštaja pita da li da se fajl otvori; True ako je otvoren."""
    if not confirm(parent, tr("{0}\n{1}\n\nDa li želite da ga otvorite?", message, path), title):
        return False
    if open_file(str(path)):
        return True
    wx.MessageBox(tr("Fajl nije otvoren — na računaru nema programa za ovu vrstu fajla.\n{0}", path),
                  title, wx.OK | wx.ICON_WARNING, parent)
    return False


def _value(ctrl: wx.Window):
    if isinstance(ctrl, (wx.Choice, wx.RadioBox)):
        return ctrl.GetSelection()
    if hasattr(ctrl, "GetValue"):
        return ctrl.GetValue()
    return None


class _FormDialog(wx.Dialog):
    """Zajednički raspored: oznake levo, polja desno; Enter prelazi na sledeće polje.

    Podaci se čuvaju u bazu odmah pri potvrdi forme. Ako se forma zatvori sa izmenama koje nisu
    sačuvane, program pita da li ih treba odbaciti.
    """

    def __init__(self, parent, title: str):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        # Polja su u delu koji se pomera (skroluje) ako forma ne staje na manji ekran; dugmad su uvek vidljiva.
        self.panel = wx.ScrolledWindow(self, style=wx.VSCROLL)
        self.panel.SetScrollRate(0, 12)
        self.form = wx.FlexGridSizer(cols=2, vgap=8, hgap=12)
        self.form.AddGrowableCol(1, 1)
        self._fields: list[wx.Window] = []
        self._snapshot: list = []
        self.place_suggestions: SuggestionPopup | None = None
        self.Bind(wx.EVT_CHAR_HOOK, self._on_char_hook)
        self.Bind(wx.EVT_CLOSE, self._on_close)

    def add_field(self, label: str, ctrl: wx.Window, row: wx.Sizer | None = None) -> wx.Window:
        """Dodaje red forme; `row` je opcioni sizer sa više kontrola (fokus i Enter idu na `ctrl`)."""
        text = wx.StaticText(self.panel, label=label)
        self.form.Add(text, 0, wx.ALIGN_CENTER_VERTICAL)
        self.form.Add(row if row is not None else ctrl, 1, wx.EXPAND)
        self._fields.append(ctrl)
        ctrl.label_ctrl = text
        return ctrl

    def show_field(self, ctrl: wx.Window, show: bool) -> None:
        """Prikazuje ili sakriva red forme (natpis i polje)."""
        if ctrl.IsShown() == show:
            return
        ctrl.Show(show)
        ctrl.label_ctrl.Show(show)
        if hasattr(ctrl, "calendar_button"):  # ostajalo je samo dugme „Kalendar…“ (1.2.10, 1.2.11)
            ctrl.calendar_button.Show(show)
        self.panel.Layout()
        self.panel.FitInside()

    def finish_layout(self, ok_label: str, width: int = 480) -> None:
        buttons = wx.StdDialogButtonSizer()
        self.ok_button = wx.Button(self, wx.ID_OK, ok_label)
        self.ok_button.SetDefault()
        buttons.AddButton(self.ok_button)
        cancel = wx.Button(self, wx.ID_CANCEL, tr("Otkaži"))
        buttons.AddButton(cancel)
        buttons.Realize()
        self.ok_button.Bind(wx.EVT_BUTTON, self._on_ok)
        cancel.Bind(wx.EVT_BUTTON, lambda e: self.cancel())
        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(self.form, 1, wx.EXPAND | wx.ALL, 16)
        self.panel.SetSizer(outer)
        natural = outer.CalcMin()
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.panel, 1, wx.EXPAND)
        sizer.Add(buttons, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 16)
        # Visina: cela forma ako staje na ekran, inače koliko staje (ostatak se skroluje).
        area = screen_area(self.GetParent() or self)
        buttons_h = buttons.CalcMin().height + 16
        frame_h = 60  # naslovna traka i ivice prozora
        panel_h = min(natural.height, area.height - buttons_h - frame_h - 20)
        width = max(self.FromDIP(width), natural.width + 20)
        width = min(width, area.width - 20)
        self.panel.SetMinSize((width, panel_h))
        self.SetSizerAndFit(sizer)
        self.panel.SetVirtualSize(natural)
        self.SetMinSize((min(width, self.FromDIP(420)), min(self.GetSize().height, self.FromDIP(320))))
        self.CentreOnParent()
        if self._fields:
            self._fields[0].SetFocus()
        self.take_snapshot()

    def take_snapshot(self) -> None:
        self._snapshot = [_value(c) for c in self._fields]

    def is_dirty(self) -> bool:
        return [_value(c) for c in self._fields] != self._snapshot

    def cancel(self) -> bool:
        """Zatvara formu bez čuvanja; ako ima nesačuvanih izmena, prvo pita. Vraća True ako je zatvorena."""
        if self.is_dirty() and not confirm(
            self, tr("Uneti podaci nisu sačuvani. Da li želite da ih odbacite?"), tr("Odbaciti izmene?")
        ):
            return False
        if self.IsModal():
            self.EndModal(wx.ID_CANCEL)
        return True

    def _on_close(self, event) -> None:
        if self.IsModal():
            self.cancel()
        else:
            event.Skip()

    def add_place_suggestions(self, field: wx.TextCtrl, db: Database) -> None:
        """Predlozi za „Mesto“ dok se kuca: ranije upisana mesta i poštanski brojevi („160“ → „16000 Leskovac“).
        Poziva se posle popunjavanja polja (programsko popunjavanje ne sme da otvori listu)."""

        def fetch(text: str) -> list[tuple[str, str]]:
            with db.session() as s:
                return [(place, place) for place in suggest_places(s, text)]

        def pick(place: str) -> None:
            field.ChangeValue(place)
            field.SetInsertionPointEnd()

        self.place_suggestions = SuggestionPopup(field, fetch, pick)
        self.place_suggestions.accept()  # već upisano mesto
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy_places)

    def _on_destroy_places(self, event) -> None:
        if event.GetEventObject() is self and self.place_suggestions is not None:
            self.place_suggestions.destroy()
        event.Skip()

    def handle_special_key(self, key: int, focused: wx.Window) -> bool:
        """Forme mogu da presretnu taster pre opšte obrade (npr. lista predloga)."""
        popup = self.place_suggestions
        if popup is not None and (focused is popup.field or focused is popup.listbox):
            return popup.handle_key(key)
        return False

    def _on_char_hook(self, event: wx.KeyEvent) -> None:
        key = event.GetKeyCode()
        focused = wx.Window.FindFocus()
        if self.handle_special_key(key, focused):
            return
        if key == wx.WXK_ESCAPE:
            self.cancel()
            return
        if key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and focused in self._fields:
            idx = self._fields.index(focused)
            if idx == len(self._fields) - 1:
                self._on_ok(None)
            else:
                self._fields[idx + 1].SetFocus()
            return
        event.Skip()

    def _on_ok(self, _event) -> None:
        if self.save():
            self.EndModal(wx.ID_OK)

    def save(self) -> bool:
        """Čuva podatke iz forme; vraća False (i prikazuje greške) ako validacija ne prođe."""
        raise NotImplementedError("save() implementira svaka forma")


# --- firma -------------------------------------------------------------------
class CompanyDialog(_FormDialog):
    def __init__(self, parent, db: Database, company_id: int | None = None):
        super().__init__(parent, tr("Nova firma") if company_id is None else tr("Izmena firme"))
        self.db = db
        self.company_id = company_id
        self.created_id: int | None = None
        p = self.panel
        self.name = self.add_field(tr("Naziv *"), wx.TextCtrl(p))
        self.pib = self.add_field("PIB", wx.TextCtrl(p))
        self.mb = self.add_field(tr("Matični broj"), wx.TextCtrl(p))
        self.address = self.add_field(tr("Adresa"), wx.TextCtrl(p))
        self.city = self.add_field(tr("Mesto"), wx.TextCtrl(p))
        self.phone = self.add_field(tr("Telefon"), wx.TextCtrl(p))
        self.email = self.add_field("E-mail", wx.TextCtrl(p))
        self.note = self.add_field(tr("Napomena"), wx.TextCtrl(p))
        if company_id is not None:
            with db.session() as s:
                d = company_to_input(s.get(Company, company_id))
            for ctrl, value in ((self.name, d.name), (self.pib, d.pib), (self.mb, d.registration_number),
                                (self.address, d.address), (self.city, d.city), (self.phone, d.phone),
                                (self.email, d.email), (self.note, d.note)):
                ctrl.SetValue(value)
        self.finish_layout(tr("Sačuvaj firmu"))

    def save(self) -> bool:
        data = CompanyInput(
            name=self.name.GetValue(), pib=self.pib.GetValue(), registration_number=self.mb.GetValue(),
            address=self.address.GetValue(), city=self.city.GetValue(), phone=self.phone.GetValue(),
            email=self.email.GetValue(), note=self.note.GetValue(),
        )
        try:
            with self.db.session() as s:
                if self.company_id is None:
                    self.created_id = create_company(s, data).id
                else:
                    update_company(s, self.company_id, data)
                    self.created_id = self.company_id
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True


# --- pošiljka ----------------------------------------------------------------
def _article_choices(db: Database, text: str) -> list[tuple[str, int]]:
    from dnevnik.services.articles import article_label, search_articles

    with db.session() as s:
        return [(article_label(a), a.id) for a in search_articles(s, text, limit=8)]


class PackageDialog(_FormDialog):
    """Jedan paket pošiljke (1.2.12, zahtev vlasnika): težina, cena ako je nema u cenovniku i jedan ili više artikala."""

    def __init__(self, parent, db: Database, courier_id: int | None, number: int,
                 package: pricing.Package | None = None, article_codes: dict[str, str] | None = None):
        super().__init__(parent, tr("{0}. paket", number))
        self.db, self.courier_id, self.number = db, courier_id, number
        self.package = package
        self.article_codes = {} if article_codes is None else article_codes  # naziv → šifra (deli se sa pošiljkom)
        self.articles: list[str] = list(package.articles) if package else []
        self._auto_weight_g: int | None = None  # težina koju je program sabrao iz izabranih artikala
        p = self.panel
        self.weight = self.add_field(tr("Težina (kg) *"), wx.TextCtrl(p))
        self.price = wx.TextCtrl(p, size=self.FromDIP(wx.Size(110, -1)))
        self.price_info = wx.StaticText(p)
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.price, 0, wx.RIGHT, 8)
        row.Add(self.price_info, 1, wx.ALIGN_CENTER_VERTICAL)
        self.add_field(tr("Cena (RSD)"), self.price, row)
        self.article = wx.TextCtrl(p)
        self.article.SetHint(tr("kucajte šifru ili naziv, pa izaberite"))
        add = wx.Button(p, label=tr("Dodaj artikal"))
        add.Bind(wx.EVT_BUTTON, lambda _e: self.add_article())
        self.remove_btn = wx.Button(p, label=tr("Ukloni"))
        self.remove_btn.Bind(wx.EVT_BUTTON, lambda _e: self.remove_article())
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.article, 1, wx.RIGHT, 6)
        row.Add(add, 0)
        self.add_field(tr("Artikal"), self.article, row)
        self.list = wx.ListBox(p, size=self.FromDIP(wx.Size(-1, 110)))
        column = wx.BoxSizer(wx.VERTICAL)
        column.Add(self.list, 1, wx.EXPAND | wx.BOTTOM, 4)
        column.Add(self.remove_btn, 0)
        self.form.Add(wx.StaticText(p, label=tr("Artikli u paketu")), 0, wx.TOP, 4)
        self.form.Add(column, 1, wx.EXPAND)
        if package:
            self.weight.ChangeValue(pricing.format_weight(package.weight_g))
            self.price.ChangeValue("" if package.price is None else format_amount(package.price))
        self.weight.Bind(wx.EVT_TEXT, lambda _e: self._update_price())
        self.suggestions = SuggestionPopup(self.article, lambda text: _article_choices(db, text), self.pick_article)
        self.suggestions.MIN_CHARS = 1
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)
        self._show_articles()
        self._update_price()
        self.finish_layout(tr("Sačuvaj paket"), width=520)

    def _on_destroy(self, event) -> None:
        if event.GetEventObject() is self:
            self.suggestions.destroy()
        event.Skip()

    def _update_price(self) -> None:
        """Pored cene piše koliko je po cenovniku (prazno polje = ta cena)."""
        try:
            grams = pricing.parse_weight(self.weight.GetValue())
        except ValueError:
            grams = None
        with self.db.session() as s:
            result = pricing.price_for(s, self.courier_id, pricing.PACKAGE, grams)
        self.price_info.SetLabel(tr("prazno = po cenovniku: {0}", format_amount(result.price)) if result.price is not None
                                 else result.message)
        self.panel.Layout()

    def _show_articles(self) -> None:
        self.list.Set(self.articles)
        self.remove_btn.Enable(bool(self.articles))

    def pick_article(self, article_id: int) -> None:
        """Dodaje artikal sa spiska; težina paketa se sabira iz artikala dok je korisnik sam ne upiše."""
        from dnevnik.db.models import Article

        with self.db.session() as s:
            a = s.get(Article, article_id)
            name, weight_g = a.name, a.weight_g
            self.article_codes[" ".join(name.split())] = a.code
        self.articles.append(name)
        self._show_articles()
        self.article.ChangeValue("")
        text = self.weight.GetValue().strip()
        if weight_g and (not text or text == pricing.format_weight(self._auto_weight_g)):
            self._auto_weight_g = (self._auto_weight_g or 0 if text else 0) + weight_g
            self.weight.ChangeValue(pricing.format_weight(self._auto_weight_g))
            self._update_price()
        self.article.SetFocus()

    def add_article(self) -> bool:
        """„Dodaj artikal“ ili Enter: tačna šifra bira artikal sa spiska, a drugi tekst se dodaje kakav jeste."""
        from dnevnik.services.articles import find_by_code

        text = " ".join(self.article.GetValue().split())
        if not text:
            return False
        self.suggestions.hide()
        with self.db.session() as s:
            found = find_by_code(s, text)
            found_id = found.id if found is not None else None
        if found_id is not None:
            self.pick_article(found_id)
        else:
            self.articles.append(text)
            self._show_articles()
            self.article.ChangeValue("")
        return True

    def remove_article(self) -> None:
        if self.articles:
            idx = self.list.GetSelection()
            del self.articles[idx if 0 <= idx < len(self.articles) else -1]
            self._show_articles()

    def take_snapshot(self) -> None:
        super().take_snapshot()
        self._articles_snapshot = list(self.articles)

    def is_dirty(self) -> bool:
        return super().is_dirty() or self.articles != self._articles_snapshot

    def handle_special_key(self, key: int, focused: wx.Window) -> bool:
        if focused is self.article or focused is self.suggestions.listbox:
            if self.suggestions.handle_key(key):
                return True
            if key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
                return self.add_article()  # Enter u praznom polju čuva paket (poslednje polje forme)
        return super().handle_special_key(key, focused)

    def save(self) -> bool:
        self.add_article()  # ukucan, a još nedodat artikal
        try:
            grams = pricing.parse_weight(self.weight.GetValue())
            price = pricing.parse_price(self.price.GetValue(), self.number)
        except ValueError as err:
            show_errors(self, [str(err)])
            return False
        self.package = pricing.Package(grams, price, tuple(self.articles))
        return True


class ShipmentDialog(_FormDialog):
    """Nova pošiljka, izmena (shipment_id) ili kopija (initial bez shipment_id)."""

    def __init__(self, parent, db: Database, active_company_id: int | None,
                 shipment_id: int | None = None, initial: ShipmentInput | None = None):
        if shipment_id is not None:
            title = tr("Izmena pošiljke")
        elif initial is not None:
            title = tr("Nova pošiljka (kopija)")
        else:
            title = tr("Nova pošiljka")
        super().__init__(parent, title)
        self.db = db
        self.shipment_id = shipment_id
        self.saved_id: int | None = None
        self.recipient_id: int | None = initial.recipient_id if initial else None
        self._addresses: list[tuple[str, str]] = []
        self._saved_packages = 0
        p = self.panel
        keep_company = initial.company_id if initial else None
        keep_courier = initial.courier_id if initial else None
        with db.session() as s:
            self.companies = [(c.id, c.name) for c in list_companies(s, include_archived=True)
                              if not c.is_archived or c.id == keep_company]
            self.couriers = [(c.id, c.name, c.prefixes, c.number_format, c.example)
                             for c in list_couriers(s, only_active=False) if c.is_active or c.id == keep_courier]

        self.company = self.add_field(tr("Firma pošiljalac *"), wx.Choice(p, choices=[n for _i, n in self.companies]))
        ids = [i for i, _n in self.companies]
        wanted = keep_company if initial else active_company_id
        self.company.SetSelection(ids.index(wanted) if wanted in ids else 0)
        self.courier = self.add_field(tr("Kurirska služba *"), wx.Choice(p, choices=[c[1] for c in self.couriers]))
        # Nova pošiljka: poslednji kurir koji je korisnik izabrao (1.1.7), inače prvi na spisku.
        last = None if initial else _last_courier(db)
        courier_ids = [c[0] for c in self.couriers]
        self.courier.SetSelection(courier_ids.index(last) if last in courier_ids else 0)
        # Datum slanja = kada je kurir preuzeo: prazan pri unosu, upisuje se uz „Kurir preuzeo“ (može i ručno).
        self.sent = DateField(p, initial.sent_date if initial else None, allow_empty=True)
        self.sent.SetHint(tr("upisuje se kad kurir preuzme"))
        self.created: DateField | None = None
        if shipment_id is not None:
            self.created = DateField(p, initial.created_date)
            self.add_field(tr("Datum unosa"), self.created, date_row(p, self.created))
        self.add_field(tr("Datum slanja"), self.sent, date_row(p, self.sent))
        self.recipient = wx.TextCtrl(p)
        # Raniji povrati primaoca (1.2.4, zahtev vlasnika): samo obaveštenje, vidi se kad ih ima.
        self.returns_info = wx.StaticText(p, label=tr("Ranije vraćeno: {0} od {1} pošiljaka", 0, 0))
        self.returns_info.SetForegroundColour(error_text())
        recipient_column = wx.BoxSizer(wx.VERTICAL)
        recipient_column.Add(self.recipient, 0, wx.EXPAND)
        recipient_column.Add(self.returns_info, 0, wx.TOP, 4)
        self.add_field(tr("Primalac *"), self.recipient, recipient_column)
        self.recipient.SetHint(tr("kucajte ime, telefon ili PIB — program nudi ranije primaoce"))
        self.kind = self.add_field(
            tr("Vrsta primaoca"), wx.RadioBox(p, choices=[RecipientKind.PERSON.label, RecipientKind.COMPANY.label])
        )
        self.pib = self.add_field("PIB", wx.TextCtrl(p))  # vidi se samo za pravno lice
        self.pib.SetHint(tr("9 cifara"))
        self.phone = self.add_field(tr("Telefon"), wx.TextCtrl(p))
        self.address = self.add_field(tr("Adresa"), wx.ComboBox(p, style=wx.CB_DROPDOWN))
        self.city = self.add_field(tr("Mesto"), wx.TextCtrl(p))
        self.article = self.add_field(tr("Artikal"), wx.TextCtrl(p))
        self.article.SetHint(tr("kucajte šifru ili naziv — program nudi artikle iz spiska (Šifarnici → Artikli)"))
        # Vrsta pošiljke: „Pojedinačni paket“ + težina, posebne stavke iz cenovnika kurira i osnovne vrste (i kad
        # kurir nema cenovnik). Poštarina se upiše iz cenovnika; ručno upisana poštarina važi samo za tu pošiljku i
        # program je više ne prepisuje (dugme „Vrati“ vraća cenu iz cenovnika) — zahtevi vlasnika 2026-12-10.
        self.package = self.add_field(tr("Vrsta pošiljke"), wx.Choice(p))
        self.price_info = wx.StaticText(p, label="")
        # Pojedinačni paket: pošiljka može imati više paketa — upiše se težina, „Dodaj paket“ (ili Enter), a ispod
        # spiska je ukupna težina (zahtev vlasnika 2026-12-10). Vidi se samo za „Pojedinačni paket“.
        self.packages_box = wx.Panel(p)
        box = self.packages_box
        self.weight = wx.TextCtrl(box, size=self.FromDIP(wx.Size(80, -1)))
        self.weight.SetHint("kg")
        # Cena baš za taj paket, kad je nema u cenovniku (1.2.12); ukupna poštarina i dalje može da se upiše ručno.
        self.package_price = wx.TextCtrl(box, size=self.FromDIP(wx.Size(100, -1)))
        self.package_price.SetHint(tr("cena (RSD)"))
        self.package_price.SetToolTip(tr("Cena ovog paketa; prazno = iz cenovnika kurira"))
        self.add_package_btn = wx.Button(box, label=tr("Dodaj paket"))
        self.add_package_btn.SetToolTip(tr("Uz praznu težinu otvara prozor za paket: težina, cena i artikli"))
        self.edit_package_btn = wx.Button(box, label=tr("Izmeni paket…"))
        self.remove_package_btn = wx.Button(box, label=tr("Ukloni"))
        self.package_list = wx.ListBox(box, size=self.FromDIP(wx.Size(-1, 74)))
        self.total_weight = wx.StaticText(box, label="")
        self.total_weight.SetFont(self.total_weight.GetFont().Bold())
        entry = wx.BoxSizer(wx.HORIZONTAL)
        entry.Add(self.weight, 0, wx.RIGHT, 6)
        entry.Add(self.package_price, 0, wx.RIGHT, 6)
        entry.Add(self.add_package_btn, 0, wx.RIGHT, 6)
        entry.Add(self.edit_package_btn, 0, wx.RIGHT, 6)
        entry.Add(self.remove_package_btn, 0)
        column = wx.BoxSizer(wx.VERTICAL)
        column.Add(entry, 0, wx.BOTTOM, 4)
        column.Add(self.package_list, 0, wx.EXPAND | wx.BOTTOM, 4)
        column.Add(self.total_weight, 0)
        box.SetSizer(column)
        self.add_field(tr("Paketi"), box)
        self.packages: list[pricing.Package] = []
        self._next_article = ""  # izabran artikal bez težine: ide u sledeći dodati paket
        self.article_codes: dict[str, str] = {}  # naziv → šifra, za artikle izabrane sa spiska
        self._article_auto = ""  # polje Artikal koje je program složio od artikala iz paketa
        # Ostale vrste (npr. „Putnička guma“): koliko komada; cena iz cenovnika se množi (1.2.12, zahtev vlasnika).
        self.count = self.add_field(tr("Broj paketa (komada)"), wx.TextCtrl(p, value="1"))
        self.payer = self.add_field(
            tr("Poštarinu plaća"), wx.RadioBox(p, choices=[
                PostagePayer.SENDER.label, PostagePayer.RECIPIENT.label, tr("Kurir (kasni ili greška)")])
        )
        self.postage = wx.TextCtrl(p)
        self.restore_price_btn = wx.Button(p, label=tr("Vrati"), style=wx.BU_EXACTFIT)
        self.restore_price_btn.SetToolTip(tr("Upiši poštarinu iz cenovnika kurira"))
        self.restore_price_btn.Hide()
        self.price_suggested = None  # cena iz cenovnika za izabranu vrstu i pakete (ili None)
        self._price_message = ""
        self._auto_postage: str | None = None  # poslednja poštarina koju je upisao program
        self.postage_manual = False  # korisnik je sam upisao poštarinu: program je ne menja
        postage_row = wx.BoxSizer(wx.HORIZONTAL)
        postage_row.Add(self.postage, 1, wx.RIGHT, 8)
        postage_row.Add(self.price_info, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        postage_row.Add(self.restore_price_btn, 0, wx.ALIGN_CENTER_VERTICAL)
        self.add_field(tr("Poštarina (RSD) *"), self.postage, postage_row)
        self.cod = self.add_field(tr("Otkup (RSD)"), wx.TextCtrl(p))
        # Za kurire sa zadatim početkom broja (City Express: 688001/002/005) bira se početak, a kuca ostatak.
        self.prefix = wx.Choice(p)
        self.tracking = wx.TextCtrl(p)
        tracking_row = wx.BoxSizer(wx.HORIZONTAL)
        tracking_row.Add(self.prefix, 0, wx.RIGHT, 6)
        tracking_row.Add(self.tracking, 1, wx.EXPAND)
        # Broj drugog kurira (nalepljen ili otkucan): program predloži kurira, a menja ga korisnik klikom (1.2.2).
        self.suggested_courier: int | None = None
        self.courier_btn = wx.Button(p, style=wx.BU_EXACTFIT)
        self.courier_btn.SetToolTip(tr("Broj pošiljke odgovara ovom kuriru — klik ga bira"))
        self.courier_btn.Hide()
        tracking_row.Add(self.courier_btn, 0, wx.LEFT | wx.ALIGN_CENTER_VERTICAL, 6)
        self.add_field(tr("Broj pošiljke"), self.tracking, tracking_row)
        self._tracking_row = tracking_row
        self.note = self.add_field(tr("Napomena"), wx.TextCtrl(p))
        self.picked_up = wx.CheckBox(p, label=PickupStatus.PICKED_UP.label)
        self.delivery = wx.Choice(p, choices=[s.label for s in DeliveryStatus])
        self.delivery.SetSelection(0)
        status_row = wx.BoxSizer(wx.HORIZONTAL)
        status_row.Add(self.picked_up, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        status_row.Add(wx.StaticText(p, label=tr("Isporuka:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        status_row.Add(self.delivery, 1)
        self.add_field("Status", self.picked_up, status_row)
        self._fields.append(self.delivery)
        # Trošak povrata se vidi samo za „Vraćena“ (1.2.3, zahtev vlasnika).
        self.return_cost = self.add_field(tr("Trošak povrata (RSD)"), wx.TextCtrl(p))
        self._saved_return_cost = ""
        self._auto_sent: date | None = None  # datum slanja koji je upisao program
        self.return_cost.SetHint(tr("koliko vas je povrat koštao (može i kasnije)"))
        # Datum isporuke se vidi samo za „Isporučena“ (1.2.10, zahtev vlasnika): ponuđen je današnji.
        self.delivered = DateField(p, allow_empty=True)
        self.add_field(tr("Datum isporuke"), self.delivered, date_row(p, self.delivered))
        self._was_delivered = initial is not None and initial.delivery_status == DeliveryStatus.DELIVERED
        self.delivery.Bind(wx.EVT_CHOICE, lambda _e: self._on_delivery())
        for field in (self.recipient, self.phone, self.pib):  # primalac upisan bez izbora iz predloga
            field.Bind(wx.EVT_KILL_FOCUS, self._on_recipient_left)

        self.payer.Bind(wx.EVT_RADIOBOX, self._on_payer)
        self.kind.Bind(wx.EVT_RADIOBOX, lambda _e: self._update_pib())
        self.picked_up.Bind(wx.EVT_CHECKBOX, self._on_picked_up)
        self.courier.Bind(wx.EVT_CHOICE, lambda _e: self._on_courier())
        self.package.Bind(wx.EVT_CHOICE, lambda _e: self._on_package())
        self.weight.Bind(wx.EVT_TEXT, lambda _e: self._update_packages(price=True))
        self.package_price.Bind(wx.EVT_TEXT, lambda _e: self._update_packages(price=True))
        self.count.Bind(wx.EVT_TEXT, lambda _e: self._apply_price())
        self.add_package_btn.Bind(wx.EVT_BUTTON, lambda _e: self.on_add_package())
        self.edit_package_btn.Bind(wx.EVT_BUTTON, lambda _e: self.edit_package())
        self.package_list.Bind(wx.EVT_LISTBOX_DCLICK, lambda _e: self.edit_package())
        self.remove_package_btn.Bind(wx.EVT_BUTTON, lambda _e: self.remove_package())
        self.postage.Bind(wx.EVT_TEXT, lambda _e: self._on_postage_text())
        self.restore_price_btn.Bind(wx.EVT_BUTTON, lambda _e: self.restore_price())
        self.tracking.Bind(wx.EVT_TEXT, self._on_tracking_text)
        self.courier_btn.Bind(wx.EVT_BUTTON, lambda _e: self.use_suggested_courier())
        self.address.Bind(wx.EVT_COMBOBOX, self._on_address_chosen)
        self.recipient.Bind(wx.EVT_TEXT, self._on_recipient_text)
        self.suggestions = SuggestionPopup(self.recipient, self._fetch_recipients, self._pick_recipient)
        # Artikal po šifri ili nazivu iz spiska artikala (već od prvog znaka: šifre su često kratke).
        self.article_suggestions = SuggestionPopup(self.article, self._fetch_articles, self.pick_article)
        self.article_suggestions.MIN_CHARS = 1
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

        if initial is not None:
            self._fill(initial)
        else:
            self._load_packages()
        self._update_prefixes(keep_tracking=initial.tracking_number if initial else "")
        self._on_payer(None)
        self.add_place_suggestions(self.city, db)
        self.show_field(self.packages_box, True)  # veličina prozora računa se sa spiskom paketa
        self.finish_layout(tr("Sačuvaj izmene") if shipment_id is not None else tr("Sačuvaj pošiljku"), width=580)
        self.show_field(self.packages_box, self.package_type() == pricing.PACKAGE)
        self._show_count()
        self._update_pib()
        self._update_delivery_fields()
        self._update_returns_info()
        if initial is not None and shipment_id is None:
            self.recipient.SetFocus()

    def _on_destroy(self, event) -> None:
        if event.GetEventObject() is self:
            self.suggestions.destroy()
            self.article_suggestions.destroy()
        event.Skip()

    # --- vrsta pošiljke i cenovnik ------------------------------------------------
    MANUAL = tr("Nije navedeno")

    def _courier_id(self) -> int | None:
        idx = self.courier.GetSelection()
        return self.couriers[idx][0] if 0 <= idx < len(self.couriers) else None

    def _on_courier(self) -> None:
        self._update_prefixes()
        self._load_packages(self.package_type())
        self._on_package()

    def _load_packages(self, keep: str = "") -> None:
        """Vrste pošiljke (paket, stavke iz cenovnika kurira, osnovne vrste); sačuvana vrsta ostaje izabrana i kad je
        više nema u ponudi."""
        with self.db.session() as s:
            options = pricing.package_options(s, self._courier_id())
        if keep and keep not in options:
            options.append(keep)
        self.package_options = options
        self.package.Set([self.MANUAL] + [pricing.display_kind(o) for o in options])
        self.package.SetSelection(options.index(keep) + 1 if keep else 0)
        self._update_weight()

    def package_type(self) -> str:
        idx = self.package.GetSelection()
        return "" if idx <= 0 else self.package_options[idx - 1]

    def _update_weight(self) -> None:
        """Spisak paketa se vidi samo za „Pojedinačni paket“ (za ostale vrste se prazni)."""
        is_package = self.package_type() == pricing.PACKAGE
        if not is_package:
            self.weight.ChangeValue("")
            self.package_price.ChangeValue("")
            self.packages, self._next_article = [], ""
        self.show_field(self.packages_box, is_package)
        self._show_count()
        self._update_packages()
        self.price_suggested, self._price_message = None, ""
        self._show_price_info()

    def _has_count(self) -> bool:
        return self.package_type() not in ("", pricing.PACKAGE)

    def _show_count(self) -> None:
        self.show_field(self.count, self._has_count())

    def package_count(self) -> int | None:
        """Upisan broj komada (0 = neispravan unos, servis ga odbija); None za vrste kod kojih se ne upisuje."""
        text = self.count.GetValue().strip()
        return (int(text) if text.isdecimal() else 0) if self._has_count() else None

    def _on_package(self) -> None:
        self._update_weight()
        self._apply_price()
        if self.package_type() == pricing.PACKAGE:
            self.weight.SetFocus()
        elif self._has_count():
            self.count.SetFocus()
            self.count.SelectAll()

    # --- artikal iz spiska --------------------------------------------------------
    def _fetch_articles(self, text: str) -> list[tuple[str, int]]:
        return _article_choices(self.db, text)

    def pick_article(self, article_id: int) -> None:
        """Upisuje artikal; ako ima težinu, za pojedinačni paket doda paket te težine sa tim artiklom. U izmeni pošiljke
        sa jednim paketom izbor je ispravka: menja artikal (i težinu) tog paketa umesto da doda još jedan."""
        from dnevnik.db.models import Article

        with self.db.session() as s:
            a = s.get(Article, article_id)
            name, weight_g = a.name, a.weight_g
            self.article_codes[" ".join(name.split())] = a.code
        if weight_g and not self.package_type() and pricing.PACKAGE in self.package_options:
            self.package.SetSelection(self.package_options.index(pricing.PACKAGE) + 1)
            self._update_weight()
        focus = self.package
        if self.package_type() == pricing.PACKAGE:
            if self.shipment_id is not None and len(self.packages) == 1 and self._saved_packages == 1:
                old = self.packages[0]
                self.packages = [pricing.Package(weight_g or old.weight_g, old.price, (name,))]
            elif weight_g and len(self.packages) < pricing.MAX_PACKAGES:
                self.packages.append(pricing.Package(weight_g, None, (name,)))
            elif not weight_g:
                self._next_article, focus = name, self.weight
            self._update_packages(price=True)
            in_packages = self.packages + ([pricing.Package(1, None, (self._next_article,))] if self._next_article else [])
            name = pricing.article_summary(in_packages) or name
            self._article_auto = name
        self._set_article(name)
        focus.SetFocus()

    def _set_article(self, text: str) -> None:
        self.article.ChangeValue(text)
        self.article.SetInsertionPointEnd()
        self.article_suggestions.accept()

    def _sync_article(self) -> None:
        """Polje Artikal prati artikle iz paketa, osim ako je korisnik u njega sam nešto upisao."""
        if self.article.GetValue().strip() in ("", self._article_auto):
            self._article_auto = pricing.article_summary(self.all_packages())
            self._set_article(self._article_auto)

    def _pick_exact_code(self) -> bool:
        """Enter posle ukucane tačne šifre artikla (bez izbora iz liste) bira taj artikal."""
        from dnevnik.services.articles import find_by_code

        if self.article_suggestions.is_accepted():  # tekst nije menjan (npr. u izmeni pošiljke): nema šta da se bira
            return False
        with self.db.session() as s:
            article = find_by_code(s, self.article.GetValue())
            article_id = article.id if article is not None else None
        if article_id is None:
            return False
        self.article_suggestions.hide()
        self.article_suggestions.enabled = False
        try:
            self.pick_article(article_id)
        finally:
            self.article_suggestions.enabled = True
        return True

    # --- paketi ------------------------------------------------------------------
    def pending_weight(self) -> int | None:
        """Težina upisana u polje, a još nije dodata u spisak (računa se kao paket; None ako je prazno/neispravno)."""
        text = self.weight.GetValue().strip()
        if not text:
            return None
        try:
            return pricing.parse_weight(text)
        except ValueError:
            return None

    def all_packages(self) -> list[pricing.Package]:
        """Paketi sa spiska i onaj čija je težina upisana, a još nije dodat."""
        pending = self.pending_weight()
        if not pending:
            return list(self.packages)
        try:
            price = pricing.parse_price(self.package_price.GetValue())
        except ValueError:
            price = None
        names = (self._next_article,) if self._next_article else ()
        return self.packages + [pricing.Package(pending, price, names)]

    @property
    def packages_g(self) -> list[int]:
        return [p.weight_g for p in self.packages]

    def on_add_package(self) -> None:
        """Dugme „Dodaj paket“: upisana težina ide na spisak, a uz praznu se otvara prozor za paket."""
        if self.weight.GetValue().strip():
            self.add_package()
        else:
            self.edit_package(new=True)

    def add_package(self) -> bool:
        """Dodaje upisanu težinu (i cenu) u spisak paketa; neispravan unos se ne dodaje (poruka pored poštarine)."""
        text = self.weight.GetValue().strip()
        if not text:
            return False
        number = len(self.packages) + 1
        try:
            grams = pricing.parse_weight(text)
        except ValueError as err:
            self.price_info.SetLabel(tr("težina: {0}", err))
            self.panel.Layout()
            return False
        try:
            price = pricing.parse_price(self.package_price.GetValue(), number)
        except ValueError as err:
            self.price_info.SetLabel(str(err))
            self.panel.Layout()
            return False
        if self._packages_full():
            return False
        self.packages.append(pricing.Package(grams, price, (self._next_article,) if self._next_article else ()))
        self._next_article = ""
        self.weight.ChangeValue("")
        self.package_price.ChangeValue("")
        self._update_packages(price=True)
        self._sync_article()
        self.package_list.SetSelection(len(self.packages) - 1)
        self.weight.SetFocus()
        return True

    def _packages_full(self) -> bool:
        if len(self.packages) < pricing.MAX_PACKAGES:
            return False
        self.price_info.SetLabel(tr("najviše {0} paketa", pricing.MAX_PACKAGES))
        return True

    def edit_package(self, new: bool = False) -> bool:
        """Prozor za jedan paket: težina, cena i artikli u njemu (izabrani paket sa spiska, inače poslednji)."""
        if (new and self._packages_full()) or not (new or self.packages):
            return False
        idx = len(self.packages) if new else self.package_list.GetSelection()
        if not new and not 0 <= idx < len(self.packages):
            idx = len(self.packages) - 1
        with PackageDialog(self, self.db, self._courier_id(), idx + 1, None if new else self.packages[idx],
                           self.article_codes) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return False
            self.packages[idx:idx + 1] = [dlg.package]
        self._update_packages(price=True)
        self._sync_article()
        self.package_list.SetSelection(idx)
        return True

    def remove_package(self) -> None:
        """Uklanja izabrani paket (ako nijedan nije izabran — poslednji)."""
        if not self.packages:
            return
        idx = self.package_list.GetSelection()
        del self.packages[idx if 0 <= idx < len(self.packages) else -1]
        self._update_packages(price=True)
        self._sync_article()

    @staticmethod
    def _package_text(number: int, package: pricing.Package) -> str:
        parts = [tr("{0}. paket — {1} kg", number, pricing.format_weight(package.weight_g))]
        if package.price is not None:
            parts.append(f"{format_amount(package.price)} RSD")
        if package.articles:
            parts.append(", ".join(package.articles))
        return "  ·  ".join(parts)

    def _update_packages(self, price: bool = False) -> None:
        """Spisak paketa i ukupna težina ispod njega (paket čija težina nije upisana se ne prikazuje)."""
        self.package_list.Set([self._package_text(i, p) for i, p in enumerate(self.packages, start=1)])
        weights = [p.weight_g for p in self.all_packages()]
        if weights:
            count = tr(" ({0} paketa)", len(weights)) if len(weights) > 1 else ""
            self.total_weight.SetLabel(tr("Ukupna težina: {0} kg{1}", pricing.format_weight(sum(weights)), count))
        else:
            self.total_weight.SetLabel(tr("Ukupna težina: —"))
        self.remove_package_btn.Enable(bool(self.packages))
        self.edit_package_btn.Enable(bool(self.packages))
        self.packages_box.Layout()
        if price:
            self._apply_price()

    def _apply_price(self, write: bool = True) -> None:
        """Cena iz cenovnika za izabranu vrstu i pakete (zbir cena paketa). Upisuje se u poštarinu samo ako je
        korisnik nije sam upisao; ručna poštarina ostaje, a pored nje piše cena po cenovniku i dugme „Vrati“."""
        kind = self.package_type()
        self.price_suggested, self._price_message = None, ""
        if kind == pricing.PACKAGE and self.weight.GetValue().strip() and self.pending_weight() is None:
            self._price_message = tr("neispravna težina")
        elif kind:
            with self.db.session() as s:
                if kind == pricing.PACKAGE:
                    packages = self.all_packages()
                    result = pricing.price_for_packages(s, self._courier_id(), [p.weight_g for p in packages],
                                                        [p.price for p in packages])
                else:
                    result = pricing.price_for_count(s, self._courier_id(), kind, self.package_count() or 1)
            self.price_suggested, self._price_message = result.price, result.message
        if write and self.price_suggested is not None and not self.postage_manual:
            self._write_postage(self.price_suggested)
        self._show_price_info()

    def _write_postage(self, price) -> None:
        self._auto_postage = format_amount(price)
        self.postage.ChangeValue(self._auto_postage)
        self.postage_manual = False

    def _on_postage_text(self) -> None:
        """Korisnik kuca poštarinu: od tada je ručna (važi samo za ovu pošiljku); prazno polje vraća automatiku."""
        text = self.postage.GetValue().strip()
        self.postage_manual = bool(text) and text != self._auto_postage
        self._show_price_info()

    def restore_price(self) -> bool:
        """Dugme „Vrati“: poštarina iz cenovnika umesto ručno upisane."""
        if self.price_suggested is None:
            return False
        self._write_postage(self.price_suggested)
        self._show_price_info()
        return True

    def _show_price_info(self) -> None:
        differs = (self.postage_manual and self.price_suggested is not None
                   and self.postage.GetValue().strip() != format_amount(self.price_suggested))
        if differs:
            self.price_info.SetLabel(tr("ručno; po cenovniku: {0}", format_amount(self.price_suggested)))
        else:
            self.price_info.SetLabel(self._price_message)
        self.restore_price_btn.Show(differs)
        self.panel.Layout()

    def take_snapshot(self) -> None:
        super().take_snapshot()
        self._packages_snapshot = (list(self.packages), self.weight.GetValue(), self.package_price.GetValue())

    def is_dirty(self) -> bool:
        return super().is_dirty() or (list(self.packages), self.weight.GetValue(),
                                      self.package_price.GetValue()) != self._packages_snapshot

    def _update_pib(self) -> None:
        """Polje PIB se vidi samo kada je izabrano „Pravno lice“."""
        self.show_field(self.pib, self.kind.GetSelection() == 1)

    def _delivery(self) -> DeliveryStatus:
        return list(DeliveryStatus)[self.delivery.GetSelection()]

    def _update_delivery_fields(self) -> None:
        self.show_field(self.return_cost, self._delivery() == DeliveryStatus.RETURNED)
        self.show_field(self.delivered, self._delivery() == DeliveryStatus.DELIVERED)

    def _on_delivery(self) -> None:
        """Izbor „Isporučena“ upisuje današnji datum isporuke (može odmah da se izmeni)."""
        if self._delivery() == DeliveryStatus.DELIVERED and not self._was_delivered and not self.delivered.GetValue():
            self.delivered.set_date(date.today())
        self._update_delivery_fields()

    def _on_picked_up(self, _event=None) -> None:
        """„Kurir preuzeo“ upisuje današnji datum slanja (može se izmeniti); poništavanje ga briše."""
        try:
            delivered = self._delivered_date()
        except DateError:  # datum isporuke još nije ceo upisan
            delivered = None
        self._auto_sent = sent_on_pickup(delivered) if self.picked_up.GetValue() else None
        self.sent.set_date(self._auto_sent)

    # --- popunjavanje ----------------------------------------------------------
    def _fill(self, d: ShipmentInput) -> None:
        cids = [c[0] for c in self.couriers]
        if d.courier_id in cids:
            self.courier.SetSelection(cids.index(d.courier_id))
        self._load_packages(d.package_type)
        self.suggestions.enabled = False
        self.recipient.ChangeValue(d.recipient_name)
        self.suggestions.enabled = True
        self.kind.SetSelection(0 if d.recipient_kind == RecipientKind.PERSON else 1)
        self.pib.SetValue(d.recipient_pib)
        self.phone.SetValue(d.recipient_phone)
        self.city.ChangeValue(d.city)
        self._set_article(d.article)  # bez otvaranja liste artikala (prijavio vlasnik, 1.2.12)
        self.payer.SetSelection(list(PostagePayer).index(d.postage_payer))
        self.postage.SetValue(d.postage)
        if d.package_type == pricing.PACKAGE:
            try:
                self.packages = pricing.parse_packages(d.weights, d.package_prices, d.package_articles)
            except ValueError:
                self.packages = []
            self._article_auto = pricing.article_summary(self.packages)
            self._update_packages()
        self._saved_packages = len(self.packages)
        self.article_codes = dict(d.article_codes)
        self.count.ChangeValue(str(d.package_count or 1))
        self._apply_price(write=False)  # sačuvana poštarina ostaje; pored nje se vidi cena po cenovniku
        if self.price_suggested is not None and d.postage.strip() == format_amount(self.price_suggested):
            self._auto_postage, self.postage_manual = d.postage.strip(), False  # bila je iz cenovnika: prati pakete
            self._show_price_info()
        self.cod.SetValue(d.cod_amount)
        self.note.SetValue(d.note)
        self.picked_up.SetValue(d.picked_up)
        self.delivery.SetSelection(list(DeliveryStatus).index(d.delivery_status))
        self.delivered.set_date(d.delivered_date)
        self.return_cost.SetValue(d.return_cost)
        self._saved_return_cost = d.return_cost
        if self.recipient_id:
            self._load_addresses(self.recipient_id)
        self.address.SetValue(d.address)

    def _payer(self) -> PostagePayer:
        return list(PostagePayer)[self.payer.GetSelection()]

    def _on_payer(self, _event) -> None:
        self.postage.label_ctrl.SetLabel({
            PostagePayer.SENDER: tr("Poštarina (RSD) *"), PostagePayer.RECIPIENT: tr("Poštarina (ako je poznata)"),
            PostagePayer.COURIER: tr("Poštarina (ne fakturiše se)")}[self._payer()])
        self.panel.Layout()

    # --- broj pošiljke ---------------------------------------------------------
    def _courier(self) -> tuple | None:
        idx = self.courier.GetSelection()
        return self.couriers[idx] if idx >= 0 else None

    def _courier_prefixes(self) -> list[str]:
        c = self._courier()
        return c[2] if c else []

    def _courier_format(self) -> str | None:
        c = self._courier()
        return c[3] if c else None

    def _update_prefixes(self, keep_tracking: str = "") -> None:
        prefixes, fmt = self._courier_prefixes(), self._courier_format()
        self.prefix.Set(prefixes)
        if prefixes:
            self.prefix.SetSelection(0)
        self._tracking_row.Show(self.prefix, bool(prefixes))
        if keep_tracking:
            digits = compact(keep_tracking)
            match = next((i for i, p in enumerate(prefixes) if digits.startswith(p)), None)
            if match is not None:
                self.prefix.SetSelection(match)
                self.tracking.SetValue(digits[len(prefixes[match]):])
            else:
                self.tracking.SetValue(keep_tracking)
        self.tracking.SetHint(self._tracking_hint())
        self._suggest_courier()
        self.panel.Layout()

    def _on_tracking_text(self, event) -> None:
        event.Skip()
        self._suggest_courier()

    def _suggest_courier(self) -> None:
        found = recognize_courier(self.couriers, self.tracking.GetValue())
        self.suggested_courier = found if found != self._courier_id() else None
        name = next((c[1] for c in self.couriers if c[0] == self.suggested_courier), "")
        if name:
            self.courier_btn.SetLabel(tr("Kurir: {0}?", name))
        if self.courier_btn.IsShown() != bool(name):
            self.courier_btn.Show(bool(name))
        self.panel.Layout()

    def use_suggested_courier(self) -> None:
        """Bira predloženog kurira; broj se podeli na početak i ostatak, a cenovnik prelazi na novog kurira."""
        if self.suggested_courier is None:
            return
        number = compact(self.tracking.GetValue()).upper()
        self.courier.SetSelection([c[0] for c in self.couriers].index(self.suggested_courier))
        self._on_courier()
        self._update_prefixes(keep_tracking=number)
        self.tracking.SetFocus()
        self.tracking.SetInsertionPointEnd()

    def _tracking_hint(self) -> str:
        """Pomoć u praznom polju: koliko cifara i primer broja izabrane kurirske službe."""
        prefixes, fmt = self._courier_prefixes(), self._courier_format()
        c = self._courier()
        example = (c[4] if c else None) or ""
        if prefixes:
            hint = tr("ostatak broja")
            if fmt:
                hint += tr(" ({0} cifara)", format_digit_count(fmt) - len(prefixes[0]))
            ex = compact(example)
            match = next((p for p in prefixes if ex.startswith(p)), None)
            if match:
                hint += tr(", npr. {0}", ex[len(match):])
            return hint
        if fmt:
            return tr("{0} cifara", format_digit_count(fmt)) + (tr(", npr. {0}", example) if example else "")
        return tr("npr. {0}", example) if example else ""

    def tracking_number(self) -> str:
        """Pun broj: izabrani početak + ostatak (osim ako je ukucan ceo broj sa dozvoljenim početkom)."""
        rest = compact(self.tracking.GetValue())
        prefixes, fmt = self._courier_prefixes(), self._courier_format()
        if not rest or not prefixes:
            return rest
        full_length = format_digit_count(fmt) if fmt else None
        if rest.startswith(tuple(prefixes)) and (full_length is None or len(rest) == full_length):
            return rest
        return prefixes[self.prefix.GetSelection()] + rest

    # --- primalac --------------------------------------------------------------
    def _on_recipient_text(self, event) -> None:
        event.Skip()
        # Ako korisnik promeni ime posle izbora iz predloga, to više nije izabrani primalac.
        if self.suggestions.enabled:
            self.recipient_id = None

    def _fetch_recipients(self, text: str) -> list[tuple[str, int]]:
        with self.db.session() as s:
            return [(recipient_label(r), r.id) for r in search_recipients(s, text, limit=8)]

    def pick_recipient(self, recipient_id: int) -> None:
        """Popunjava podatke izabranog primaoca (iz liste predloga)."""
        with self.db.session() as s:
            r = s.get(Recipient, recipient_id)
            name, kind, phone, address, city, pib = r.name, r.kind, r.phone, r.address, r.city, r.pib
        self.recipient.ChangeValue(name)
        self.recipient.SetInsertionPointEnd()
        self.recipient_id = recipient_id
        self.kind.SetSelection(0 if kind == RecipientKind.PERSON.value else 1)
        self.pib.SetValue(pib or "")
        self._update_pib()
        self.phone.SetValue(phone or "")
        self._update_returns_info()
        self._load_addresses(recipient_id)
        first = self._addresses[0] if self._addresses else ("", "")
        self.address.SetValue(address or first[0])
        self.city.ChangeValue(city or first[1])  # bez otvaranja liste predloga za mesto
        self.phone.SetFocus()

    _pick_recipient = pick_recipient

    def _on_recipient_left(self, event) -> None:
        event.Skip()
        if not self.IsBeingDeleted():
            self._update_returns_info()

    def _update_returns_info(self) -> None:
        """„Ranije vraćeno: 2 od 5 pošiljaka“ za primaoca iz forme (izabranog, ili istog imena i telefona/PIB-a)."""
        pib = self.pib.GetValue() if self.kind.GetSelection() == 1 else ""
        returned = total = 0
        with self.db.session() as s:
            found = find_recipient(s, self.recipient_id, self.recipient.GetValue(), self.phone.GetValue(), pib)
            if found is not None:
                returned, total = returned_counts(s, found.id, self.shipment_id)
        if returned:
            self.returns_info.SetLabel(tr("Ranije vraćeno: {0} od {1} pošiljaka", returned, total))
        if self.returns_info.IsShown() != bool(returned):
            self.returns_info.Show(bool(returned))
            self.panel.Layout()
            self.panel.FitInside()

    def _load_addresses(self, recipient_id: int) -> None:
        with self.db.session() as s:
            self._addresses = recipient_addresses(s, recipient_id)
        self.address.Set([a for a, _c in self._addresses])

    def _on_address_chosen(self, _event) -> None:
        idx = self.address.GetSelection()
        if 0 <= idx < len(self._addresses):
            self.city.ChangeValue(self._addresses[idx][1])

    def handle_special_key(self, key: int, focused: wx.Window) -> bool:
        if focused in (self.weight, self.package_price) and key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            # Enter u polju težine dodaje paket; Enter u praznom polju prelazi na sledeće polje forme.
            if not self.add_package() and not self.weight.GetValue().strip():
                self._fields[self._fields.index(self.packages_box) + 1].SetFocus()
            return True
        if focused is self.recipient or focused is self.suggestions.listbox:
            return self.suggestions.handle_key(key)
        if focused is self.article or focused is self.article_suggestions.listbox:
            if (key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and not self.article_suggestions.has_selection()
                    and self._pick_exact_code()):
                return True
            return self.article_suggestions.handle_key(key)
        return super().handle_special_key(key, focused)

    # --- čuvanje ---------------------------------------------------------------
    def build_input(self) -> ShipmentInput:
        sent = self.sent.get_date()  # DateError ako datum nije ispravan
        if sent == self._auto_sent:  # nije menjan: servis ga računa prema konačnom datumu isporuke
            sent = None
        company_idx, courier_idx = self.company.GetSelection(), self.courier.GetSelection()
        return ShipmentInput(
            company_id=self.companies[company_idx][0] if company_idx >= 0 else None,
            courier_id=self.couriers[courier_idx][0] if courier_idx >= 0 else None,
            sent_date=sent,
            recipient_name=self.recipient.GetValue(),
            recipient_phone=self.phone.GetValue(),
            article=self.article.GetValue(),
            postage_payer=self._payer(),
            postage=self.postage.GetValue(),
            cod_amount=self.cod.GetValue(),
            tracking_number=self.tracking_number(),
            recipient_id=self.recipient_id,
            recipient_kind=RecipientKind.PERSON if self.kind.GetSelection() == 0 else RecipientKind.COMPANY,
            address=self.address.GetValue(),
            city=self.city.GetValue(),
            note=self.note.GetValue(),
            picked_up=self.picked_up.GetValue(),
            delivery_status=self._delivery(),
            delivered_date=self._delivered_date(),
            recipient_pib=self.pib.GetValue() if self.kind.GetSelection() == 1 else "",
            package_type=self.package_type(),
            **self._package_input(),
            package_count=self.package_count(),
            article_codes=dict(self.article_codes),
            created_date=self.created.get_date() if self.created is not None else None,
            # Skriveno polje (status nije „Vraćena“) ne menja ranije upisan trošak.
            return_cost=self.return_cost.GetValue() if self.return_cost.IsShown() else self._saved_return_cost,
        )

    def _package_input(self) -> dict:
        if self.package_type() != pricing.PACKAGE:
            return {}
        weight = self.weight.GetValue()
        return dict(
            weights=[pricing.format_weight(p.weight_g) for p in self.packages] + [weight],
            package_prices=["" if p.price is None else format_amount(p.price) for p in self.packages]
            + [self.package_price.GetValue()],
            package_articles=[list(p.articles) for p in self.packages]
            + [[self._next_article] if self._next_article and weight.strip() else []])

    def _delivered_date(self) -> date | None:
        """Prazno polje uz nov status „Isporučena“ = današnji dan; kod ranije isporučene ostaje prazno (ne zna se)."""
        if self._delivery() != DeliveryStatus.DELIVERED:
            return None
        return self.delivered.get_date() or (None if self._was_delivered else date.today())

    def save(self) -> bool:
        for label, field in ((tr("Datum slanja"), self.sent), (tr("Datum unosa"), self.created),
                             (tr("Datum isporuke"), self.delivered)):
            try:
                if field is not None and field.IsShown():
                    field.get_date()
            except DateError as err:
                show_errors(self, [f"{label}: {err}"])
                field.SetFocus()
                return False
        data = self.build_input()
        try:
            with self.db.session() as s:
                if self.shipment_id is None:
                    self.saved_id = create_shipment(s, data).id
                    set_setting(s, LAST_COURIER_SETTING, str(data.courier_id))
                else:
                    self.saved_id = update_shipment(s, self.shipment_id, data).id
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True


LAST_COURIER_SETTING = "posiljka.poslednji_kurir"  # id kurira poslednje unete pošiljke


def _last_courier(db: Database) -> int | None:
    with db.session() as s:
        value = get_setting(s, LAST_COURIER_SETTING, "") or ""
    return int(value) if value.isdigit() else None


# --- kurirska služba ---------------------------------------------------------
class CourierDialog(_FormDialog):
    def __init__(self, parent, db: Database, courier_id: int | None = None):
        super().__init__(parent, tr("Nova kurirska služba") if courier_id is None else tr("Izmena kurirske službe"))
        self.db = db
        self.courier_id = courier_id
        p = self.panel
        self.name = self.add_field(tr("Naziv *"), wx.TextCtrl(p))
        self.prefixes = self.add_field(tr("Početci broja"), wx.TextCtrl(p))
        self.prefixes.SetHint(tr("npr. 688001, 688002 (prazno = bez ograničenja)"))
        self.number_format = self.add_field(tr("Oblik broja"), wx.TextCtrl(p))
        self.number_format.SetHint(tr("npr. ### ###/######## (# je cifra)"))
        self.min_length = self.add_field(tr("Najmanja dužina"), wx.TextCtrl(p))
        self.max_length = self.add_field(tr("Najveća dužina"), wx.TextCtrl(p))
        self.digits_only = self.add_field(tr("Samo cifre"), wx.CheckBox(p, label=tr("broj sadrži samo cifre")))
        self.example = self.add_field(tr("Primer broja"), wx.TextCtrl(p))
        self.example.SetHint(tr("prikazuje se kao pomoć pri unosu pošiljke"))
        self.tracking_url = self.add_field(tr("Stranica za praćenje"), wx.TextCtrl(p))
        self.tracking_url.SetHint(tr("zvanična adresa, npr. https://www.cityexpress.rs/pracenje-posiljke"))
        self.active = self.add_field(tr("Aktivna"), wx.CheckBox(p, label=tr("nudi se pri unosu pošiljke")))
        self.active.SetValue(True)
        help_text = wx.StaticText(
            p, label=tr("Ako je zadat oblik broja, dužina i „samo cifre“ se ne koriste:\n"
                     "broj mora imati onoliko cifara koliko oblik ima znakova #,\n"
                     "a razmaci i kose crte se dodaju automatski.")
        )
        help_text.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT))
        self.form.Add((0, 0))
        self.form.Add(help_text)
        if courier_id is not None:
            with db.session() as s:
                d = courier_to_input(s.get(Courier, courier_id))
            self.name.SetValue(d.name)
            self.prefixes.SetValue(d.prefixes)
            self.number_format.SetValue(d.number_format)
            self.min_length.SetValue(d.min_length)
            self.max_length.SetValue(d.max_length)
            self.digits_only.SetValue(d.digits_only)
            self.example.SetValue(d.example)
            self.tracking_url.SetValue(d.tracking_url)
            self.active.SetValue(d.is_active)
        self.finish_layout(tr("Sačuvaj"), width=540)

    def save(self) -> bool:
        data = CourierInput(
            name=self.name.GetValue(), prefixes=self.prefixes.GetValue(), number_format=self.number_format.GetValue(),
            min_length=self.min_length.GetValue(), max_length=self.max_length.GetValue(),
            digits_only=self.digits_only.GetValue(), is_active=self.active.GetValue(),
            example=self.example.GetValue(), tracking_url=self.tracking_url.GetValue(),
        )
        try:
            with self.db.session() as s:
                if self.courier_id is None:
                    self.courier_id = create_courier(s, data).id
                else:
                    update_courier(s, self.courier_id, data)
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True


# --- artikal -----------------------------------------------------------------
class ArticleDialog(_FormDialog):
    """Artikal iz spiska artikala: šifra, naziv i težina (nije obavezna)."""

    def __init__(self, parent, db: Database, article_id: int | None = None):
        super().__init__(parent, tr("Novi artikal") if article_id is None else tr("Izmena artikla"))
        from dnevnik.services.articles import article_to_input

        self.db = db
        self.article_id = article_id
        p = self.panel
        self.code = self.add_field(tr("Šifra *"), wx.TextCtrl(p))
        self.name = self.add_field(tr("Naziv *"), wx.TextCtrl(p))
        self.weight = self.add_field(tr("Težina (kg)"), wx.TextCtrl(p))
        self.weight.SetHint(tr("nije obavezno, npr. 2,5"))
        if article_id is not None:
            with db.session() as s:
                from dnevnik.db.models import Article

                d = article_to_input(s.get(Article, article_id))
            self.code.SetValue(d.code)
            self.name.SetValue(d.name)
            self.weight.SetValue(d.weight)
        self.finish_layout(tr("Sačuvaj artikal"), width=460)

    def save(self) -> bool:
        from dnevnik.services.articles import ArticleInput, create_article, update_article

        data = ArticleInput(self.code.GetValue(), self.name.GetValue(), self.weight.GetValue())
        try:
            with self.db.session() as s:
                if self.article_id is None:
                    self.article_id = create_article(s, data).id
                else:
                    update_article(s, self.article_id, data)
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True


# --- primalac ----------------------------------------------------------------
class RecipientDialog(_FormDialog):
    def __init__(self, parent, db: Database, recipient_id: int | None = None):
        super().__init__(parent, tr("Novi primalac") if recipient_id is None else tr("Izmena primaoca"))
        self.db = db
        self.recipient_id = recipient_id
        p = self.panel
        self.name = self.add_field(tr("Ime i prezime / naziv *"), wx.TextCtrl(p))
        self.kind = self.add_field(
            tr("Vrsta lica"), wx.RadioBox(p, choices=[RecipientKind.PERSON.label, RecipientKind.COMPANY.label])
        )
        self.pib = self.add_field("PIB", wx.TextCtrl(p))
        self.mb = self.add_field(tr("Matični broj"), wx.TextCtrl(p))
        self.phone = self.add_field(tr("Telefon"), wx.TextCtrl(p))
        self.phone2 = self.add_field(tr("Dodatni telefon"), wx.TextCtrl(p))
        self.address = self.add_field(tr("Adresa"), wx.TextCtrl(p))
        self.city = self.add_field(tr("Mesto"), wx.TextCtrl(p))
        self.note = self.add_field(tr("Napomena"), wx.TextCtrl(p))
        if recipient_id is not None:
            with db.session() as s:
                d = recipient_to_input(s.get(Recipient, recipient_id))
            self.name.SetValue(d.name)
            self.kind.SetSelection(0 if d.kind == RecipientKind.PERSON else 1)
            for ctrl, value in ((self.pib, d.pib), (self.mb, d.registration_number), (self.phone, d.phone),
                                (self.phone2, d.phone2), (self.address, d.address), (self.city, d.city),
                                (self.note, d.note)):
                ctrl.SetValue(value)
        self.add_place_suggestions(self.city, db)
        self.finish_layout(tr("Sačuvaj primaoca"))
        # PIB se vidi samo za pravno lice (sakriven PIB se ne briše)
        self.kind.Bind(wx.EVT_RADIOBOX, lambda _e: self.show_field(self.pib, self.kind.GetSelection() == 1))
        self.show_field(self.pib, self.kind.GetSelection() == 1)

    def save(self) -> bool:
        data = RecipientInput(
            name=self.name.GetValue(),
            kind=RecipientKind.PERSON if self.kind.GetSelection() == 0 else RecipientKind.COMPANY,
            pib=self.pib.GetValue(), registration_number=self.mb.GetValue(), phone=self.phone.GetValue(),
            phone2=self.phone2.GetValue(), address=self.address.GetValue(), city=self.city.GetValue(),
            note=self.note.GetValue(),
        )
        try:
            with self.db.session() as s:
                if self.recipient_id is None:
                    self.recipient_id = create_recipient(s, data).id
                else:
                    update_recipient(s, self.recipient_id, data)
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True


# --- promena statusa ---------------------------------------------------------
KEEP = tr("— ne menjaj —")


class StatusDialog(wx.Dialog):
    """Ručna promena statusa preuzimanja i isporuke za jednu ili više označenih pošiljaka."""

    def __init__(self, parent, count: int):
        super().__init__(parent, title=tr("Promena statusa"))
        self.count = count
        info = wx.StaticText(self, label=tr("Označeno pošiljaka: {0}", count))
        self.pickup = wx.RadioBox(self, label=tr("Preuzimanje"), choices=[KEEP] + [s.label for s in PickupStatus],
                                  majorDimension=1, style=wx.RA_SPECIFY_COLS)
        self.delivery = wx.RadioBox(self, label=tr("Isporuka"), choices=[KEEP] + [s.label for s in DeliveryStatus],
                                    majorDimension=1, style=wx.RA_SPECIFY_COLS)
        # Trošak povrata može odmah uz status „Vraćena“ (1.2.3, zahtev vlasnika); prazno = ne menja se.
        self.return_cost = wx.TextCtrl(self, size=self.FromDIP(wx.Size(110, -1)))
        self.return_cost.Enable(False)
        # Datum isporuke odmah uz „Isporučena“ (1.2.10, zahtev vlasnika); prazno = današnji.
        self.delivered = DateField(self, allow_empty=True, size=self.FromDIP(wx.Size(110, -1)))
        self.delivered.SetHint(tr("danas"))
        delivered_row = wx.BoxSizer(wx.HORIZONTAL)
        delivered_row.Add(wx.StaticText(self, label=tr("Datum isporuke")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        delivered_row.Add(date_row(self, self.delivered), 0)
        delivered_note = wx.StaticText(self, label=tr("Ako datum ne izaberete, upisuje se današnji. Pošiljkama koje su već "
                                                      "isporučene datum se menja samo ako ga izaberete."))
        delivered_note.SetForegroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_GRAYTEXT))
        self.delivery.Bind(wx.EVT_RADIOBOX, lambda _e: self._update_fields())
        cost_row = wx.BoxSizer(wx.HORIZONTAL)
        cost_row.Add(wx.StaticText(self, label=tr("Trošak povrata (RSD)") if count == 1
                                   else tr("Trošak povrata po pošiljci (RSD)")), 0,
                     wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        cost_row.Add(self.return_cost, 0)
        buttons = wx.StdDialogButtonSizer()
        ok = wx.Button(self, wx.ID_OK, tr("Primeni"))
        ok.SetDefault()
        ok.Bind(wx.EVT_BUTTON, self._on_ok)
        buttons.AddButton(ok)
        buttons.AddButton(wx.Button(self, wx.ID_CANCEL, tr("Otkaži")))
        buttons.Realize()
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.pickup, 1, wx.EXPAND | wx.RIGHT, 10)
        row.Add(self.delivery, 1, wx.EXPAND)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(info, 0, wx.ALL, 12)
        sizer.Add(row, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(delivered_row, 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        delivered_note.Wrap(max(row.CalcMin().width, self.FromDIP(380)))
        sizer.Add(delivered_note, 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(cost_row, 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizerAndFit(sizer)
        self._update_fields()
        self.CentreOnParent()

    def _update_fields(self) -> None:
        self.return_cost.Enable(self.chosen_delivery() == DeliveryStatus.RETURNED)
        for ctrl in (self.delivered, self.delivered.calendar_button):
            ctrl.Enable(self.chosen_delivery() == DeliveryStatus.DELIVERED)

    def chosen_delivered_day(self) -> date | None:
        """Izabran datum isporuke; None ako nije izabrana „Isporučena“ ili je polje prazno."""
        return self.delivered.get_date() if self.chosen_delivery() == DeliveryStatus.DELIVERED else None

    def chosen_return_cost(self) -> str:
        """Trošak povrata (tekst); prazno ako nije izabrano „Vraćena“ ili nije upisan."""
        return self.return_cost.GetValue().strip() if self.chosen_delivery() == DeliveryStatus.RETURNED else ""

    def chosen_pickup(self) -> bool | None:
        idx = self.pickup.GetSelection()
        return None if idx == 0 else list(PickupStatus)[idx - 1] == PickupStatus.PICKED_UP

    def chosen_delivery(self) -> DeliveryStatus | None:
        idx = self.delivery.GetSelection()
        return None if idx == 0 else list(DeliveryStatus)[idx - 1]

    def _on_ok(self, _event) -> None:
        if self.chosen_pickup() is None and self.chosen_delivery() is None:
            show_errors(self, [tr("Izaberite bar jedan novi status.")])
            return
        try:
            day = self.chosen_delivered_day()
        except DateError as err:
            show_errors(self, [f"{tr('Datum isporuke')}: {err}"])
            return
        if day is not None and day > date.today():
            show_errors(self, [tr("Datum isporuke ne može biti u budućnosti.")])
            return
        try:
            valid = not self.chosen_return_cost() or parse_amount(self.chosen_return_cost()) >= 0
        except MoneyError:
            valid = False
        if not valid:
            show_errors(self, [tr("{0}: neispravan iznos.", tr("Trošak povrata"))])
            return
        if self.count > 1 and not confirm(self, tr("Promeniti status za {0} pošiljaka?", self.count)):
            return
        self.EndModal(wx.ID_OK)
