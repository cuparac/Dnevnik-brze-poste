"""Prozor „Obrisane pošiljke“: pregled obrisanih pošiljaka i vraćanje u evidenciju."""

from __future__ import annotations

import wx

from dnevnik.dates import format_date
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.money import format_amount
from dnevnik.services.shipments import list_deleted, restore_shipments
from dnevnik.ui import dialogs
from dnevnik.ui.widgets import fit_to_screen

COLUMNS = [(tr("Obrisana"), 130), (tr("Datum slanja"), 95), (tr("Firma"), 140), (tr("Kurir"), 100), (tr("Primalac"), 180),
           (tr("Broj pošiljke"), 140), (tr("Poštarina"), 85), (tr("Otkup"), 85)]
MONEY_COLS = (6, 7)


class DeletedShipmentsDialog(wx.Dialog):
    """Obrisane pošiljke izabrane firme (ili svih firmi); označene se vraćaju posle potvrde."""

    def __init__(self, parent, db: Database, company_id: int | None, company_label: str):
        super().__init__(parent, title=tr("Obrisane pošiljke"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 1000, 520)
        self.db, self.company_id = db, company_id
        self.ids: list[int] = []
        self.restored: list[int] = []
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT)
        for i, (label, width) in enumerate(COLUMNS):
            self.list.InsertColumn(i, label, width=self.FromDIP(width),
                                   format=wx.LIST_FORMAT_RIGHT if i in MONEY_COLS else wx.LIST_FORMAT_LEFT)
        self.info = wx.StaticText(self)
        self.restore_button = wx.Button(self, label=tr("Vrati označene"))
        self.restore_button.Bind(wx.EVT_BUTTON, lambda e: self.on_restore())
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.update_buttons())
        self.list.Bind(wx.EVT_LIST_ITEM_DESELECTED, lambda e: self.update_buttons())
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.on_restore())

        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.Add(self.info, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        bottom.Add(self.restore_button, 0, wx.RIGHT, 6)
        bottom.Add(close, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label=tr("Firma: {0}. Označite pošiljke (Ctrl ili Shift za više) i kliknite „Vrati "
                                               "označene“. Vraćanje se upisuje u istoriju pošiljke.", company_label)),
                  0, wx.ALL, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(bottom, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.reload()
        self.CentreOnParent()

    def reload(self) -> None:
        with self.db.session() as s:
            rows = list_deleted(s, self.company_id)
        self.list.DeleteAllItems()
        self.ids = []
        for r in rows:
            deleted = r.deleted_at.strftime("%d.%m.%Y. %H:%M") if r.deleted_at else "—"
            idx = self.list.InsertItem(self.list.GetItemCount(), deleted)
            for col, value in enumerate([format_date(r.sent_date), r.company_name, r.courier_name, r.recipient_name,
                                         r.tracking_number or "", format_amount(r.postage),
                                         format_amount(r.cod_amount)], start=1):
                self.list.SetItem(idx, col, value)
            self.ids.append(r.id)
        self.info.SetLabel(tr("Obrisanih pošiljaka: {0}", len(rows)) if rows else tr("Nema obrisanih pošiljaka."))
        self.update_buttons()

    def selected_ids(self) -> list[int]:
        out, idx = [], self.list.GetFirstSelected()
        while idx != -1:
            out.append(self.ids[idx])
            idx = self.list.GetNextSelected(idx)
        return out

    def select_all(self) -> None:
        for i in range(self.list.GetItemCount()):
            self.list.Select(i)
        self.update_buttons()

    def update_buttons(self) -> None:
        self.restore_button.Enable(bool(self.selected_ids()))

    def on_restore(self) -> int:
        ids = self.selected_ids()
        if not ids:
            return 0
        text = (tr("Vratiti označenu pošiljku u evidenciju?") if len(ids) == 1
                else tr("Vratiti {0} označenih pošiljaka u evidenciju?", len(ids)))
        if not dialogs.confirm(self, text, tr("Vraćanje obrisanih pošiljaka")):
            return 0
        return self.restore(ids)

    def restore(self, ids: list[int]) -> int:
        with self.db.session() as s:
            count = restore_shipments(s, ids)
        self.restored += ids
        self.reload()
        return count
