"""Prozor „Najčešće slani artikli“ (1.2.13, zahtev vlasnika): firma i period, pa lista od najviše poslatog."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import wx

from dnevnik.db.session import Database, fold_text
from dnevnik.i18n import tr
from dnevnik.services import article_stats
from dnevnik.services.companies import list_companies
from dnevnik.services.exports import FontNotFoundError, export_articles_pdf
from dnevnik.services.shipments import years_with_data
from dnevnik.services.stats import MONTHS
from dnevnik.ui import dialogs
from dnevnik.ui.import_preview import create_preview_grid
from dnevnik.ui.preview import preview_and_save
from dnevnik.ui.widgets import fit_to_screen, window_timer


class ArticleStatsDialog(wx.Dialog):
    """Ponuđena je cela tekuća godina."""

    COLUMNS = list(zip([label for label, _w in article_stats.COLUMNS], (45, 110, 300, 105, 85, 105)))

    def __init__(self, parent, db: Database, company_id: int | None = None, today: date | None = None):
        super().__init__(parent, title=tr("Najčešće slani artikli"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 840, 560)
        self.db = db
        today = today or date.today()
        with db.session() as s:
            companies = [(c.id, c.name) for c in list_companies(s, include_archived=True)]
            self.years = [None] + sorted({*years_with_data(s), today.year}, reverse=True)
        self.company_ids = [None] + [i for i, _n in companies]
        self.company = wx.Choice(self, choices=[tr("Sve firme")] + [n for _i, n in companies])
        self.company.SetSelection(self.company_ids.index(company_id) if company_id in self.company_ids else 0)
        self.company.SetMinSize(self.FromDIP(wx.Size(200, -1)))
        self.month = wx.Choice(self, choices=[tr("Cela godina"), *MONTHS])
        self.month.SetSelection(0)
        self.month.SetMinSize(self.FromDIP(wx.Size(130, -1)))  # na Mac-u je „Cela godina“ bila odsečena
        self.year = wx.Choice(self, choices=[tr("Sve godine")] + [str(y) for y in self.years[1:]])
        self.year.SetSelection(self.years.index(today.year))
        self.year.SetMinSize(self.FromDIP(wx.Size(110, -1)))
        self.search = wx.SearchCtrl(self, size=self.FromDIP(wx.Size(220, -1)))
        self.search.SetDescriptiveText(tr("Pretraga: šifra ili naziv"))
        self.search.ShowCancelButton(True)
        self.info = wx.StaticText(self)
        self.grid, self.table = create_preview_grid(
            self, self.COLUMNS, lambda item: [str(v) for v in article_stats.row_values(*item)],
            lambda _item: (self.grid.GetDefaultCellBackgroundColour(), self.grid.GetDefaultCellTextColour()))
        self.pdf_btn = wx.Button(self, label=tr("Pregled i PDF…"))
        self.pdf_btn.Bind(wx.EVT_BUTTON, lambda e: self.on_pdf())
        self.xlsx_btn = wx.Button(self, label=tr("Excel…"))
        self.xlsx_btn.Bind(wx.EVT_BUTTON, lambda e: self.on_excel())
        close = wx.Button(self, wx.ID_CANCEL, tr("Zatvori"))
        self.SetEscapeId(wx.ID_CANCEL)

        top = wx.WrapSizer(wx.HORIZONTAL)
        for label, ctrl in ((tr("Firma:"), self.company), (tr("Period:"), self.month), ("", self.year), ("", self.search)):
            cell = wx.BoxSizer(wx.HORIZONTAL)
            if label:
                cell.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
            cell.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL)
            top.Add(cell, 0, wx.RIGHT | wx.BOTTOM, 10)
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.Add(self.pdf_btn, 0, wx.RIGHT, 6)
        buttons.Add(self.xlsx_btn, 0)
        buttons.AddStretchSpacer()
        buttons.Add(close, 0)
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 12)
        sizer.Add(self.info, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        sizer.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(buttons, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)
        for choice in (self.company, self.month, self.year):
            choice.Bind(wx.EVT_CHOICE, lambda e: self.reload())
        self._timer = window_timer(self, self.show_rows)
        self.search.Bind(wx.EVT_TEXT, lambda e: self._timer.StartOnce(250))
        self.search.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, lambda e: self.search.SetValue(""))
        self.reload()
        self.CentreOnParent()

    def chosen(self) -> tuple[int | None, int | None, int | None]:
        """(firma, godina, mesec); None = sve"""
        year = self.years[self.year.GetSelection()]
        return (self.company_ids[self.company.GetSelection()], year,
                self.month.GetSelection() or None if year is not None else None)

    def reload(self) -> None:
        self.month.Enable(self.years[self.year.GetSelection()] is not None)  # mesec važi samo uz godinu
        with wx.BusyCursor(), self.db.session() as s:
            self.report = article_stats.article_report(s, *self.chosen())
        self.show_rows()

    def show_rows(self) -> None:
        """Pretraga sužava listu; redni broj ostaje mesto na celoj listi."""
        text = fold_text(self.search.GetValue().strip())
        rows = [(i, r) for i, r in enumerate(self.report.rows, start=1)
                if not text or text in fold_text(r.code) or text in fold_text(r.name)]
        self.table.show(rows)
        info = tr("Artikala: {0}, poslato komada: {1}, pošiljaka: {2}", len(self.report.rows), self.report.quantity,
                  self.report.shipments)
        if self.report.without_article:
            info += tr("  ·  bez upisanog artikla: {0}", self.report.without_article)
        self.info.SetLabel(info)
        for button in (self.pdf_btn, self.xlsx_btn):
            button.Enable(bool(self.report.rows))
        self.Layout()

    def default_name(self, extension: str) -> str:
        company, year, month = self.chosen()
        period = "" if year is None else f"{year}_{month:02d}" if month else str(year)
        name = self.company.GetStringSelection() if company is not None else ""
        return re.sub(r"[^\w\-]+", "_", f"artikli_{period}_{name}").strip("_") + extension

    def write_pdf(self, path: Path, pages: list | None = None) -> bool:
        try:
            with wx.BusyCursor():
                export_articles_pdf(self.report, path, pages)
        except (OSError, FontNotFoundError) as err:
            wx.MessageBox(tr("PDF nije napravljen:\n{0}", err), self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
            return False
        return True

    def ask_path(self, name: str) -> Path | None:
        excel = name.endswith(".xlsx")
        with wx.FileDialog(self, tr("Sačuvaj Excel") if excel else tr("Sačuvaj PDF"), defaultFile=name,
                           wildcard="Excel (*.xlsx)|*.xlsx" if excel else "PDF (*.pdf)|*.pdf",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            return Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None

    def on_pdf(self) -> bool:
        path = preview_and_save(self, self.GetTitle(), self.write_pdf, self.default_name(".pdf"), self.ask_path)
        if path is None:
            return False
        dialogs.offer_open(self, path, tr("PDF je sačuvan:"), self.GetTitle())
        return True

    def on_excel(self) -> bool:
        path = self.ask_path(self.default_name(".xlsx"))
        if path is None:
            return False
        try:
            with wx.BusyCursor():
                article_stats.export_xlsx(self.report, path)
        except OSError as err:
            wx.MessageBox(tr("Excel fajl nije napravljen:\n{0}", err), self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
            return False
        dialogs.offer_open(self, path, tr("Excel fajl je sačuvan:"), self.GetTitle())
        return True
