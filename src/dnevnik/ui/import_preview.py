"""Pregled uvoza (1.2.12): tabela koja redove čita iz memorije i traka „koliko od koliko“ dok uvoz traje.

Ranije se svaka ćelija posebno upisivala i bojila u tabelu, pa je za 12.000 redova na sporijem računaru trajalo dugo.
"""

from __future__ import annotations

import time
from typing import Callable

import wx
import wx.grid as gridlib

from dnevnik.i18n import tr


class PreviewTable(gridlib.GridTableBase):
    """`values(red)` vraća tekst ćelija, `colours(red)` (pozadina, tekst); računa se samo za redove koji se vide."""

    def __init__(self, labels: list[str], values: Callable, colours: Callable):
        super().__init__()
        self.labels, self.values, self.colours = labels, values, colours
        self.rows: list = []

    def GetNumberRows(self):
        return len(self.rows)

    def GetNumberCols(self):
        return len(self.labels)

    def GetColLabelValue(self, col):
        return self.labels[col]

    def IsEmptyCell(self, row, col):
        return False

    def GetValue(self, row, col):
        return self.values(self.rows[row])[col] if 0 <= row < len(self.rows) else ""

    def SetValue(self, row, col, value):
        pass  # samo pregled

    def GetAttr(self, row, col, kind):
        attr = gridlib.GridCellAttr()
        if 0 <= row < len(self.rows):
            background, text = self.colours(self.rows[row])
            attr.SetBackgroundColour(background)
            attr.SetTextColour(text)
        return attr

    def show(self, rows: list) -> None:
        grid, old, new = self.GetView(), len(self.rows), len(rows)
        self.rows = rows
        if new < old:
            grid.ProcessTableMessage(
                gridlib.GridTableMessage(self, gridlib.GRIDTABLE_NOTIFY_ROWS_DELETED, new, old - new))
        elif new > old:
            grid.ProcessTableMessage(gridlib.GridTableMessage(self, gridlib.GRIDTABLE_NOTIFY_ROWS_APPENDED, new - old))
        grid.ForceRefresh()


def create_preview_grid(parent: wx.Window, columns: list[tuple[str, int]], values: Callable,
                        colours: Callable) -> tuple[gridlib.Grid, PreviewTable]:
    grid = gridlib.Grid(parent)
    table = PreviewTable([label for label, _w in columns], values, colours)
    grid.SetTable(table, takeOwnership=True)
    grid.EnableEditing(False)
    grid.SetRowLabelSize(0)
    for i, (_label, width) in enumerate(columns):
        grid.SetColSize(i, parent.FromDIP(width))
    return grid, table


class ImportProgress:
    """Traka sa brojem redova i procentom: `with ImportProgress(...) as p:`, pa `p(urađeno, ukupno)`.

    Prikaže se tek ako posao traje duže od `DELAY` sekundi (mali fajl se uveze bez prozora koji blesne).
    """

    DELAY, STEP = 0.4, 0.1

    def __init__(self, parent: wx.Window, title: str, stage: str):
        self.parent, self.title, self.stage = parent, title, stage
        self.dialog: wx.GenericProgressDialog | None = None
        self.started = self.last = time.monotonic()

    def __enter__(self) -> "ImportProgress":
        return self

    def __exit__(self, *_exc) -> None:
        if self.dialog is not None:
            self.dialog.Destroy()
            self.dialog = None

    @staticmethod
    def text(stage: str, done: int, total: int) -> str:
        return tr("{0}: {1} od {2} ({3}%)", stage, done, total, 100 * done // max(total, 1))

    def next_stage(self, stage: str) -> None:
        self.stage = stage

    def __call__(self, done: int, total: int) -> None:
        now = time.monotonic()
        if now - self.started < self.DELAY or now - self.last < self.STEP:
            return
        self.last = now
        message = self.text(self.stage, done, total)
        if self.dialog is None:
            # Opseg je 101, pa traka nikad ne „završi“ sama (tada bi prozor čekao klik).
            self.dialog = wx.GenericProgressDialog(self.title, message + " " * 24, 101, self.parent,
                                                   wx.PD_APP_MODAL | wx.PD_SMOOTH)
        self.dialog.Update(min(100 * done // max(total, 1), 100), message)
