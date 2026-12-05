"""Forme za unos firme i pošiljke."""

from __future__ import annotations

from datetime import date

import wx
import wx.adv

from dnevnik.db.models import PostagePayer
from dnevnik.db.session import Database
from dnevnik.services import ValidationError
from dnevnik.services.companies import CompanyInput, create_company, list_companies
from dnevnik.services.couriers import list_couriers
from dnevnik.services.shipments import ShipmentInput, create_shipment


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

    def add_field(self, label: str, ctrl: wx.Window) -> wx.Window:
        text = wx.StaticText(self.panel, label=label)
        self.form.Add(text, 0, wx.ALIGN_CENTER_VERTICAL)
        self.form.Add(ctrl, 1, wx.EXPAND)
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
            if focused is self._fields[-1]:
                self._on_ok(None)
            else:
                focused.Navigate(wx.NavigationKeyEvent.IsForward)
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
            self.couriers = [(c.id, c.name) for c in list_couriers(s)]

        self.company = self.add_field("Firma pošiljalac *", wx.Choice(p, choices=[n for _i, n in self.companies]))
        ids = [i for i, _n in self.companies]
        self.company.SetSelection(ids.index(active_company_id) if active_company_id in ids else 0)
        self.courier = self.add_field("Kurirska služba *", wx.Choice(p, choices=[n for _i, n in self.couriers]))
        self.courier.SetSelection(0)
        self.sent = self.add_field(
            "Datum slanja *", wx.adv.DatePickerCtrl(p, style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY)
        )
        self.recipient = self.add_field("Primalac *", wx.TextCtrl(p))
        self.phone = self.add_field("Telefon", wx.TextCtrl(p))
        self.article = self.add_field("Artikal", wx.TextCtrl(p))
        self.payer = self.add_field(
            "Poštarinu plaća", wx.RadioBox(p, choices=[PostagePayer.SENDER.label, PostagePayer.RECIPIENT.label])
        )
        self.postage = self.add_field("Poštarina (RSD) *", wx.TextCtrl(p))
        self.cod = self.add_field("Otkup (RSD)", wx.TextCtrl(p))
        self.tracking = self.add_field("Broj pošiljke", wx.TextCtrl(p))
        self.payer.Bind(wx.EVT_RADIOBOX, self._on_payer)
        self.finish_layout("Sačuvaj pošiljku")

    def _payer(self) -> PostagePayer:
        return PostagePayer.SENDER if self.payer.GetSelection() == 0 else PostagePayer.RECIPIENT

    def _on_payer(self, _event) -> None:
        label = "Poštarina (RSD) *" if self._payer() == PostagePayer.SENDER else "Poštarina (ako je poznata)"
        self.postage.label_ctrl.SetLabel(label)
        self.panel.Layout()

    def save(self) -> bool:
        dt = self.sent.GetValue()
        sent = date(dt.GetYear(), dt.GetMonth() + 1, dt.GetDay()) if dt.IsValid() else None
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
            tracking_number=self.tracking.GetValue(),
        )
        try:
            with self.db.session() as s:
                create_shipment(s, data)
        except ValidationError as err:
            show_errors(self, err.errors)
            return False
        return True
