"""Prozor „Mesečni izveštaj“ (1.2.3, zahtev vlasnika): firma i mesec, pa PDF."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import wx

from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.services.companies import list_companies
from dnevnik.services.exports import FontNotFoundError, export_monthly_pdf
from dnevnik.services.monthly import MonthlyReport, month_filter, monthly_report
from dnevnik.services.shipments import years_with_data
from dnevnik.services.stats import MONTHS, summary
from dnevnik.ui import dialogs
from dnevnik.ui.preview import preview_and_save


class MonthlyReportDialog(wx.Dialog):
    """Ponuđen je prethodni (završeni) mesec."""

    def __init__(self, parent, db: Database, company_id: int | None = None, today: date | None = None):
        super().__init__(parent, title=tr("Mesečni izveštaj"))
        self.db = db
        today = today or date.today()
        year, month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        with db.session() as s:
            companies = [(c.id, c.name) for c in list_companies(s, include_archived=True)]
            self.years = sorted({*years_with_data(s), today.year, year}, reverse=True)
        self.company_ids = [None] + [i for i, _n in companies]
        self.company = wx.Choice(self, choices=[tr("Sve firme")] + [n for _i, n in companies])
        self.company.SetSelection(self.company_ids.index(company_id) if company_id in self.company_ids else 0)
        self.company.SetMinSize(self.FromDIP(wx.Size(280, -1)))
        self.month = wx.Choice(self, choices=list(MONTHS))
        self.month.SetSelection(month - 1)
        self.year = wx.Choice(self, choices=[str(y) for y in self.years])
        self.year.SetSelection(self.years.index(year))
        self.year.SetMinSize(self.FromDIP(wx.Size(90, -1)))  # cela godina (kao u Statistici)
        self.info = wx.StaticText(self)
        self.pdf_btn = wx.Button(self, label=tr("Pregled i PDF…"))
        self.pdf_btn.SetDefault()
        close = wx.Button(self, wx.ID_CANCEL, tr("Zatvori"))
        self.SetEscapeId(wx.ID_CANCEL)

        grid = wx.FlexGridSizer(cols=2, vgap=8, hgap=12)
        period = wx.BoxSizer(wx.HORIZONTAL)
        period.Add(self.month, 0, wx.RIGHT, 8)
        period.Add(self.year, 0)
        for label, item in ((tr("Firma:"), self.company), (tr("Mesec:"), period)):
            grid.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            grid.Add(item, 0)
        buttons = wx.BoxSizer(wx.HORIZONTAL)
        buttons.AddStretchSpacer()
        buttons.Add(self.pdf_btn, 0, wx.RIGHT, 6)
        buttons.Add(close, 0)
        hint = wx.StaticText(self, label=tr("Pošiljke, poštarina, otkup i povrati po kuriru. Pošiljka pripada mesecu "
                                            "po datumu slanja, a dok ga nema — po datumu unosa."))
        hint.Wrap(self.FromDIP(400))
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(grid, 0, wx.ALL, 16)
        sizer.Add(hint, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 16)
        sizer.Add(self.info, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 16)
        sizer.Add(buttons, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 16)
        self.SetSizer(sizer)
        for choice in (self.company, self.month, self.year):
            choice.Bind(wx.EVT_CHOICE, lambda e: self._update())
        self.pdf_btn.Bind(wx.EVT_BUTTON, lambda e: self.on_pdf())
        self._update()
        self.Fit()
        self.CentreOnParent()

    def chosen(self) -> tuple[int | None, int, int]:
        """(firma, godina, mesec)"""
        return (self.company_ids[self.company.GetSelection()], self.years[self.year.GetSelection()],
                self.month.GetSelection() + 1)

    def _update(self) -> None:
        with self.db.session() as s:
            figures = summary(s, month_filter(*self.chosen()))
        count = figures.count
        self.info.SetLabel(tr("Pošiljaka u tom mesecu: {0}, paketa: {1}", count, figures.packages))
        self.pdf_btn.Enable(count > 0)

    def default_pdf_name(self) -> str:
        company, year, month = self.chosen()
        name = self.company.GetStringSelection() if company is not None else ""
        return re.sub(r"[^\w\-]+", "_", f"mesecni_izvestaj_{year}_{month:02d}_{name}").strip("_") + ".pdf"

    def report(self) -> MonthlyReport:
        with self.db.session() as s:
            return monthly_report(s, *self.chosen())

    def write_pdf(self, path: Path, pages: list | None = None) -> bool:
        try:
            with wx.BusyCursor():
                export_monthly_pdf(self.report(), path, pages)
        except (OSError, FontNotFoundError) as err:
            wx.MessageBox(tr("PDF nije napravljen:\n{0}", err), self.GetTitle(), wx.OK | wx.ICON_ERROR, self)
            return False
        return True

    def ask_path(self, name: str) -> Path | None:
        with wx.FileDialog(self, tr("Sačuvaj PDF"), defaultFile=name, wildcard="PDF (*.pdf)|*.pdf",
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            return Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None

    def on_pdf(self) -> bool:
        path = preview_and_save(self, self.GetTitle(), self.write_pdf, self.default_pdf_name(), self.ask_path)
        if path is None:
            return False
        dialogs.offer_open(self, path, tr("PDF je sačuvan:"), self.GetTitle())
        return True
