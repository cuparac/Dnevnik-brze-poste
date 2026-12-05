"""Virtuelna tabela pošiljaka: grid čita samo redove koji su vidljivi."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import wx
import wx.grid as gridlib

from dnevnik.db.models import DeliveryStatus, PostagePayer
from dnevnik.money import format_amount
from dnevnik.services.shipments import ShipmentRow


@dataclass(frozen=True)
class Column:
    key: str  # ključ za sortiranje u servisu ("" = ne sortira se)
    label: str
    width: int
    value: Callable[[int, ShipmentRow], str]
    right: bool = False


COLUMNS: list[Column] = [
    Column("", "Rb.", 50, lambda i, r: str(i + 1), right=True),
    Column("created_at", "Kreirano", 90, lambda i, r: r.created_at.strftime("%d.%m.%Y.")),
    Column("sent_date", "Datum slanja", 95, lambda i, r: r.sent_date.strftime("%d.%m.%Y.")),
    Column("company_name", "Firma", 140, lambda i, r: r.company_name),
    Column("courier_name", "Kurir", 100, lambda i, r: r.courier_name),
    Column("recipient_name", "Primalac", 170, lambda i, r: r.recipient_name),
    Column("recipient_phone", "Telefon", 105, lambda i, r: r.recipient_phone or ""),
    Column("article", "Artikal", 130, lambda i, r: r.article or ""),
    Column("postage_payer", "Plaća poštarinu", 105, lambda i, r: PostagePayer(r.postage_payer).label),
    Column("postage", "Poštarina", 85, lambda i, r: format_amount(r.postage), right=True),
    Column("cod_amount", "Otkup", 90, lambda i, r: format_amount(r.cod_amount), right=True),
    Column("tracking_number", "Broj pošiljke", 135, lambda i, r: r.tracking_number or ""),
    Column("", "Preuzeto", 70, lambda i, r: "Da" if r.picked_up else "Ne"),
    Column("delivery_status", "Isporuka", 120, lambda i, r: DeliveryStatus(r.delivery_status).label),
]


class ShipmentTable(gridlib.GridTableBase):
    def __init__(self):
        super().__init__()
        self.rows: list[ShipmentRow] = []

    def GetNumberRows(self):
        return len(self.rows)

    def GetNumberCols(self):
        return len(COLUMNS)

    def GetColLabelValue(self, col):
        return COLUMNS[col].label

    def IsEmptyCell(self, row, col):
        return False

    def GetValue(self, row, col):
        if 0 <= row < len(self.rows):
            return COLUMNS[col].value(row, self.rows[row])
        return ""

    def SetValue(self, row, col, value):
        # Tabela je samo za pregled; izmene idu kroz forme i servise.
        pass

    def replace_rows(self, grid: gridlib.Grid, rows: list[ShipmentRow]) -> None:
        old, new = len(self.rows), len(rows)
        self.rows = rows
        grid.BeginBatch()
        if new < old:
            grid.ProcessTableMessage(
                gridlib.GridTableMessage(self, gridlib.GRIDTABLE_NOTIFY_ROWS_DELETED, new, old - new)
            )
        elif new > old:
            grid.ProcessTableMessage(
                gridlib.GridTableMessage(self, gridlib.GRIDTABLE_NOTIFY_ROWS_APPENDED, new - old)
            )
        grid.EndBatch()
        grid.ForceRefresh()


def create_shipment_grid(parent: wx.Window) -> tuple[gridlib.Grid, ShipmentTable]:
    grid = gridlib.Grid(parent)
    table = ShipmentTable()
    grid.SetTable(table, takeOwnership=True)
    grid.EnableEditing(False)
    grid.SetRowLabelSize(0)
    grid.SetSelectionMode(gridlib.Grid.GridSelectRows)
    grid.EnableDragColMove(True)  # promena redosleda kolona
    grid.EnableDragColSize(True)  # promena širine kolona
    grid.EnableDragRowSize(False)
    grid.SetDefaultRowSize(24)
    grid.SetColLabelSize(28)
    grid.SetDefaultCellOverflow(False)
    for idx, col in enumerate(COLUMNS):
        grid.SetColSize(idx, col.width)
        if col.right:
            attr = gridlib.GridCellAttr()
            attr.SetAlignment(wx.ALIGN_RIGHT, wx.ALIGN_CENTRE)
            grid.SetColAttr(idx, attr)
    return grid, table
