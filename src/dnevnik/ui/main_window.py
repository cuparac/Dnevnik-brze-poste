"""Glavni prozor (FAZA 0 prototip): izbor firme i godine, pretraga, tabela, izvoz, backup."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import wx
import wx.grid as gridlib

from dnevnik import APP_NAME
from dnevnik.db.session import Database
from dnevnik.money import format_amount
from dnevnik.services.backup import BackupError, create_backup
from dnevnik.services.companies import list_companies
from dnevnik.services.exports import FontNotFoundError, ReportInfo, export_pdf, export_xlsx
from dnevnik.services.shipments import ShipmentFilter, list_rows, totals, years_with_data
from dnevnik.ui.dialogs import CompanyDialog, ShipmentDialog
from dnevnik.ui.shipment_table import COLUMNS, create_shipment_grid

HEADER_BG = wx.Colour(31, 58, 95)  # tamnoplava poslovna boja
ALL_COMPANIES = "Sve firme"
ALL_YEARS = "Sve godine"


class MainFrame(wx.Frame):
    def __init__(self, db: Database):
        super().__init__(None, title=APP_NAME, size=(1280, 760))
        self.db = db
        self.company_ids: list[int | None] = [None]
        self.years: list[int | None] = [None]
        self.sort_key, self.sort_desc, self.sort_col = "id", True, -1
        self._search_timer = wx.Timer(self)

        root = wx.Panel(self)
        root.SetBackgroundColour(wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW))

        header = wx.Panel(root)
        header.SetBackgroundColour(HEADER_BG)
        title = wx.StaticText(header, label=APP_NAME)
        title.SetForegroundColour(wx.WHITE)
        title.SetFont(title.GetFont().Scaled(1.4).Bold())
        hs = wx.BoxSizer(wx.HORIZONTAL)
        hs.Add(title, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 12)
        header.SetSizer(hs)

        bar = wx.Panel(root)
        self.company_choice = wx.Choice(bar)
        self.year_choice = wx.Choice(bar)
        self.search = wx.SearchCtrl(bar, size=(240, -1))
        self.search.SetDescriptiveText("Pretraga: primalac, telefon, artikal, broj")
        self.search.ShowCancelButton(True)
        btn_new = wx.Button(bar, label="Nova pošiljka")
        btn_company = wx.Button(bar, label="Nova firma")
        btn_pdf = wx.Button(bar, label="PDF izveštaj")
        btn_xlsx = wx.Button(bar, label="Excel izvoz")
        btn_backup = wx.Button(bar, label="Rezervna kopija")
        bs = wx.BoxSizer(wx.HORIZONTAL)
        for label, ctrl in (("Firma:", self.company_choice), ("Godina:", self.year_choice)):
            bs.Add(wx.StaticText(bar, label=label), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
            bs.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 14)
        bs.Add(self.search, 0, wx.ALIGN_CENTER_VERTICAL)
        bs.AddStretchSpacer()
        for b in (btn_new, btn_company, btn_pdf, btn_xlsx, btn_backup):
            bs.Add(b, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 6)
        bar.SetSizer(bs)

        self.grid, self.table = create_shipment_grid(root)

        main = wx.BoxSizer(wx.VERTICAL)
        main.Add(header, 0, wx.EXPAND)
        main.Add(bar, 0, wx.EXPAND | wx.ALL, 10)
        main.Add(self.grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        root.SetSizer(main)

        self.status = self.CreateStatusBar(3)
        self.status.SetStatusWidths([-1, -2, -3])

        self.company_choice.Bind(wx.EVT_CHOICE, lambda e: self.refresh())
        self.year_choice.Bind(wx.EVT_CHOICE, lambda e: self.refresh())
        self.search.Bind(wx.EVT_TEXT, lambda e: self._search_timer.StartOnce(300))
        self.search.Bind(wx.EVT_SEARCHCTRL_CANCEL_BTN, self._on_search_cancel)
        self.Bind(wx.EVT_TIMER, lambda e: self.refresh(), self._search_timer)
        self.grid.Bind(gridlib.EVT_GRID_LABEL_LEFT_CLICK, self._on_label_click)
        btn_new.Bind(wx.EVT_BUTTON, self._on_new_shipment)
        btn_company.Bind(wx.EVT_BUTTON, self._on_new_company)
        btn_pdf.Bind(wx.EVT_BUTTON, self._on_pdf)
        btn_xlsx.Bind(wx.EVT_BUTTON, self._on_xlsx)
        btn_backup.Bind(wx.EVT_BUTTON, self._on_backup)

        self.reload_choices()
        self.refresh()
        self.SetMinSize((960, 560))
        self.Centre()

    # --- podaci ---------------------------------------------------------------
    def current_filter(self) -> ShipmentFilter:
        ci, yi = self.company_choice.GetSelection(), self.year_choice.GetSelection()
        return ShipmentFilter(
            company_id=self.company_ids[ci] if ci >= 0 else None,
            year=self.years[yi] if yi >= 0 else None,
            search=self.search.GetValue(),
        )

    def reload_choices(self, select_company_id: int | None = None) -> None:
        keep_company = select_company_id if select_company_id is not None else self.current_company_id()
        keep_year = self.current_year()
        with self.db.session() as s:
            companies = list_companies(s)
            years = set(years_with_data(s)) | {date.today().year}
        self.company_ids = [None] + [c.id for c in companies]
        self.company_choice.SetItems([ALL_COMPANIES] + [c.name for c in companies])
        self.company_choice.SetSelection(self.company_ids.index(keep_company) if keep_company in self.company_ids else 0)
        self.years = [None] + sorted(years, reverse=True)
        self.year_choice.SetItems([ALL_YEARS] + [str(y) for y in self.years[1:]])
        self.year_choice.SetSelection(self.years.index(keep_year) if keep_year in self.years else 0)
        self.Layout()

    def current_company_id(self) -> int | None:
        i = self.company_choice.GetSelection()
        return self.company_ids[i] if 0 <= i < len(self.company_ids) else None

    def current_year(self) -> int | None:
        i = self.year_choice.GetSelection()
        return self.years[i] if 0 <= i < len(self.years) else None

    def refresh(self) -> None:
        flt = self.current_filter()
        with self.db.session() as s:
            rows = list_rows(s, flt, self.sort_key, self.sort_desc)
            t = totals(s, flt)
        self.table.replace_rows(self.grid, rows)
        self.status.SetStatusText(f"Pošiljaka: {t.count}", 0)
        self.status.SetStatusText(
            f"Poštarina (plaća pošiljalac): {format_amount(t.postage_sender)} RSD   ·   "
            f"Otkup: {format_amount(t.cod_total)} RSD",
            1,
        )
        self.status.SetStatusText(f"Baza: {self.db.path}", 2)

    # --- događaji -------------------------------------------------------------
    def _on_search_cancel(self, _event) -> None:
        self.search.SetValue("")
        self.refresh()

    def _on_label_click(self, event: gridlib.GridEvent) -> None:
        col = event.GetCol()
        if col < 0 or not COLUMNS[col].key:
            return
        if col == self.sort_col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col, self.sort_desc = col, False
        self.sort_key = COLUMNS[col].key
        self.grid.SetSortingColumn(col, ascending=not self.sort_desc)
        self.refresh()

    def _on_new_company(self, _event) -> None:
        with CompanyDialog(self, self.db) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.reload_choices(select_company_id=dlg.created_id)
                self.refresh()

    def _on_new_shipment(self, _event) -> None:
        if len(self.company_ids) <= 1:
            wx.MessageBox("Prvo dodajte firmu (dugme „Nova firma“).", APP_NAME, wx.OK | wx.ICON_INFORMATION, self)
            return
        with ShipmentDialog(self, self.db, self.current_company_id()) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                self.reload_choices()
                self.refresh()

    def _report_info(self) -> ReportInfo:
        year = self.current_year()
        return ReportInfo(
            title="Pregled pošiljaka",
            company_label=self.company_choice.GetStringSelection() or ALL_COMPANIES,
            period_label=str(year) if year else ALL_YEARS,
        )

    def _ask_save_path(self, wildcard: str, default_name: str) -> Path | None:
        with wx.FileDialog(self, "Sačuvaj kao", defaultFile=default_name, wildcard=wildcard,
                           style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as dlg:
            return Path(dlg.GetPath()) if dlg.ShowModal() == wx.ID_OK else None

    def _export(self, kind: str) -> None:
        if not self.table.rows:
            wx.MessageBox("Nema pošiljaka za izvoz u trenutnom prikazu.", APP_NAME, wx.OK | wx.ICON_INFORMATION, self)
            return
        stamp = date.today().strftime("%Y%m%d")
        if kind == "pdf":
            path = self._ask_save_path("PDF (*.pdf)|*.pdf", f"posiljke_{stamp}.pdf")
        else:
            path = self._ask_save_path("Excel (*.xlsx)|*.xlsx", f"posiljke_{stamp}.xlsx")
        if path is None:
            return
        flt = self.current_filter()
        try:
            with wx.BusyInfo("Pravim izveštaj..."):
                with self.db.session() as s:
                    t = totals(s, flt)
                if kind == "pdf":
                    export_pdf(self.table.rows, t, self._report_info(), path)
                else:
                    export_xlsx(self.table.rows, t, self._report_info(), path)
        except (OSError, FontNotFoundError) as err:
            wx.MessageBox(f"Izvoz nije uspeo:\n{err}", APP_NAME, wx.OK | wx.ICON_ERROR, self)
            return
        wx.MessageBox(f"Sačuvano:\n{path}", APP_NAME, wx.OK | wx.ICON_INFORMATION, self)

    def _on_pdf(self, _event) -> None:
        self._export("pdf")

    def _on_xlsx(self, _event) -> None:
        self._export("xlsx")

    def _on_backup(self, _event) -> None:
        with wx.DirDialog(self, "Izaberite folder za rezervnu kopiju", style=wx.DD_DEFAULT_STYLE) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            target = Path(dlg.GetPath())
        try:
            path = create_backup(self.db.path, target)
        except (BackupError, OSError) as err:
            wx.MessageBox(f"Rezervna kopija nije napravljena:\n{err}", APP_NAME, wx.OK | wx.ICON_ERROR, self)
            return
        wx.MessageBox(f"Rezervna kopija je napravljena i proverena:\n{path}", APP_NAME,
                      wx.OK | wx.ICON_INFORMATION, self)

