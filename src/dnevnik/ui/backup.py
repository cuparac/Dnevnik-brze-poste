"""Prozor „Rezervne kopije“: ručna kopija, vraćanje baze iz kopije, automatska kopija, evidencija."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Callable

import wx

from dnevnik.i18n import tr
from dnevnik.ui.appearance import error_text
from dnevnik.services.backup import (
    KIND_LABELS,
    BackupError,
    auto_settings,
    backup_with_record,
    check_backup_file,
    compact_database,
    list_records,
    restore_backup,
    save_auto_settings,
)
from dnevnik.ui import dialogs
from dnevnik.ui.widgets import fit_to_screen, small_screen


def _size(n: int | None) -> str:
    if n is None:
        return ""
    return f"{n / 1024 / 1024:.1f} MB" if n >= 1024 * 1024 else f"{max(1, n // 1024)} KB"


class FolderField(wx.BoxSizer):
    """Polje za folder sa dugmetom „Izaberi…“ (sistemski DirPickerCtrl na Windows-u piše „Browse“)."""

    def __init__(self, parent: wx.Window, message: str):
        super().__init__(wx.HORIZONTAL)
        self.text = wx.TextCtrl(parent)
        self.button = button = wx.Button(parent, label=tr("Izaberi…"))
        button.Bind(wx.EVT_BUTTON, lambda e: self._choose(parent, message))
        self.Add(self.text, 1, wx.EXPAND | wx.RIGHT, 6)
        self.Add(button, 0)

    def _choose(self, parent: wx.Window, message: str) -> None:
        with wx.DirDialog(parent.GetTopLevelParent(), message, defaultPath=self.GetPath()) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.SetPath(dlg.GetPath())

    def Enable(self, enable: bool = True) -> None:  # noqa: N802
        self.text.Enable(enable)
        self.button.Enable(enable)

    def GetPath(self) -> str:  # noqa: N802 - isti nazivi kao wx kontrole
        return self.text.GetValue()

    def SetPath(self, path: str) -> None:  # noqa: N802
        self.text.SetValue(path)


class BackupDialog(wx.Dialog):
    """`on_restored(new_db)` javlja glavnom prozoru da je baza zamenjena (stara veza je zatvorena)."""

    def __init__(self, parent, db, on_restored: Callable[[object], None]):
        super().__init__(parent, title=tr("Rezervne kopije"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 900, 560)
        self.db = db
        self.on_restored = on_restored

        make = wx.Button(self, label=tr("Napravi kopiju sada…"))
        make.Bind(wx.EVT_BUTTON, lambda e: self.on_backup())
        restore = wx.Button(self, label=tr("Vrati bazu iz kopije…"))
        restore.Bind(wx.EVT_BUTTON, lambda e: self.on_restore())
        actions = wx.BoxSizer(wx.HORIZONTAL)
        compact = wx.Button(self, label=tr("Sažmi i proveri bazu…"))
        compact.SetToolTip(tr("Provera ispravnosti baze i smanjenje fajla posle brisanja mnogo pošiljaka "
                           "(pre toga se pravi kopija baze)."))
        compact.Bind(wx.EVT_BUTTON, lambda e: self.on_compact())
        actions.Add(make, 0, wx.RIGHT, 8)
        actions.Add(restore, 0, wx.RIGHT, 8)
        actions.Add(compact, 0)

        box = wx.StaticBoxSizer(wx.VERTICAL, self, tr("Automatska kopija"))
        sb = box.GetStaticBox()
        self.auto = wx.CheckBox(sb, label=tr("Napravi kopiju pri svakom zatvaranju programa"))
        self.folder = FolderField(sb, tr("Folder za automatske kopije"))
        self.keep = wx.SpinCtrl(sb, min=1, max=100, initial=7)
        save = wx.Button(sb, label=tr("Sačuvaj podešavanja"))
        save.Bind(wx.EVT_BUTTON, lambda e: self.save_settings())
        grid = wx.FlexGridSizer(cols=2, vgap=6, hgap=10)
        grid.AddGrowableCol(1, 1)
        grid.Add((0, 0))
        grid.Add(self.auto)
        grid.Add(wx.StaticText(sb, label=tr("Folder:")), 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self.folder, 1, wx.EXPAND)
        grid.Add(wx.StaticText(sb, label=tr("Čuvaj poslednjih:")), 0, wx.ALIGN_CENTER_VERTICAL)
        krow = wx.BoxSizer(wx.HORIZONTAL)
        krow.Add(self.keep, 0, wx.RIGHT, 6)
        krow.Add(wx.StaticText(sb, label=tr("automatskih kopija, i po jednu za 7 dana i 4 nedelje")), 0, wx.ALIGN_CENTER_VERTICAL)
        krow.Add(save, 0, wx.LEFT | wx.ALIGN_CENTER_VERTICAL, 16)
        grid.Add(krow)
        box.Add(grid, 0, wx.EXPAND | wx.ALL, 8)
        advice = (tr("Savet: izaberite folder na drugom disku ili USB-u — kopija na istom disku "
                                        "ne štiti od kvara diska.\nDruga kopija na još jednom mestu uključuje se u Datoteka → "
                                        "Podešavanja…"))
        if small_screen(self):  # na niskom ekranu savet je u oblačiću, da za evidenciju ostane mesta
            self.folder.text.SetToolTip(advice)
        else:
            box.Add(wx.StaticText(sb, label=advice), 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        for i, (label, width) in enumerate([(tr("Datum i vreme"), 140), (tr("Vrsta"), 130), (tr("Rezultat"), 80),
                                             (tr("Veličina"), 80), (tr("Fajl / poruka"), 420)]):
            self.list.InsertColumn(i, label, width=self.FromDIP(width))
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(actions, 0, wx.ALL, 12)
        sizer.Add(box, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(wx.StaticText(self, label=tr("Evidencija kopija i vraćanja:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(close, 0, wx.ALIGN_RIGHT | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizer(sizer)
        self.load_settings()
        self.reload()
        self.CentreOnParent()

    def load_settings(self) -> None:
        with self.db.session() as s:
            cfg = auto_settings(s, self.db.path)
        self.auto.SetValue(cfg.enabled)
        self.folder.SetPath(str(cfg.folder))
        self.keep.SetValue(cfg.keep)

    def save_settings(self) -> bool:
        folder = self.folder.GetPath().strip()
        if not folder:
            dialogs.show_errors(self, [tr("Izaberite folder za automatske kopije.")])
            return False
        try:
            with self.db.session() as s:
                # Druga kopija se podešava u Datoteka → Podešavanja…; ovde ostaje kakva jeste.
                save_auto_settings(s, replace(auto_settings(s, self.db.path), enabled=self.auto.GetValue(),
                                              folder=Path(folder), keep=self.keep.GetValue()))
        except BackupError as err:
            dialogs.show_errors(self, [str(err)])
            return False
        wx.MessageBox(tr("Podešavanja automatske kopije su sačuvana."), tr("Rezervne kopije"),
                      wx.OK | wx.ICON_INFORMATION, self)
        return True

    def reload(self) -> None:
        with self.db.session() as s:
            records = list_records(s)
        self.list.DeleteAllItems()
        for r in records:
            idx = self.list.InsertItem(self.list.GetItemCount(), r.created_at.strftime("%d.%m.%Y. %H:%M:%S"))
            text = r.path + (f" — {r.message}" if r.message else "")
            for c, v in enumerate([KIND_LABELS.get(r.kind, r.kind), tr("U redu") if r.ok else tr("Neuspešno"),
                                   _size(r.size_bytes), text], start=1):
                self.list.SetItem(idx, c, v)
            if not r.ok:
                self.list.SetItemTextColour(idx, error_text())

    def backup_to(self, folder: Path) -> Path | None:
        try:
            path = backup_with_record(self.db, folder)
        except BackupError as err:
            self.reload()
            wx.MessageBox(tr("Rezervna kopija nije napravljena:\n{0}", err), tr("Rezervne kopije"), wx.OK | wx.ICON_ERROR, self)
            return None
        self.reload()
        return path

    def on_backup(self) -> None:
        with wx.DirDialog(self, tr("Izaberite folder za rezervnu kopiju"), style=wx.DD_DEFAULT_STYLE) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            folder = Path(dlg.GetPath())
        path = self.backup_to(folder)
        if path:
            wx.MessageBox(tr("Rezervna kopija je napravljena i proverena:\n{0}", path), tr("Rezervne kopije"),
                          wx.OK | wx.ICON_INFORMATION, self)

    def on_compact(self, ask: bool = True) -> bool:
        if ask and not dialogs.confirm(
            self,
            tr("Proveriti ispravnost baze i sažeti je?\n\nPre toga program pravi kopiju baze u folderu automatskih "
            "kopija. Sa velikom bazom ovo može potrajati nekoliko sekundi."),
            tr("Sažmi i proveri bazu"),
        ):
            return False
        try:
            with wx.BusyCursor():
                result = compact_database(self.db)
        except BackupError as err:
            self.reload()
            wx.MessageBox(str(err), tr("Sažmi i proveri bazu"), wx.OK | wx.ICON_ERROR, self)
            return False
        self.reload()
        if ask:
            wx.MessageBox(tr("Baza je ispravna i sažeta: {0} → {1}.\n\nKopija baze od pre sažimanja:\n{2}", _size(result.size_before), _size(result.size_after), result.safety_copy),
                          tr("Sažmi i proveri bazu"), wx.OK | wx.ICON_INFORMATION, self)
        return True

    def on_restore(self) -> None:
        with wx.FileDialog(self, tr("Izaberite rezervnu kopiju"), wildcard=tr("Baza (*.sqlite3)|*.sqlite3|Svi fajlovi|*"),
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            source = Path(dlg.GetPath())
        self.restore_from(source)

    def restore_from(self, source: Path) -> bool:
        try:
            check_backup_file(source)
        except BackupError as err:
            dialogs.show_errors(self, [str(err)])
            return False
        if not dialogs.confirm(
            self,
            tr("Vratiti bazu iz kopije?\n{0}\n\nSvi trenutni podaci biće zamenjeni podacima iz "
               "kopije. Pre zamene program automatski pravi kopiju trenutne baze, pa se i ovo "
               "može poništiti.", source),
            tr("Vraćanje baze"),
        ):
            return False
        try:
            with wx.BusyCursor():
                result = restore_backup(self.db, source)
        except BackupError as err:
            wx.MessageBox(str(err), tr("Vraćanje baze"), wx.OK | wx.ICON_ERROR, self)
            return False
        self.db = result.db
        self.on_restored(result.db)
        self.load_settings()
        self.reload()
        wx.MessageBox(tr("Baza je vraćena iz kopije.\n\nKopija baze od pre vraćanja:\n{0}", result.safety_copy),
                      tr("Vraćanje baze"), wx.OK | wx.ICON_INFORMATION, self)
        return True
