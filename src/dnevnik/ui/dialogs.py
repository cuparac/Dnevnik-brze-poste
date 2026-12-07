"""Forme: firma, pošiljka (nova, izmena, kopija), kurirska služba, primalac, promena statusa."""

from __future__ import annotations

from datetime import date

import wx

from dnevnik.dates import DateError
from dnevnik.db.models import Company, Courier, DeliveryStatus, PickupStatus, PostagePayer, Recipient, RecipientKind
from dnevnik.db.session import Database
from dnevnik.services import ValidationError
from dnevnik.services.companies import (
    CompanyInput,
    company_to_input,
    create_company,
    list_companies,
    update_company,
)
from dnevnik.services.couriers import CourierInput, courier_to_input, create_courier, list_couriers, update_courier
from dnevnik.services.recipients import (
    RecipientInput,
    create_recipient,
    recipient_addresses,
    recipient_label,
    recipient_to_input,
    search_recipients,
    update_recipient,
)
from dnevnik.services.places import suggest_places
from dnevnik.services.shipments import ShipmentInput, create_shipment, update_shipment
from dnevnik.services.tracking import compact, format_digit_count
from dnevnik.ui.widgets import DateField, SuggestionPopup, date_row, screen_area


def show_errors(parent: wx.Window, errors: list[str]) -> None:
    wx.MessageBox("\n".join(errors), "Proverite unete podatke", wx.OK | wx.ICON_WARNING, parent)


def confirm(parent: wx.Window, message: str, title: str = "Potvrda") -> bool:
    """Pitanje Da/Ne; podrazumevano je „Ne“ da slučajan Enter ništa ne promeni."""
    return wx.MessageBox(message, title, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, parent) == wx.YES


open_file = wx.LaunchDefaultApplication  # zamenjivo u testovima


def offer_open(parent: wx.Window, path, message: str, title: str) -> bool:
    """Posle snimanja izveštaja pita da li da se fajl otvori; True ako je otvoren."""
    if not confirm(parent, f"{message}\n{path}\n\nDa li želite da ga otvorite?", title):
        return False
    if open_file(str(path)):
        return True
    wx.MessageBox(f"Fajl nije otvoren — na računaru nema programa za ovu vrstu fajla.\n{path}",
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

    def finish_layout(self, ok_label: str, width: int = 480) -> None:
        buttons = wx.StdDialogButtonSizer()
        self.ok_button = wx.Button(self, wx.ID_OK, ok_label)
        self.ok_button.SetDefault()
        buttons.AddButton(self.ok_button)
        cancel = wx.Button(self, wx.ID_CANCEL, "Otkaži")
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
            self, "Uneti podaci nisu sačuvani. Da li želite da ih odbacite?", "Odbaciti izmene?"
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
        super().__init__(parent, "Nova firma" if company_id is None else "Izmena firme")
        self.db = db
        self.company_id = company_id
        self.created_id: int | None = None
        p = self.panel
        self.name = self.add_field("Naziv *", wx.TextCtrl(p))
        self.pib = self.add_field("PIB", wx.TextCtrl(p))
        self.mb = self.add_field("Matični broj", wx.TextCtrl(p))
        self.address = self.add_field("Adresa", wx.TextCtrl(p))
        self.city = self.add_field("Mesto", wx.TextCtrl(p))
        self.phone = self.add_field("Telefon", wx.TextCtrl(p))
        self.email = self.add_field("E-mail", wx.TextCtrl(p))
        self.note = self.add_field("Napomena", wx.TextCtrl(p))
        if company_id is not None:
            with db.session() as s:
                d = company_to_input(s.get(Company, company_id))
            for ctrl, value in ((self.name, d.name), (self.pib, d.pib), (self.mb, d.registration_number),
                                (self.address, d.address), (self.city, d.city), (self.phone, d.phone),
                                (self.email, d.email), (self.note, d.note)):
                ctrl.SetValue(value)
        self.finish_layout("Sačuvaj firmu")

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
class ShipmentDialog(_FormDialog):
    """Nova pošiljka, izmena (shipment_id) ili kopija (initial bez shipment_id)."""

    def __init__(self, parent, db: Database, active_company_id: int | None,
                 shipment_id: int | None = None, initial: ShipmentInput | None = None):
        if shipment_id is not None:
            title = "Izmena pošiljke"
        elif initial is not None:
            title = "Nova pošiljka (kopija)"
        else:
            title = "Nova pošiljka"
        super().__init__(parent, title)
        self.db = db
        self.shipment_id = shipment_id
        self.saved_id: int | None = None
        self.recipient_id: int | None = initial.recipient_id if initial else None
        self._addresses: list[tuple[str, str]] = []
        p = self.panel
        keep_company = initial.company_id if initial else None
        keep_courier = initial.courier_id if initial else None
        with db.session() as s:
            self.companies = [(c.id, c.name) for c in list_companies(s, include_archived=True)
                              if not c.is_archived or c.id == keep_company]
            self.couriers = [(c.id, c.name, c.prefixes, c.number_format, c.example)
                             for c in list_couriers(s, only_active=False) if c.is_active or c.id == keep_courier]

        self.company = self.add_field("Firma pošiljalac *", wx.Choice(p, choices=[n for _i, n in self.companies]))
        ids = [i for i, _n in self.companies]
        wanted = keep_company if initial else active_company_id
        self.company.SetSelection(ids.index(wanted) if wanted in ids else 0)
        self.courier = self.add_field("Kurirska služba *", wx.Choice(p, choices=[c[1] for c in self.couriers]))
        self.courier.SetSelection(0)
        # Datum slanja = kada je kurir preuzeo: prazan pri unosu, upisuje se uz „Kurir preuzeo“ (može i ručno).
        self.sent = DateField(p, initial.sent_date if initial else None, allow_empty=True)
        self.sent.SetHint("upisuje se kad kurir preuzme")
        self.add_field("Datum slanja", self.sent, date_row(p, self.sent))
        self.recipient = self.add_field("Primalac *", wx.TextCtrl(p))
        self.recipient.SetHint("kucajte ime, telefon ili PIB — program nudi ranije primaoce")
        self.kind = self.add_field(
            "Vrsta primaoca", wx.RadioBox(p, choices=[RecipientKind.PERSON.label, RecipientKind.COMPANY.label])
        )
        self.phone = self.add_field("Telefon", wx.TextCtrl(p))
        self.address = self.add_field("Adresa", wx.ComboBox(p, style=wx.CB_DROPDOWN))
        self.city = self.add_field("Mesto", wx.TextCtrl(p))
        self.article = self.add_field("Artikal", wx.TextCtrl(p))
        self.payer = self.add_field(
            "Poštarinu plaća", wx.RadioBox(p, choices=[PostagePayer.SENDER.label, PostagePayer.RECIPIENT.label])
        )
        self.postage = self.add_field("Poštarina (RSD) *", wx.TextCtrl(p))
        self.cod = self.add_field("Otkup (RSD)", wx.TextCtrl(p))
        # Za kurire sa zadatim početkom broja (City Express: 688001/002/005) bira se početak, a kuca ostatak.
        self.prefix = wx.Choice(p)
        self.tracking = wx.TextCtrl(p)
        tracking_row = wx.BoxSizer(wx.HORIZONTAL)
        tracking_row.Add(self.prefix, 0, wx.RIGHT, 6)
        tracking_row.Add(self.tracking, 1, wx.EXPAND)
        self.add_field("Broj pošiljke", self.tracking, tracking_row)
        self._tracking_row = tracking_row
        self.note = self.add_field("Napomena", wx.TextCtrl(p))
        self.picked_up = wx.CheckBox(p, label=PickupStatus.PICKED_UP.label)
        self.delivery = wx.Choice(p, choices=[s.label for s in DeliveryStatus])
        self.delivery.SetSelection(0)
        status_row = wx.BoxSizer(wx.HORIZONTAL)
        status_row.Add(self.picked_up, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        status_row.Add(wx.StaticText(p, label="Isporuka:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        status_row.Add(self.delivery, 1)
        self.add_field("Status", self.picked_up, status_row)
        self._fields.append(self.delivery)

        self.payer.Bind(wx.EVT_RADIOBOX, self._on_payer)
        self.picked_up.Bind(wx.EVT_CHECKBOX, self._on_picked_up)
        self.courier.Bind(wx.EVT_CHOICE, lambda _e: self._update_prefixes())
        self.address.Bind(wx.EVT_COMBOBOX, self._on_address_chosen)
        self.recipient.Bind(wx.EVT_TEXT, self._on_recipient_text)
        self.suggestions = SuggestionPopup(self.recipient, self._fetch_recipients, self._pick_recipient)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

        if initial is not None:
            self._fill(initial)
        self._update_prefixes(keep_tracking=initial.tracking_number if initial else "")
        self._on_payer(None)
        self.add_place_suggestions(self.city, db)
        self.finish_layout("Sačuvaj izmene" if shipment_id is not None else "Sačuvaj pošiljku", width=580)
        if initial is not None and shipment_id is None:
            self.recipient.SetFocus()

    def _on_destroy(self, event) -> None:
        if event.GetEventObject() is self:
            self.suggestions.destroy()
        event.Skip()

    def _on_picked_up(self, _event=None) -> None:
        """„Kurir preuzeo“ upisuje današnji datum slanja (može se izmeniti); poništavanje ga briše."""
        self.sent.set_date(date.today() if self.picked_up.GetValue() else None)

    # --- popunjavanje ----------------------------------------------------------
    def _fill(self, d: ShipmentInput) -> None:
        cids = [c[0] for c in self.couriers]
        if d.courier_id in cids:
            self.courier.SetSelection(cids.index(d.courier_id))
        self.suggestions.enabled = False
        self.recipient.ChangeValue(d.recipient_name)
        self.suggestions.enabled = True
        self.kind.SetSelection(0 if d.recipient_kind == RecipientKind.PERSON else 1)
        self.phone.SetValue(d.recipient_phone)
        self.city.SetValue(d.city)
        self.article.SetValue(d.article)
        self.payer.SetSelection(0 if d.postage_payer == PostagePayer.SENDER else 1)
        self.postage.SetValue(d.postage)
        self.cod.SetValue(d.cod_amount)
        self.note.SetValue(d.note)
        self.picked_up.SetValue(d.picked_up)
        self.delivery.SetSelection(list(DeliveryStatus).index(d.delivery_status))
        if self.recipient_id:
            self._load_addresses(self.recipient_id)
        self.address.SetValue(d.address)

    def _payer(self) -> PostagePayer:
        return PostagePayer.SENDER if self.payer.GetSelection() == 0 else PostagePayer.RECIPIENT

    def _on_payer(self, _event) -> None:
        label = "Poštarina (RSD) *" if self._payer() == PostagePayer.SENDER else "Poštarina (ako je poznata)"
        self.postage.label_ctrl.SetLabel(label)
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
        self.panel.Layout()

    def _tracking_hint(self) -> str:
        """Pomoć u praznom polju: koliko cifara i primer broja izabrane kurirske službe."""
        prefixes, fmt = self._courier_prefixes(), self._courier_format()
        c = self._courier()
        example = (c[4] if c else None) or ""
        if prefixes:
            hint = "ostatak broja"
            if fmt:
                hint += f" ({format_digit_count(fmt) - len(prefixes[0])} cifara)"
            ex = compact(example)
            match = next((p for p in prefixes if ex.startswith(p)), None)
            if match:
                hint += f", npr. {ex[len(match):]}"
            return hint
        if fmt:
            return f"{format_digit_count(fmt)} cifara" + (f", npr. {example}" if example else "")
        return f"npr. {example}" if example else ""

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
            name, kind, phone, address, city = r.name, r.kind, r.phone, r.address, r.city
        self.recipient.ChangeValue(name)
        self.recipient.SetInsertionPointEnd()
        self.recipient_id = recipient_id
        self.kind.SetSelection(0 if kind == RecipientKind.PERSON.value else 1)
        self.phone.SetValue(phone or "")
        self._load_addresses(recipient_id)
        first = self._addresses[0] if self._addresses else ("", "")
        self.address.SetValue(address or first[0])
        self.city.ChangeValue(city or first[1])  # bez otvaranja liste predloga za mesto
        self.phone.SetFocus()

    _pick_recipient = pick_recipient

    def _load_addresses(self, recipient_id: int) -> None:
        with self.db.session() as s:
            self._addresses = recipient_addresses(s, recipient_id)
        self.address.Set([a for a, _c in self._addresses])

    def _on_address_chosen(self, _event) -> None:
        idx = self.address.GetSelection()
        if 0 <= idx < len(self._addresses):
            self.city.ChangeValue(self._addresses[idx][1])

    def handle_special_key(self, key: int, focused: wx.Window) -> bool:
        if focused is self.recipient or focused is self.suggestions.listbox:
            return self.suggestions.handle_key(key)
        return super().handle_special_key(key, focused)

    # --- čuvanje ---------------------------------------------------------------
    def build_input(self) -> ShipmentInput:
        sent = self.sent.get_date()  # DateError ako datum nije ispravan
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
            delivery_status=list(DeliveryStatus)[self.delivery.GetSelection()],
        )

    def save(self) -> bool:
        try:
            data = self.build_input()
        except DateError as err:
            show_errors(self, [f"Datum slanja: {err}"])
            self.sent.SetFocus()
            return False
        try:
            with self.db.session() as s:
                if self.shipment_id is None:
                    self.saved_id = create_shipment(s, data).id
                else:
                    self.saved_id = update_shipment(s, self.shipment_id, data).id
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True


# --- kurirska služba ---------------------------------------------------------
class CourierDialog(_FormDialog):
    def __init__(self, parent, db: Database, courier_id: int | None = None):
        super().__init__(parent, "Nova kurirska služba" if courier_id is None else "Izmena kurirske službe")
        self.db = db
        self.courier_id = courier_id
        p = self.panel
        self.name = self.add_field("Naziv *", wx.TextCtrl(p))
        self.prefixes = self.add_field("Početci broja", wx.TextCtrl(p))
        self.prefixes.SetHint("npr. 688001, 688002 (prazno = bez ograničenja)")
        self.number_format = self.add_field("Oblik broja", wx.TextCtrl(p))
        self.number_format.SetHint("npr. ### ###/######## (# je cifra)")
        self.min_length = self.add_field("Najmanja dužina", wx.TextCtrl(p))
        self.max_length = self.add_field("Najveća dužina", wx.TextCtrl(p))
        self.digits_only = self.add_field("Samo cifre", wx.CheckBox(p, label="broj sadrži samo cifre"))
        self.example = self.add_field("Primer broja", wx.TextCtrl(p))
        self.example.SetHint("prikazuje se kao pomoć pri unosu pošiljke")
        self.tracking_url = self.add_field("Stranica za praćenje", wx.TextCtrl(p))
        self.tracking_url.SetHint("zvanična adresa, npr. https://www.cityexpress.rs/pracenje-posiljke")
        self.active = self.add_field("Aktivna", wx.CheckBox(p, label="nudi se pri unosu pošiljke"))
        self.active.SetValue(True)
        help_text = wx.StaticText(
            p, label="Ako je zadat oblik broja, dužina i „samo cifre“ se ne koriste:\n"
                     "broj mora imati onoliko cifara koliko oblik ima znakova #,\n"
                     "a razmaci i kose crte se dodaju automatski."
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
        self.finish_layout("Sačuvaj", width=540)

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


# --- primalac ----------------------------------------------------------------
class RecipientDialog(_FormDialog):
    def __init__(self, parent, db: Database, recipient_id: int | None = None):
        super().__init__(parent, "Novi primalac" if recipient_id is None else "Izmena primaoca")
        self.db = db
        self.recipient_id = recipient_id
        p = self.panel
        self.name = self.add_field("Ime i prezime / naziv *", wx.TextCtrl(p))
        self.kind = self.add_field(
            "Vrsta lica", wx.RadioBox(p, choices=[RecipientKind.PERSON.label, RecipientKind.COMPANY.label])
        )
        self.pib = self.add_field("PIB", wx.TextCtrl(p))
        self.mb = self.add_field("Matični broj", wx.TextCtrl(p))
        self.phone = self.add_field("Telefon", wx.TextCtrl(p))
        self.phone2 = self.add_field("Dodatni telefon", wx.TextCtrl(p))
        self.address = self.add_field("Adresa", wx.TextCtrl(p))
        self.city = self.add_field("Mesto", wx.TextCtrl(p))
        self.note = self.add_field("Napomena", wx.TextCtrl(p))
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
        self.finish_layout("Sačuvaj primaoca")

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
KEEP = "— ne menjaj —"


class StatusDialog(wx.Dialog):
    """Ručna promena statusa preuzimanja i isporuke za jednu ili više označenih pošiljaka."""

    def __init__(self, parent, count: int):
        super().__init__(parent, title="Promena statusa")
        self.count = count
        info = wx.StaticText(self, label=f"Označeno pošiljaka: {count}")
        self.pickup = wx.RadioBox(self, label="Preuzimanje", choices=[KEEP] + [s.label for s in PickupStatus],
                                  majorDimension=1, style=wx.RA_SPECIFY_COLS)
        self.delivery = wx.RadioBox(self, label="Isporuka", choices=[KEEP] + [s.label for s in DeliveryStatus],
                                    majorDimension=1, style=wx.RA_SPECIFY_COLS)
        buttons = wx.StdDialogButtonSizer()
        ok = wx.Button(self, wx.ID_OK, "Primeni")
        ok.SetDefault()
        ok.Bind(wx.EVT_BUTTON, self._on_ok)
        buttons.AddButton(ok)
        buttons.AddButton(wx.Button(self, wx.ID_CANCEL, "Otkaži"))
        buttons.Realize()
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.pickup, 1, wx.EXPAND | wx.RIGHT, 10)
        row.Add(self.delivery, 1, wx.EXPAND)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(info, 0, wx.ALL, 12)
        sizer.Add(row, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    def chosen_pickup(self) -> bool | None:
        idx = self.pickup.GetSelection()
        return None if idx == 0 else list(PickupStatus)[idx - 1] == PickupStatus.PICKED_UP

    def chosen_delivery(self) -> DeliveryStatus | None:
        idx = self.delivery.GetSelection()
        return None if idx == 0 else list(DeliveryStatus)[idx - 1]

    def _on_ok(self, _event) -> None:
        if self.chosen_pickup() is None and self.chosen_delivery() is None:
            show_errors(self, ["Izaberite bar jedan novi status."])
            return
        if self.count > 1 and not confirm(self, f"Promeniti status za {self.count} pošiljaka?"):
            return
        self.EndModal(wx.ID_OK)
