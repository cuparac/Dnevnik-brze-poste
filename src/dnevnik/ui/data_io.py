"""Prozori za izveštaje i uvoz: izbor kolona za PDF/Excel i uvoz iz Excel-a sa pregledom pre upisa."""

from __future__ import annotations

from pathlib import Path

import wx
import wx.grid as gridlib

from dnevnik.dates import format_date
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.services import ValidationError
from dnevnik.services.companies import list_companies
from dnevnik.services.exports import REPORT_COLUMNS
from dnevnik.services.importer import (
    ACTION_DUPLICATE,
    ACTION_ERROR,
    ACTION_NEW,
    ACTION_UPDATE,
    IMPORT_COLUMNS,
    ImportFileError,
    ImportPreview,
    amount_text,
    preview_import,
    run_import,
)
from dnevnik.ui import dialogs
from dnevnik.ui.appearance import is_dark
from dnevnik.ui.widgets import fit_to_screen

ACTION_COLOURS = {  # (svetli izgled, tamni izgled)
    ACTION_NEW: (wx.Colour(226, 243, 226), wx.Colour(34, 72, 42)),
    ACTION_UPDATE: (wx.Colour(226, 236, 250), wx.Colour(32, 54, 88)),
    ACTION_DUPLICATE: (wx.Colour(250, 243, 220), wx.Colour(84, 70, 28)),
    ACTION_ERROR: (wx.Colour(250, 226, 226), wx.Colour(92, 36, 36)),
}


def action_colours(action: str) -> tuple[wx.Colour, wx.Colour]:
    """(pozadina, tekst) reda u pregledu uvoza, čitljivo i u svetlom i u tamnom izgledu."""
    light, dark = ACTION_COLOURS[action]
    return (dark, wx.WHITE) if is_dark() else (light, wx.BLACK)


class ColumnsDialog(wx.Dialog):
    """Izbor kolona za PDF ili Excel; redni broj je uvek uključen."""

    def __init__(self, parent, title: str, selected: list[str], order: list[str] | None = None):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        columns = [c for c in REPORT_COLUMNS if c.key != "rb"]
        if order:  # redosled kao u tabeli (kolone mogu biti premeštene prevlačenjem zaglavlja)
            rank = {k: i for i, k in enumerate(order)}
            columns.sort(key=lambda c: rank.get(c.key, len(rank)))
        self.columns = columns
        self.list = wx.CheckListBox(self, choices=[c.label for c in self.columns])
        for i, c in enumerate(self.columns):
            self.list.Check(i, c.key in selected)
        all_btn = wx.Button(self, label=tr("Sve"))
        all_btn.Bind(wx.EVT_BUTTON, lambda e: self.set_all(True))
        none_btn = wx.Button(self, label=tr("Nijedna"))
        none_btn.Bind(wx.EVT_BUTTON, lambda e: self.set_all(False))
        ok = wx.Button(self, wx.ID_OK, tr("Napravi izveštaj"))
        ok.SetDefault()
        ok.Bind(wx.EVT_BUTTON, self._on_ok)
        cancel = wx.Button(self, wx.ID_CANCEL, tr("Otkaži"))
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(all_btn, 0, wx.RIGHT, 6)
        row.Add(none_btn, 0)
        row.AddStretchSpacer()
        row.Add(cancel, 0, wx.RIGHT, 6)
        row.Add(ok, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label=tr("Kolone u izveštaju (redosled kao u tabeli; redni broj je uvek prvi):")),
                  0, wx.ALL, 12)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(row, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        fit_to_screen(self, 420, 560)
        self.CentreOnParent()

    def set_all(self, value: bool) -> None:
        for i in range(self.list.GetCount()):
            self.list.Check(i, value)

    def chosen(self) -> list[str]:
        return ["rb"] + [c.key for i, c in enumerate(self.columns) if self.list.IsChecked(i)]

    def _on_ok(self, _event) -> None:
        if len(self.chosen()) < 2:
            dialogs.show_errors(self, [tr("Izaberite bar jednu kolonu.")])
            return
        self.EndModal(wx.ID_OK)


PREVIEW_COLUMNS = [(tr("Red"), 50), (tr("Akcija"), 80), (tr("Datum"), 90), (tr("Firma"), 130), (tr("Kurir"), 100), (tr("Primalac"), 160),
                   (tr("Broj pošiljke"), 130), (tr("Poštarina"), 85), (tr("Otkup"), 85), (tr("Poruka"), 360)]


class ImportDialog(wx.Dialog):
    """Izbor fajla → pregled svih redova (novo, izmena, duplikat, greška) → upis tek posle potvrde."""

    def __init__(self, parent, db: Database, company_id: int | None):
        super().__init__(parent, title=tr("Uvoz pošiljaka iz Excel-a"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 1180, 640)
        self.db = db
        self.preview: ImportPreview | None = None
        self.imported = False
        with db.session() as s:
            companies = list_companies(s)
        self.company_ids = [None] + [c.id for c in companies]
        self.company = wx.Choice(self, choices=[tr("(samo iz kolone „Firma“)")] + [c.name for c in companies])
        self.company.SetSelection(self.company_ids.index(company_id) if company_id in self.company_ids else 0)
        self.update_existing = wx.CheckBox(self, label=tr("Izmeni postojeće pošiljke (isti kurir i broj pošiljke)"))
        self.path_label = wx.StaticText(self, label=tr("Fajl nije izabran."))
        choose = wx.Button(self, label=tr("Izaberi fajl…"))
        choose.Bind(wx.EVT_BUTTON, lambda e: self.on_choose())
        self.info = wx.StaticText(self, label="")
        self.grid = gridlib.Grid(self)
        self.grid.CreateGrid(0, len(PREVIEW_COLUMNS))
        self.grid.EnableEditing(False)
        self.grid.SetRowLabelSize(0)
        for i, (label, width) in enumerate(PREVIEW_COLUMNS):
            self.grid.SetColLabelValue(i, label)
            self.grid.SetColSize(i, self.FromDIP(width))
        self.import_button = wx.Button(self, label=tr("Uvezi"))
        self.import_button.Bind(wx.EVT_BUTTON, lambda e: self.on_import())
        self.import_button.Disable()
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        for c in (self.company, self.update_existing):
            c.Bind(wx.EVT_CHOICE if isinstance(c, wx.Choice) else wx.EVT_CHECKBOX, lambda e: self.reload())

        required = ", ".join(c.label for c in IMPORT_COLUMNS if c.required)
        top = wx.FlexGridSizer(cols=2, vgap=8, hgap=12)
        top.AddGrowableCol(1, 1)
        top.Add(wx.StaticText(self, label=tr("Fajl:")), 0, wx.ALIGN_CENTER_VERTICAL)
        frow = wx.BoxSizer(wx.HORIZONTAL)
        frow.Add(choose, 0, wx.RIGHT, 8)
        frow.Add(self.path_label, 1, wx.ALIGN_CENTER_VERTICAL)
        top.Add(frow, 1, wx.EXPAND)
        top.Add(wx.StaticText(self, label=tr("Firma ako je nema u fajlu:")), 0, wx.ALIGN_CENTER_VERTICAL)
        top.Add(self.company, 0)
        top.Add((0, 0))
        top.Add(self.update_existing, 0)
        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.Add(self.info, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        bottom.Add(self.import_button, 0, wx.RIGHT, 6)
        bottom.Add(close, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(wx.StaticText(self, label=tr("Obavezne kolone: {0}. Šablon: Izveštaji → „Šablon za uvoz…“. Ništa se ne "
                                               "upisuje dok ne potvrdite uvoz.", required)), 0, wx.ALL, 12)
        sizer.Add(top, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(self.grid, 1, wx.EXPAND | wx.ALL, 12)
        sizer.Add(bottom, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizer(sizer)
        self.path: Path | None = None
        self.CentreOnParent()

    def on_choose(self) -> None:
        with wx.FileDialog(self, tr("Izaberite Excel fajl"), wildcard="Excel (*.xlsx)|*.xlsx",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = Path(dlg.GetPath())
        self.load(path)

    def load(self, path: Path) -> bool:
        self.path = path
        self.path_label.SetLabel(str(path))
        return self.reload()

    def reload(self) -> bool:
        if self.path is None:
            return False
        try:
            with wx.BusyCursor(), self.db.session() as s:
                self.preview = preview_import(s, self.path, self.company_ids[self.company.GetSelection()],
                                              self.update_existing.GetValue())
        except ImportFileError as err:
            self.preview = None
            self._fill([])
            self.info.SetLabel("")
            dialogs.show_errors(self, [str(err)])
            return False
        self._fill(self.preview.rows)
        p = self.preview
        text = (tr("Redova: {0}   ·   novo: {1}   ·   izmena: {2}   ·   duplikati: {3}   ·   "
                   "greške: {4}", len(p.rows), p.count(ACTION_NEW), p.count(ACTION_UPDATE), p.count(ACTION_DUPLICATE), p.count(ACTION_ERROR)))
        if p.unknown_headers:
            text += tr("\nKolone koje se ne uvoze: {0}", ', '.join(p.unknown_headers))
        self.info.SetLabel(text)
        self.import_button.Enable(bool(p.to_write))
        self.Layout()
        return True

    def _fill(self, rows) -> None:
        n = self.grid.GetNumberRows()
        if n:
            self.grid.DeleteRows(0, n)
        if rows:
            self.grid.AppendRows(len(rows))
        for r, row in enumerate(rows):
            values = [str(row.row_number), row.action, format_date(row.sent_date) if row.sent_date else "",
                      row.company, row.courier, row.recipient, row.tracking, amount_text(row.postage),
                      amount_text(row.cod), " ".join(row.messages)]
            bg, fg = action_colours(row.action)
            for c, v in enumerate(values):
                self.grid.SetCellValue(r, c, v)
                self.grid.SetCellBackgroundColour(r, c, bg)
                self.grid.SetCellTextColour(r, c, fg)
        self.grid.ForceRefresh()

    def on_import(self) -> bool:
        p = self.preview
        if p is None or not p.to_write:
            return False
        skipped = len(p.rows) - len(p.to_write)
        text = (tr("Upisati {0} novih pošiljaka i {1} izmena?", p.count(ACTION_NEW), p.count(ACTION_UPDATE))
                + (tr("\n{0} redova (duplikati i greške) se preskače.", skipped) if skipped else ""))
        if not dialogs.confirm(self, text, tr("Potvrda uvoza")):
            return False
        try:
            with self.db.session() as s:
                result = run_import(s, p)
        except ValidationError as err:
            dialogs.show_errors(self, err.errors)
            return False
        self.imported = True
        self.result = result
        wx.MessageBox(tr("Uvezeno: {0} novih, {1} izmena. Preskočeno: {2}.", result.created, result.updated, result.skipped),
                      tr("Uvoz"), wx.OK | wx.ICON_INFORMATION, self)
        self.reload()  # posle upisa isti redovi su sada duplikati
        return True
