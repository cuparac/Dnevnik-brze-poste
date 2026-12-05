"""Forme za unos firme i pošiljke."""

from __future__ import annotations

from datetime import date

import wx
import wx.adv

from dnevnik.dates import DateError, format_date, parse_date
from dnevnik.db.models import PostagePayer
from dnevnik.db.session import Database
from dnevnik.services import ValidationError
from dnevnik.services.companies import CompanyInput, create_company, list_companies
from dnevnik.services.couriers import list_couriers
from dnevnik.services.shipments import ShipmentInput, create_shipment, normalize_tracking


def show_errors(parent: wx.Window, errors: list[str]) -> None:
    wx.MessageBox("\n".join(errors), "Proverite unete podatke", wx.OK | wx.ICON_WARNING, parent)


class _FormDialog(wx.Dialog):
    """Zajednički raspored: oznake levo, polja desno; Enter prelazi na sledeće polje."""

    def __init__(self, parent, title: str):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.panel = wx.Panel(self)
        self.form = wx.FlexGridSizer(cols=2, vgap=8, hgap=12)
        self.form.AddGrowableCol(1, 1)
        self._fields: list[wx.Window] = []
        self.Bind(wx.EVT_CHAR_HOOK, self._on_char_hook)

    def add_field(self, label: str, ctrl: wx.Window, row: wx.Sizer | None = None) -> wx.Window:
        """Dodaje red forme; `row` je opcioni sizer sa više kontrola (fokus i Enter idu na `ctrl`)."""
        text = wx.StaticText(self.panel, label=label)
        self.form.Add(text, 0, wx.ALIGN_CENTER_VERTICAL)
        self.form.Add(row if row is not None else ctrl, 1, wx.EXPAND)
        self._fields.append(ctrl)
        ctrl.label_ctrl = text
        return ctrl

    def finish_layout(self, ok_label: str) -> None:
        buttons = wx.StdDialogButtonSizer()
        self.ok_button = wx.Button(self.panel, wx.ID_OK, ok_label)
        self.ok_button.SetDefault()
        buttons.AddButton(self.ok_button)
        buttons.AddButton(wx.Button(self.panel, wx.ID_CANCEL, "Otkaži"))
        buttons.Realize()
        self.ok_button.Bind(wx.EVT_BUTTON, self._on_ok)
        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(self.form, 1, wx.EXPAND | wx.ALL, 16)
        outer.Add(buttons, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 16)
        self.panel.SetSizer(outer)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.panel, 1, wx.EXPAND)
        self.SetSizerAndFit(sizer)
        self.SetMinSize((460, self.GetSize().height))
        self.SetSize((480, self.GetSize().height))
        self.CentreOnParent()
        if self._fields:
            self._fields[0].SetFocus()

    def _on_char_hook(self, event: wx.KeyEvent) -> None:
        focused = wx.Window.FindFocus()
        if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and focused in self._fields:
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


class CompanyDialog(_FormDialog):
    def __init__(self, parent, db: Database):
        super().__init__(parent, "Nova firma")
        self.db = db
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
        self.finish_layout("Sačuvaj firmu")

    def save(self) -> bool:
        data = CompanyInput(
            name=self.name.GetValue(), pib=self.pib.GetValue(), registration_number=self.mb.GetValue(),
            address=self.address.GetValue(), city=self.city.GetValue(), phone=self.phone.GetValue(),
            email=self.email.GetValue(), note=self.note.GetValue(),
        )
        try:
            with self.db.session() as s:
                self.created_id = create_company(s, data).id
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True


class ShipmentDialog(_FormDialog):
    def __init__(self, parent, db: Database, active_company_id: int | None):
        super().__init__(parent, "Nova pošiljka")
        self.db = db
        p = self.panel
        with db.session() as s:
            self.companies = [(c.id, c.name) for c in list_companies(s)]
            self.couriers = [(c.id, c.name, c.prefixes) for c in list_couriers(s)]

        self.company = self.add_field("Firma pošiljalac *", wx.Choice(p, choices=[n for _i, n in self.companies]))
        ids = [i for i, _n in self.companies]
        self.company.SetSelection(ids.index(active_company_id) if active_company_id in ids else 0)
        self.courier = self.add_field("Kurirska služba *", wx.Choice(p, choices=[c[1] for c in self.couriers]))
        self.courier.SetSelection(0)
        # Datum je obično tekstualno polje (dan.mesec.godina) da ne zavisi od regionalnih podešavanja sistema.
        self.sent = wx.TextCtrl(p, value=format_date(date.today()))
        self.sent.SetHint("dd.mm.gggg.")
        self.calendar_button = wx.Button(p, label="Kalendar…", style=wx.BU_EXACTFIT)
        self.calendar_button.Bind(wx.EVT_BUTTON, self._on_calendar)
        date_row = wx.BoxSizer(wx.HORIZONTAL)
        date_row.Add(self.sent, 1, wx.EXPAND | wx.RIGHT, 6)
        date_row.Add(self.calendar_button, 0)
        self.add_field("Datum slanja *", self.sent, date_row)
        self.recipient = self.add_field("Primalac *", wx.TextCtrl(p))
        self.phone = self.add_field("Telefon", wx.TextCtrl(p))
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
        self.payer.Bind(wx.EVT_RADIOBOX, self._on_payer)
        self.courier.Bind(wx.EVT_CHOICE, lambda _e: self._update_prefixes())
        self._update_prefixes()
        self.finish_layout("Sačuvaj pošiljku")

    def _courier_prefixes(self) -> list[str]:
        idx = self.courier.GetSelection()
        return self.couriers[idx][2] if idx >= 0 else []

    def _update_prefixes(self) -> None:
        prefixes = self._courier_prefixes()
        self.prefix.Set(prefixes)
        if prefixes:
            self.prefix.SetSelection(0)
        self._tracking_row.Show(self.prefix, bool(prefixes))
        self.tracking.SetHint("ostatak broja" if prefixes else "")
        self.panel.Layout()

    def tracking_number(self) -> str:
        """Pun broj pošiljke: izabrani početak + ostatak (ako ostatak već ne počinje dozvoljenim početkom)."""
        rest = normalize_tracking(self.tracking.GetValue())
        prefixes = self._courier_prefixes()
        if rest and prefixes and not rest.startswith(tuple(prefixes)):
            return prefixes[self.prefix.GetSelection()] + rest
        return rest

    def _on_calendar(self, _event) -> None:
        try:
            current = parse_date(self.sent.GetValue())
        except DateError:
            current = date.today()
        with CalendarDialog(self, current) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.sent.SetValue(format_date(dlg.selected))
        self.sent.SetFocus()

    def _payer(self) -> PostagePayer:
        return PostagePayer.SENDER if self.payer.GetSelection() == 0 else PostagePayer.RECIPIENT

    def _on_payer(self, _event) -> None:
        label = "Poštarina (RSD) *" if self._payer() == PostagePayer.SENDER else "Poštarina (ako je poznata)"
        self.postage.label_ctrl.SetLabel(label)
        self.panel.Layout()

    def save(self) -> bool:
        try:
            sent = parse_date(self.sent.GetValue())
        except DateError as err:
            show_errors(self, [f"Datum slanja: {err}"])
            self.sent.SetFocus()
            return False
        company_idx, courier_idx = self.company.GetSelection(), self.courier.GetSelection()
        data = ShipmentInput(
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
        )
        try:
            with self.db.session() as s:
                create_shipment(s, data)
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True


class CalendarDialog(wx.Dialog):
    """Izbor datuma mišem; dupli klik ili „Izaberi“ potvrđuje."""

    def __init__(self, parent, current: date):
        super().__init__(parent, title="Izaberite datum")
        self.selected = current
        self.calendar = wx.adv.CalendarCtrl(
            self, date=wx.DateTime.FromDMY(current.day, current.month - 1, current.year),
            style=wx.adv.CAL_MONDAY_FIRST | wx.adv.CAL_SHOW_HOLIDAYS,
        )
        self.calendar.Bind(wx.adv.EVT_CALENDAR, self._on_ok)
        buttons = wx.StdDialogButtonSizer()
        ok = wx.Button(self, wx.ID_OK, "Izaberi")
        ok.SetDefault()
        ok.Bind(wx.EVT_BUTTON, self._on_ok)
        buttons.AddButton(ok)
        buttons.AddButton(wx.Button(self, wx.ID_CANCEL, "Otkaži"))
        buttons.Realize()
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.calendar, 0, wx.ALL | wx.ALIGN_CENTER, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizerAndFit(sizer)
        self.CentreOnParent()

    def pick(self) -> date:
        dt = self.calendar.GetDate()
        return date(dt.GetYear(), dt.GetMonth() + 1, dt.GetDay())

    def _on_ok(self, _event) -> None:
        self.selected = self.pick()
        self.EndModal(wx.ID_OK)
