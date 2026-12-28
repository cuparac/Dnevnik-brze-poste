"""Virtuelna tabela pošiljaka: grid čita samo redove koji su vidljivi."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import wx
import wx.grid as gridlib

from dnevnik.db.models import ClaimStatus, CodStatus, DeliveryStatus, InvoiceStatus, PostagePayer, RecipientKind
from dnevnik.i18n import tr
from dnevnik.money import format_amount
from dnevnik.services.shipments import ShipmentRow


@dataclass(frozen=True)
class Column:
    key: str  # ključ za sortiranje u servisu ("" = ne sortira se)
    label: str
    width: int
    value: Callable[[int, ShipmentRow], str]
    right: bool = False
    check: bool = False  # kolona sa kvačicom (klik menja status)
    select: bool = False  # kućica za označavanje reda (Prikaz → Kućice za označavanje)

    @property
    def ident(self) -> str:
        """Ključ kolone u podešavanjima (redosled) i izvozu."""
        return "oznaka" if self.select else (self.key or "rb")


COLUMNS: list[Column] = [
    Column("", tr("Rb."), 50, lambda i, r: str(i + 1), right=True),
    Column("created_at", tr("Kreirano"), 90, lambda i, r: r.created_at.strftime("%d.%m.%Y.")),
    # Datum slanja = kada je kurir preuzeo; prazno dok ne preuzme.
    Column("sent_date", tr("Datum slanja"), 95, lambda i, r: r.sent_date.strftime("%d.%m.%Y.") if r.sent_date else ""),
    Column("company_name", tr("Firma"), 140, lambda i, r: r.company_name),
    Column("courier_name", tr("Kurir"), 100, lambda i, r: r.courier_name),
    Column("recipient_name", tr("Primalac"), 170, lambda i, r: r.recipient_name),
    Column("recipient_kind", tr("Vrsta primaoca"), 95,
           lambda i, r: RecipientKind(r.recipient_kind).label if r.recipient_kind else ""),
    Column("recipient_phone", tr("Telefon"), 105, lambda i, r: r.recipient_phone or ""),
    Column("address", tr("Adresa"), 150, lambda i, r: r.address or ""),
    Column("city", tr("Mesto"), 100, lambda i, r: r.city or ""),
    Column("article", tr("Artikal"), 130, lambda i, r: r.article or ""),
    Column("postage_payer", tr("Plaća poštarinu"), 105, lambda i, r: PostagePayer(r.postage_payer).label),
    Column("postage", tr("Poštarina"), 85, lambda i, r: format_amount(r.postage), right=True),
    Column("cod_amount", tr("Otkup"), 90, lambda i, r: format_amount(r.cod_amount), right=True),
    Column("tracking_number", tr("Broj pošiljke"), 135, lambda i, r: r.tracking_number or ""),
    Column("picked_up", tr("Preuzeto"), 70, lambda i, r: "1" if r.picked_up else "", check=True),
    Column("delivery_status", tr("Isporuka"), 120, lambda i, r: DeliveryStatus(r.delivery_status).label),
    Column("delivered_date", tr("Datum isporuke"), 105,
           lambda i, r: r.delivered_date.strftime("%d.%m.%Y.") if r.delivered_date else ""),
    Column("invoice_status", tr("Fakturisanje"), 130,
           lambda i, r: InvoiceStatus(r.invoice_status).label if r.invoice_status else ""),
    Column("cod_status", tr("Isplata otkupa"), 130, lambda i, r: CodStatus(r.cod_status).label if r.cod_status else ""),
    Column("claim_status", tr("Reklamacija"), 110,
           lambda i, r: ClaimStatus(r.claim_status).label if r.claim_status else ""),
    Column("note", tr("Napomena"), 150, lambda i, r: r.note or ""),
    # Na kraju spiska (indeksi ostalih kolona i sačuvana podešavanja se ne menjaju), a u prikazu uvek prva.
    Column("", tr("Sve"), 40, lambda i, r: "", select=True),
]

PICKED_UP_COL = next(i for i, c in enumerate(COLUMNS) if c.check)
ENTRY_COL = 0  # „Rb.“: strelica i klik za redosled po unosu
SELECT_COL = next(i for i, c in enumerate(COLUMNS) if c.select)


class ShipmentTable(gridlib.GridTableBase):
    def __init__(self):
        super().__init__()
        self.rows: list[ShipmentRow] = []
        self.sort_col, self.sort_desc = ENTRY_COL, True  # kolona po kojoj je poređano
        self.offset = 0  # redni broj prvog reda (prikaz po stranama: druga strana počinje od 31, ...)

    def GetNumberRows(self):
        return len(self.rows)

    def GetNumberCols(self):
        return len(COLUMNS)

    def GetColLabelValue(self, col):
        label = COLUMNS[col].label
        return label if col != self.sort_col else ("▼ " if self.sort_desc else "▲ ") + label

    def IsEmptyCell(self, row, col):
        return False

    def GetTypeName(self, row, col):
        column = COLUMNS[col]
        return gridlib.GRID_VALUE_BOOL if column.check or column.select else gridlib.GRID_VALUE_STRING

    def GetValue(self, row, col):
        if COLUMNS[col].select:  # kućica prikazuje da li je red označen
            grid = self.GetView()
            return "1" if grid is not None and 0 <= row < len(self.rows) and grid.IsInSelection(row, 0) else ""
        if 0 <= row < len(self.rows):
            return COLUMNS[col].value(self.offset + row, self.rows[row])
        return ""

    def SetValue(self, row, col, value):
        # Tabela je samo za pregled; izmene idu kroz forme i servise.
        pass

    def replace_rows(self, grid: gridlib.Grid, rows: list[ShipmentRow], offset: int = 0) -> None:
        old, new = len(self.rows), len(rows)
        self.rows = rows
        self.offset = offset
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
        elif col.check or col.select:
            attr = gridlib.GridCellAttr()
            attr.SetRenderer(gridlib.GridCellBoolRenderer())
            attr.SetAlignment(wx.ALIGN_CENTRE, wx.ALIGN_CENTRE)
            grid.SetColAttr(idx, attr)
    return grid, table
