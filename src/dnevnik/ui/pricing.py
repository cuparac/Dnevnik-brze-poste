"""Šifarnici → Cenovnik kurira: pregled cena po kuriru, Excel šablon, uvoz i brisanje cenovnika."""

from __future__ import annotations

from pathlib import Path

import wx

from dnevnik import APP_NAME
from dnevnik.db.session import Database
from dnevnik.services import ValidationError
from dnevnik.services import pricing
from dnevnik.services.couriers import list_couriers
from dnevnik.ui import dialogs
from dnevnik.ui.widgets import fit_to_screen


class PriceListDialog(wx.Dialog):
    def __init__(self, parent, db: Database):
        super().__init__(parent, title="Cenovnik kurira", style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 720, 480)
        self.db = db
        with db.session() as s:
            self.couriers = [(c.id, c.name) for c in list_couriers(s, only_active=False)]
        self.courier = wx.Choice(self, choices=[n for _i, n in self.couriers])
        self.courier.SetSelection(0)
        self.courier.Bind(wx.EVT_CHOICE, lambda _e: self.load())
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        for i, (label, width) in enumerate((("Vrsta", 90), ("Težina / naziv", 260), ("Cena (RSD)", 120))):
            self.list.InsertColumn(i, label, width=self.FromDIP(width),
                                   format=wx.LIST_FORMAT_RIGHT if i == 2 else wx.LIST_FORMAT_LEFT)
        self.info = wx.StaticText(self, label="")
        buttons = wx.BoxSizer(wx.VERTICAL)
        for label, handler in (("Sačuvaj Excel šablon…", self.on_template), ("Uvezi cenovnik…", self.on_import),
                               ("Obriši cenovnik kurira", self.on_delete)):
            btn = wx.Button(self, label=label)
            btn.Bind(wx.EVT_BUTTON, lambda _e, h=handler: h())
            buttons.Add(btn, 0, wx.EXPAND | wx.BOTTOM, 6)
        buttons.AddStretchSpacer()
        close = wx.Button(self, wx.ID_CLOSE, "Zatvori")
        close.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        buttons.Add(close, 0, wx.EXPAND)
        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(wx.StaticText(self, label="Kurirska služba:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        top.Add(self.courier, 0)
        left = wx.BoxSizer(wx.VERTICAL)
        left.Add(top, 0, wx.BOTTOM, 8)
        left.Add(self.list, 1, wx.EXPAND)
        left.Add(self.info, 0, wx.TOP, 8)
        body = wx.BoxSizer(wx.HORIZONTAL)
        body.Add(left, 1, wx.EXPAND | wx.RIGHT, 10)
        body.Add(buttons, 0, wx.EXPAND)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(body, 1, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.CentreOnParent()
        self.load()

    def courier_id(self) -> int | None:
        idx = self.courier.GetSelection()
        return self.couriers[idx][0] if 0 <= idx < len(self.couriers) else None

    def load(self) -> None:
        self.list.DeleteAllItems()
        cid = self.courier_id()
        if cid is None:
            return
        with self.db.session() as s:
            rows = [pricing.item_label(i) for i in pricing.list_items(s, cid)]
        for row in rows:
            idx = self.list.InsertItem(self.list.GetItemCount(), row[0])
            self.list.SetItem(idx, 1, row[1])
            self.list.SetItem(idx, 2, row[2])
        self.info.SetLabel(f"Stavki u cenovniku: {len(rows)}" if rows else
                           "Kurir nema cenovnik. Sačuvajte Excel šablon, popunite ga i uvezite.")
        self.Layout()

    def on_template(self) -> Path | None:
        with wx.FileDialog(self, "Sačuvaj šablon cenovnika", defaultFile="cenovnik_kurira.xlsx",
                           wildcard="Excel (*.xlsx)|*.xlsx", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return None
            path = Path(dlg.GetPath())
        try:
            with self.db.session() as s:
                pricing.export_template(s, path)
        except OSError as err:
            wx.MessageBox(f"Šablon nije sačuvan:\n{err}", APP_NAME, wx.OK | wx.ICON_ERROR, self)
            return None
        dialogs.offer_open(self, path, "Šablon cenovnika je sačuvan (sa trenutnim cenama, ako ih ima):", APP_NAME)
        return path

    def on_import(self) -> None:
        with wx.FileDialog(self, "Izaberite popunjen šablon cenovnika", wildcard="Excel (*.xlsx)|*.xlsx",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = Path(dlg.GetPath())
        self.import_file(path)

    def import_file(self, path: Path) -> int:
        """Uvoz posle pregleda i potvrde; greške u fajlu se prikazuju i ništa se ne menja. Vraća broj stavki."""
        try:
            with self.db.session() as s:
                preview = pricing.preview_price_list(s, path)
        except pricing.PriceListError as err:
            dialogs.show_errors(self, [str(err)])
            return 0
        if preview.errors:
            dialogs.show_errors(self, ["Cenovnik nije uvezen; ispravite fajl:"] + preview.errors[:30])
            return 0
        text = "\n".join(preview.summary())
        if not dialogs.confirm(self, f"Uvesti cenovnik?\n\n{text}\n\nPostojeći cenovnik ovih kurira se zamenjuje."):
            return 0
        try:
            with self.db.session() as s:
                count = pricing.apply_price_list(s, preview)
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return 0
        first = next(iter(preview.items))
        ids = [i for i, _n in self.couriers]
        if first in ids:
            self.courier.SetSelection(ids.index(first))
        self.load()
        return count

    def on_delete(self) -> None:
        cid = self.courier_id()
        if cid is None or not self.list.GetItemCount():
            return
        name = self.courier.GetStringSelection()
        if not dialogs.confirm(self, f"Obrisati ceo cenovnik kurira {name}?\n\nVrsta i težina već unetih "
                                     "pošiljaka ostaju kakve jesu."):
            return
        with self.db.session() as s:
            pricing.delete_price_list(s, cid)
        self.load()
