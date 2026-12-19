"""Uvoz šifarnika (artikli, primaoci) iz Excel (.xlsx, .xls) ili CSV fajla.

Izbor fajla → program pogodi koja kolona fajla je koji podatak (korisnik može da promeni) → pregled svih redova
(novo, izmena/dopuna, bez izmene, greška) → upis tek posle potvrde.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import wx
import wx.grid as gridlib

from dnevnik import APP_NAME
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.services import ValidationError
from dnevnik.services.importer import ACTION_DUPLICATE, ACTION_ERROR, ACTION_NEW, ACTION_UPDATE
from dnevnik.services.tables import WILDCARD, ImportField, Table, TableError, guess_mapping, missing_required, read_table
from dnevnik.ui import dialogs
from dnevnik.ui.data_io import action_colours
from dnevnik.ui.widgets import fit_to_screen

NOT_IMPORTED = tr("— ne uvozi se —")


@dataclass
class ImportSpec:
    title: str  # npr. „Uvoz artikala“
    what: str  # npr. „artikala“ (u porukama)
    fields: list[ImportField]
    preview: Callable  # (session, table, mapping) -> ImportPreview
    apply: Callable  # (session, preview) -> (novih, izmenjenih)
    template: Callable[[Path], Path]
    template_name: str
    colours: dict[str, str]  # akcija → boja iz pregleda uvoza pošiljaka (ACTION_NEW/UPDATE/DUPLICATE/ERROR)
    write_actions: tuple[str, ...]
    result: Callable[[int, int], str]  # tekst posle upisa


class TableImportDialog(wx.Dialog):
    def __init__(self, parent, db: Database, spec: ImportSpec):
        super().__init__(parent, title=spec.title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 1060, 640)
        self.db = db
        self.spec = spec
        self.table: Table | None = None
        self.preview = None
        self.imported = 0
        self.path: Path | None = None

        choose = wx.Button(self, label=tr("Izaberi fajl…"))
        choose.Bind(wx.EVT_BUTTON, lambda _e: self.on_choose())
        self.path_label = wx.StaticText(self, label=tr("Fajl nije izabran (Excel .xlsx ili .xls, CSV)."))
        self.file_info = wx.StaticText(self, label="")
        self.columns: dict[str, wx.Choice] = {}
        mapping_box = wx.FlexGridSizer(cols=4, vgap=6, hgap=10)
        mapping_box.AddGrowableCol(1, 1)
        mapping_box.AddGrowableCol(3, 1)
        for f in spec.fields:
            choice = wx.Choice(self, choices=[NOT_IMPORTED])
            choice.SetSelection(0)
            choice.Bind(wx.EVT_CHOICE, lambda _e: self.reload())
            choice.Disable()
            self.columns[f.key] = choice
            mapping_box.Add(wx.StaticText(self, label=f.label + (" *" if f.required else "")), 0,
                            wx.ALIGN_CENTER_VERTICAL)
            mapping_box.Add(choice, 1, wx.EXPAND)
        self.grid = gridlib.Grid(self)
        labels = [tr("Red"), tr("Akcija")] + [f.label for f in spec.fields] + [tr("Poruka")]
        self.grid.CreateGrid(0, len(labels))
        self.grid.EnableEditing(False)
        self.grid.SetRowLabelSize(0)
        for i, label in enumerate(labels):
            self.grid.SetColLabelValue(i, label)
            width = 50 if i == 0 else 90 if i == 1 else 300 if i == len(labels) - 1 else 130
            self.grid.SetColSize(i, self.FromDIP(width))
        self.info = wx.StaticText(self, label="")
        template = wx.Button(self, label=tr("Sačuvaj šablon…"))
        template.Bind(wx.EVT_BUTTON, lambda _e: self.on_template())
        self.import_button = wx.Button(self, label=tr("Uvezi"))
        self.import_button.Bind(wx.EVT_BUTTON, lambda _e: self.on_import())
        self.import_button.Disable()
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda _e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)

        file_row = wx.BoxSizer(wx.HORIZONTAL)
        file_row.Add(choose, 0, wx.RIGHT, 8)
        file_row.Add(self.path_label, 1, wx.ALIGN_CENTER_VERTICAL)
        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.Add(self.info, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        bottom.Add(template, 0, wx.RIGHT, 6)
        bottom.Add(self.import_button, 0, wx.RIGHT, 6)
        bottom.Add(close, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label=tr("Izaberite šablon programa ili bilo koji Excel/CSV fajl. Program sam "
                                            "pronalazi kolone po nazivu;\nako nije pogodio, izaberite kolonu fajla "
                                            "za svaki podatak. Ništa se ne upisuje dok ne potvrdite uvoz.")),
                  0, wx.ALL, 12)
        sizer.Add(file_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(self.file_info, 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(mapping_box, 0, wx.EXPAND | wx.ALL, 12)
        sizer.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(bottom, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        self.CentreOnParent()

    # --- fajl i kolone -------------------------------------------------------------------
    def on_choose(self) -> None:
        with wx.FileDialog(self, tr("Izaberite fajl za uvoz"), wildcard=WILDCARD,
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = Path(dlg.GetPath())
        self.load(path)

    def load(self, path: Path) -> bool:
        try:
            with wx.BusyCursor():
                table = read_table(path)
        except TableError as err:
            dialogs.show_errors(self, [str(err)])
            return False
        self.path, self.table = path, table
        self.path_label.SetLabel(str(path))
        where = tr("list „{0}“, ", table.sheet) if table.sheet else ""
        self.file_info.SetLabel(tr("{0}nazivi kolona u redu {1}, redova sa podacima: {2}", where, table.header_row, len(table.rows)))
        choices = [NOT_IMPORTED] + [f"{h}" for h in table.headers]
        mapping = guess_mapping(table.headers, self.spec.fields)
        for key, choice in self.columns.items():
            choice.Set(choices)
            choice.SetSelection(0 if mapping[key] is None else mapping[key] + 1)
            choice.Enable()
        self.Layout()
        return self.reload()

    def mapping(self) -> dict[str, int | None]:
        return {key: (c.GetSelection() - 1 if c.GetSelection() > 0 else None) for key, c in self.columns.items()}

    def set_column(self, key: str, header: str | None) -> None:
        """Izbor kolone fajla za podatak (None = ne uvozi se); koristi se i u testovima."""
        choice = self.columns[key]
        choice.SetSelection(0 if header is None else choice.FindString(header))
        self.reload()

    # --- pregled -------------------------------------------------------------------------
    def reload(self) -> bool:
        if self.table is None:
            return False
        mapping = self.mapping()
        missing = missing_required(mapping, self.spec.fields)
        used = [i for i in mapping.values() if i is not None]
        if missing or len(used) != len(set(used)):
            self.preview = None
            self._fill([])
            self.info.SetLabel((tr("Izaberite kolonu za: ") + ", ".join(missing)) if missing
                               else tr("Ista kolona fajla je izabrana za dva podatka."))
            self.import_button.Disable()
            self.Layout()
            return False
        with wx.BusyCursor(), self.db.session() as s:
            self.preview = self.spec.preview(s, self.table, mapping)
        self._fill(self.preview.items)
        counts = {}
        for item in self.preview.items:
            counts[item.action] = counts.get(item.action, 0) + 1
        self.info.SetLabel(tr("Redova: {0}   ·   ", len(self.preview.items))
                           + "   ·   ".join(f"{a.lower()}: {n}" for a, n in counts.items()))
        self.import_button.Enable(any(i.action in self.spec.write_actions for i in self.preview.items))
        self.Layout()
        return True

    def _fill(self, items) -> None:
        n = self.grid.GetNumberRows()
        if n:
            self.grid.DeleteRows(0, n)
        if items:
            self.grid.AppendRows(len(items))
        for r, item in enumerate(items):
            values = ([str(item.row_number), item.action] + [item.values.get(f.key, "") for f in self.spec.fields]
                      + ["; ".join(item.messages)])
            bg, fg = action_colours(self.spec.colours.get(item.action, ACTION_DUPLICATE))
            for c, value in enumerate(values):
                self.grid.SetCellValue(r, c, value)
                self.grid.SetCellBackgroundColour(r, c, bg)
                self.grid.SetCellTextColour(r, c, fg)
        self.grid.ForceRefresh()

    # --- upis i šablon -------------------------------------------------------------------
    def on_import(self) -> bool:
        p = self.preview
        if p is None:
            return False
        writes = [i for i in p.items if i.action in self.spec.write_actions]
        if not writes:
            return False
        skipped = len(p.items) - len(writes)
        text = (tr("Upisati {0} {1}?", len(writes), self.spec.what)
                + (tr("\n{0} redova (bez izmene i greške) se preskače.", skipped) if skipped else ""))
        if not dialogs.confirm(self, text, tr("Potvrda uvoza")):
            return False
        try:
            with self.db.session() as s:
                new, changed = self.spec.apply(s, p)
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return False
        self.imported += new + changed
        wx.MessageBox(self.spec.result(new, changed), self.spec.title, wx.OK | wx.ICON_INFORMATION, self)
        self.reload()  # posle upisa isti redovi su „bez izmene“
        return True

    def on_template(self) -> Path | None:
        with wx.FileDialog(self, tr("Sačuvaj šablon"), defaultFile=self.spec.template_name,
                           wildcard="Excel (*.xlsx)|*.xlsx", style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return None
            path = Path(dlg.GetPath())
        try:
            self.spec.template(path)
        except OSError as err:
            wx.MessageBox(tr("Šablon nije sačuvan:\n{0}", err), APP_NAME, wx.OK | wx.ICON_ERROR, self)
            return None
        dialogs.offer_open(self, path, tr("Šablon je sačuvan:"), APP_NAME)
        return path


def article_spec() -> ImportSpec:
    from dnevnik.services import articles as a

    return ImportSpec(
        tr("Uvoz artikala"), tr("artikala"), a.FIELDS, a.preview_articles, a.apply_articles, a.export_template,
        "sablon_uvoz_artikala.xlsx",
        {a.ACTION_NEW: ACTION_NEW, a.ACTION_UPDATE: ACTION_UPDATE, a.ACTION_SAME: ACTION_DUPLICATE,
         a.ACTION_ERROR: ACTION_ERROR},
        (a.ACTION_NEW, a.ACTION_UPDATE),
        lambda new, changed: tr("Uvezeno: {0} novih artikala, {1} izmenjenih.", new, changed),
    )


def recipient_spec() -> ImportSpec:
    from dnevnik.services import recipient_import as r

    return ImportSpec(
        tr("Uvoz primalaca (partnera)"), tr("primalaca"), r.FIELDS, r.preview_recipients, r.apply_recipients,
        r.export_template, "sablon_uvoz_primalaca.xlsx",
        {r.ACTION_NEW: ACTION_NEW, r.ACTION_FILL: ACTION_UPDATE, r.ACTION_SAME: ACTION_DUPLICATE,
         r.ACTION_ERROR: ACTION_ERROR},
        (r.ACTION_NEW, r.ACTION_FILL),
        lambda new, changed: tr("Uvezeno: {0} novih primalaca, {1} dopunjenih.", new, changed),
    )
