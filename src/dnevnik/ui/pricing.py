"""Šifarnici → Cenovnik kurira: pregled cena po kuriru, ručni unos stavki, Excel šablon, uvoz i brisanje."""

from __future__ import annotations

from pathlib import Path

import wx

from dnevnik import APP_NAME
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.services import ValidationError
from dnevnik.services import pricing
from dnevnik.services.couriers import list_couriers
from dnevnik.ui import dialogs
from dnevnik.ui.widgets import fit_to_screen

KIND_CHOICES = [(pricing.KIND_WEIGHT, tr("Paket po težini („do X kg“)")),
                (pricing.KIND_SPECIAL, tr("Posebna stavka (jedinstvena cena, npr. putnička guma)"))]


class PriceItemDialog(dialogs._FormDialog):
    """Jedna stavka cenovnika: paket po težini (težina do, cena) ili posebna stavka (naziv, cena)."""

    def __init__(self, parent, db: Database, courier_id: int, courier_name: str, item_id: int | None = None):
        super().__init__(parent, (tr("Nova stavka cenovnika") if item_id is None else tr("Izmena stavke cenovnika"))
                         + f" — {courier_name}")
        self.db = db
        self.courier_id = courier_id
        self.item_id = item_id
        p = self.panel
        self.kind = self.add_field(tr("Vrsta"), wx.Choice(p, choices=[label for _k, label in KIND_CHOICES]))
        self.kind.SetSelection(0)
        self.weight = self.add_field(tr("Težina do (kg) *"), wx.TextCtrl(p))
        self.weight.SetHint(tr("npr. 2 ili 0,5"))
        self.name = self.add_field(tr("Naziv *"), wx.ComboBox(p, choices=[pricing.display_kind(k) for k in pricing.BASIC_KINDS], style=wx.CB_DROPDOWN))
        self.price = self.add_field(tr("Cena (RSD) *"), wx.TextCtrl(p))
        self.price.SetHint(tr("npr. 450,00"))
        if item_id is not None:
            from dnevnik.db.models import PriceItem

            with db.session() as s:
                d = pricing.item_to_input(s.get(PriceItem, item_id))
            self.kind.SetSelection([k for k, _l in KIND_CHOICES].index(d.kind))
            self.weight.SetValue(d.weight)
            self.name.SetValue(d.name)
            self.price.SetValue(d.price)
        self.kind.Bind(wx.EVT_CHOICE, lambda _e: self._update_kind())
        self.show_field(self.name, True)
        self.finish_layout(tr("Sačuvaj stavku"), width=480)
        self._update_kind()

    def item_kind(self) -> str:
        return KIND_CHOICES[self.kind.GetSelection()][0]

    def _update_kind(self) -> None:
        weight = self.item_kind() == pricing.KIND_WEIGHT
        self.show_field(self.weight, weight)
        self.show_field(self.name, not weight)

    def save(self) -> bool:
        weight = self.item_kind() == pricing.KIND_WEIGHT
        data = pricing.PriceItemInput(self.item_kind(), "" if weight else self.name.GetValue(),
                                      self.weight.GetValue() if weight else "", self.price.GetValue())
        try:
            with self.db.session() as s:
                if self.item_id is None:
                    self.item_id = pricing.create_item(s, self.courier_id, data).id
                else:
                    pricing.update_item(s, self.item_id, data)
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return False
        return True


class PriceListDialog(wx.Dialog):
    def __init__(self, parent, db: Database):
        super().__init__(parent, title=tr("Cenovnik kurira"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 720, 480)
        self.db = db
        with db.session() as s:
            self.couriers = [(c.id, c.name) for c in list_couriers(s, only_active=False)]
        self.courier = wx.Choice(self, choices=[n for _i, n in self.couriers])
        self.courier.SetSelection(0)
        self.courier.Bind(wx.EVT_CHOICE, lambda _e: self.load())
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        for i, (label, width) in enumerate(((tr("Vrsta"), 90), (tr("Težina / naziv"), 260), (tr("Cena (RSD)"), 120))):
            self.list.InsertColumn(i, label, width=self.FromDIP(width),
                                   format=wx.LIST_FORMAT_RIGHT if i == 2 else wx.LIST_FORMAT_LEFT)
        self.info = wx.StaticText(self, label="")
        buttons = wx.BoxSizer(wx.VERTICAL)
        self.item_ids: list[int] = []
        self.item_buttons: list[wx.Button] = []
        for label, handler, needs_item in (
                (tr("Dodaj stavku…"), self.on_add, False), (tr("Izmeni stavku…"), self.on_edit, True),
                (tr("Obriši stavku"), self.on_delete_item, True), (None, None, False),
                (tr("Sačuvaj Excel šablon…"), self.on_template, False), (tr("Uvezi cenovnik…"), self.on_import, False),
                (tr("Obriši cenovnik kurira"), self.on_delete, False)):
            if label is None:
                buttons.AddSpacer(10)
                continue
            btn = wx.Button(self, label=label)
            btn.Bind(wx.EVT_BUTTON, lambda _e, h=handler: h())
            buttons.Add(btn, 0, wx.EXPAND | wx.BOTTOM, 6)
            if needs_item:
                self.item_buttons.append(btn)
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda _e: self.on_edit())
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda _e: self._update_buttons())
        self.list.Bind(wx.EVT_LIST_ITEM_DESELECTED, lambda _e: self._update_buttons())
        buttons.AddStretchSpacer()
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        buttons.Add(close, 0, wx.EXPAND)
        top = wx.BoxSizer(wx.HORIZONTAL)
        top.Add(wx.StaticText(self, label=tr("Kurirska služba:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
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

    def load(self, select_id: int | None = None) -> None:
        self.list.DeleteAllItems()
        self.item_ids = []
        cid = self.courier_id()
        if cid is None:
            self._update_buttons()
            return
        with self.db.session() as s:
            items = pricing.list_items(s, cid)
            rows = [(i.id, pricing.item_label(i)) for i in items]
        for item_id, row in rows:
            idx = self.list.InsertItem(self.list.GetItemCount(), row[0])
            self.list.SetItem(idx, 1, row[1])
            self.list.SetItem(idx, 2, row[2])
            self.item_ids.append(item_id)
            if item_id == select_id:
                self.list.Select(idx)
                self.list.EnsureVisible(idx)
        self.info.SetLabel(tr("Stavki u cenovniku: {0}", len(rows)) if rows else
                           tr("Kurir nema cenovnik. Dodajte stavke (Dodaj stavku…) ili uvezite popunjen Excel šablon."))
        self._update_buttons()
        self.Layout()

    def selected_item(self) -> int | None:
        idx = self.list.GetFirstSelected()
        return self.item_ids[idx] if 0 <= idx < len(self.item_ids) else None

    def _update_buttons(self) -> None:
        for btn in self.item_buttons:
            btn.Enable(self.selected_item() is not None)

    def on_add(self) -> int | None:
        cid = self.courier_id()
        if cid is None:
            return None
        with PriceItemDialog(self, self.db, cid, self.courier.GetStringSelection()) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return None
            item_id = dlg.item_id
        self.load(item_id)
        return item_id

    def on_edit(self) -> bool:
        cid, item_id = self.courier_id(), self.selected_item()
        if cid is None or item_id is None:
            return False
        with PriceItemDialog(self, self.db, cid, self.courier.GetStringSelection(), item_id) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return False
        self.load(item_id)
        return True

    def on_delete_item(self) -> bool:
        item_id = self.selected_item()
        if item_id is None:
            return False
        idx = self.list.GetFirstSelected()
        what = f"{self.list.GetItemText(idx, 1)} — {self.list.GetItemText(idx, 2)} RSD"
        if not dialogs.confirm(self, tr("Obrisati stavku cenovnika „{0}“?\n\nVeć unete pošiljke ostaju kakve jesu.", what)):
            return False
        with self.db.session() as s:
            pricing.delete_item(s, item_id)
        self.load()
        return True

    def on_template(self) -> Path | None:
        with wx.FileDialog(self, tr("Sačuvaj šablon cenovnika"), defaultFile="cenovnik_kurira.xlsx",
                           wildcard="Excel (*.xlsx)|*.xlsx", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return None
            path = Path(dlg.GetPath())
        try:
            with self.db.session() as s:
                pricing.export_template(s, path)
        except OSError as err:
            wx.MessageBox(tr("Šablon nije sačuvan:\n{0}", err), APP_NAME, wx.OK | wx.ICON_ERROR, self)
            return None
        dialogs.offer_open(self, path, tr("Šablon cenovnika je sačuvan (sa trenutnim cenama, ako ih ima):"), APP_NAME)
        return path

    def on_import(self) -> None:
        with wx.FileDialog(self, tr("Izaberite popunjen šablon cenovnika"), wildcard="Excel (*.xlsx)|*.xlsx",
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
            dialogs.show_errors(self, [tr("Cenovnik nije uvezen; ispravite fajl:")] + preview.errors[:30])
            return 0
        text = "\n".join(preview.summary())
        if not dialogs.confirm(self, tr("Uvesti cenovnik?\n\n{0}\n\nPostojeći cenovnik ovih kurira se zamenjuje.", text)):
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
        if not dialogs.confirm(self, tr("Obrisati ceo cenovnik kurira {0}?\n\nVrsta i težina već unetih pošiljaka ostaju "
                                        "kakve jesu.", name)):
            return
        with self.db.session() as s:
            pricing.delete_price_list(s, cid)
        self.load()
