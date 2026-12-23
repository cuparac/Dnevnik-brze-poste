"""Prozor statistike: zbirne vrednosti i raspodele; klik otvara filtriranu listu u glavnom prozoru."""

from __future__ import annotations

import wx

from dnevnik.ui.appearance import tile_colours
from dnevnik.db.session import Database
from dnevnik.i18n import tr
from dnevnik.money import format_amount
from dnevnik.services.companies import list_companies
from dnevnik.services.shipments import ShipmentFilter, years_with_data
from dnevnik.services.stats import GROUPINGS, Figures, apply, breakdown, summary, tiles
from dnevnik.ui.widgets import fit_to_screen, small_screen

COLUMNS = [("", 190), (tr("Pošiljaka"), 75), (tr("Isporučeno"), 80), (tr("Neisporučeno"), 90), (tr("Vraćeno"), 70), (tr("Čeka preuzimanje"), 110),
           (tr("Poštarina"), 105), (tr("Nefakturisano"), 105), (tr("Otkup"), 110), (tr("Neisplaćeno"), 110),
           (tr("Trošak povrata"), 105)]


def _values(fig: Figures) -> list[str]:
    return [str(fig.count), str(fig.delivered), str(fig.not_delivered), str(fig.returned), str(fig.waiting_pickup),
            format_amount(fig.postage_sender), format_amount(fig.postage_not_invoiced),
            format_amount(fig.cod_total), format_amount(fig.cod_unpaid),
            format_amount(fig.return_cost)]


class StatisticsDialog(wx.Dialog):
    """Posle zatvaranja sa „Prikaži pošiljke“ u `chosen_filter` je filter za glavni prozor."""

    def __init__(self, parent, db: Database, company_id: int | None, year: int | None):
        super().__init__(parent, title=tr("Statistika"), style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        fit_to_screen(self, 1200, 640)
        self.db = db
        self.chosen_filter: ShipmentFilter | None = None
        with db.session() as s:
            companies = list_companies(s, include_archived=True)
            years = sorted(set(years_with_data(s)), reverse=True)
        self.company_ids = [None] + [c.id for c in companies]
        self.years = [None] + years
        self.company = wx.Choice(self, choices=[tr("Sve firme")] + [c.name for c in companies])
        self.company.SetSelection(self.company_ids.index(company_id) if company_id in self.company_ids else 0)
        self.year = wx.Choice(self, choices=[tr("Sve godine")] + [str(y) for y in years])
        self.year.SetMinSize(self.FromDIP(wx.Size(135, -1)))
        self.year.SetSelection(self.years.index(year) if year in self.years else 0)
        self.grouping = wx.Choice(self, choices=[label for _k, label in GROUPINGS])
        self.grouping.SetSelection(0)

        top = wx.BoxSizer(wx.HORIZONTAL)
        for label, ctrl in ((tr("Firma:"), self.company), (tr("Godina:"), self.year)):
            top.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
            top.Add(ctrl, 0, wx.RIGHT, 16)

        # Zbirne vrednosti (klik otvara listu pošiljaka).
        compact = small_screen(self)  # niže kućice, da i za tabelu ostane mesta
        gap, pad = (4, 3) if compact else (8, 8)
        self.tile_grid = wx.GridSizer(cols=4, vgap=gap, hgap=8)
        self.tile_values: dict[str, wx.StaticText] = {}
        self.tile_filters: dict[str, dict] = {}
        for t in tiles(Figures()):
            panel = wx.Panel(self, style=wx.BORDER_SIMPLE)
            tile_bg, tile_fg = tile_colours()
            panel.SetBackgroundColour(tile_bg)
            name = wx.StaticText(panel, label=t.label)
            name.SetForegroundColour(tile_fg)
            value = wx.StaticText(panel, label="")
            value.SetForegroundColour(tile_fg)
            value.SetFont(value.GetFont().Scaled(1.0 if compact else 1.35).Bold())
            ps = wx.BoxSizer(wx.VERTICAL)
            ps.Add(name, 0, wx.LEFT | wx.TOP | wx.RIGHT, pad)
            ps.Add(value, 0, wx.ALL, pad)
            panel.SetSizer(ps)
            panel.SetToolTip(tr("Klik: prikaži ove pošiljke"))
            for w in (panel, name, value):
                w.Bind(wx.EVT_LEFT_UP, lambda e, k=t.key: self.open_tile(k))
                w.SetCursor(wx.Cursor(wx.CURSOR_HAND))
            self.tile_values[t.key] = value
            self.tile_grid.Add(panel, 1, wx.EXPAND)

        by = wx.BoxSizer(wx.HORIZONTAL)
        by.Add(wx.StaticText(self, label=tr("Prikaz po:")), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        by.Add(self.grouping, 0)
        self.list = wx.ListCtrl(self, style=wx.LC_REPORT | wx.LC_SINGLE_SEL)
        for i, (label, width) in enumerate(COLUMNS):
            self.list.InsertColumn(i, label, width=self.FromDIP(width),
                                   format=wx.LIST_FORMAT_RIGHT if i else wx.LIST_FORMAT_LEFT)
        self.row_filters: list[dict | None] = []
        charts = wx.Button(self, label=tr("Grafikoni…"))
        charts.Bind(wx.EVT_BUTTON, lambda e: self.on_charts())
        by.AddStretchSpacer()
        by.Add(charts, 0, wx.ALIGN_CENTER_VERTICAL)

        hint = wx.StaticText(self, label=tr("Dvoklik na red ili klik na zbirnu vrednost prikazuje te pošiljke u glavnoj "
                                         "tabeli. Poštarina i otkup se vode odvojeno."))
        self.show_button = wx.Button(self, label=tr("Prikaži pošiljke"))
        self.show_button.Bind(wx.EVT_BUTTON, lambda e: self.open_row(self.list.GetFirstSelected()))
        close = wx.Button(self, wx.ID_CLOSE, tr("Zatvori"))
        close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        self.SetEscapeId(wx.ID_CLOSE)
        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.Add(hint, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 12)
        bottom.Add(self.show_button, 0, wx.RIGHT, 6)
        bottom.Add(close, 0)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 0, wx.ALL, 12)
        sizer.Add(self.tile_grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(by, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP | wx.BOTTOM, pad + 4)
        sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)
        sizer.Add(bottom, 0, wx.EXPAND | wx.ALL, 12)
        self.SetSizer(sizer)

        for c in (self.company, self.year, self.grouping):
            c.Bind(wx.EVT_CHOICE, lambda e: self.reload())
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, lambda e: self.open_row(e.GetIndex()))
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self._update_button())
        self.list.Bind(wx.EVT_LIST_ITEM_DESELECTED, lambda e: self._update_button())
        self.reload()
        self.CentreOnParent()

    def scope(self) -> ShipmentFilter:
        return ShipmentFilter(company_id=self.company_ids[self.company.GetSelection()],
                              year=self.years[self.year.GetSelection()])

    def on_charts(self) -> None:
        from dnevnik.ui.charts import ChartsDialog

        scope = f"{self.company.GetStringSelection()}, {self.year.GetStringSelection()}"
        with ChartsDialog(self, self.db, self.scope(), scope) as dlg:
            dlg.ShowModal()

    def reload(self) -> None:
        flt = self.scope()
        key = GROUPINGS[self.grouping.GetSelection()][0]
        with self.db.session() as s:
            fig = summary(s, flt)
            rows = breakdown(s, flt, key)
        for t in tiles(fig):
            self.tile_values[t.key].SetLabel(t.value)
            self.tile_filters[t.key] = t.filter
        col = self.list.GetColumn(0)
        col.SetText(GROUPINGS[self.grouping.GetSelection()][1])
        self.list.SetColumn(0, col)
        self.list.DeleteAllItems()
        self.row_filters = []
        for r in rows:
            idx = self.list.InsertItem(self.list.GetItemCount(), r.label)
            for c, v in enumerate(_values(r.figures), start=1):
                self.list.SetItem(idx, c, v)
            self.row_filters.append(r.filter)
        if rows:
            idx = self.list.InsertItem(self.list.GetItemCount(), tr("Ukupno"))
            for c, v in enumerate(_values(fig), start=1):
                self.list.SetItem(idx, c, v)
            self.list.SetItemFont(idx, self.list.GetFont().Bold())
            self.row_filters.append({})
        self._update_button()
        self.Layout()

    def _update_button(self) -> None:
        idx = self.list.GetFirstSelected()
        self.show_button.Enable(0 <= idx < len(self.row_filters) and self.row_filters[idx] is not None)

    def tile_text(self, key: str) -> str:
        return self.tile_values[key].GetLabel()

    def open_tile(self, key: str) -> None:
        self._choose(self.tile_filters[key])

    def open_row(self, index: int) -> None:
        if not 0 <= index < len(self.row_filters):
            return
        changes = self.row_filters[index]
        if changes is None:
            wx.MessageBox(tr("Za ovaj red ne postoji filter u glavnoj tabeli."), tr("Statistika"),
                          wx.OK | wx.ICON_INFORMATION, self)
            return
        self._choose(changes)

    def _choose(self, changes: dict) -> None:
        self.chosen_filter = apply(self.scope(), changes)
        if self.IsModal():
            self.EndModal(wx.ID_OK)
