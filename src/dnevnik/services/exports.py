"""PDF (ReportLab) i Excel (openpyxl) izvoz liste pošiljaka."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from dnevnik.db.models import DeliveryStatus, PostagePayer
from dnevnik.money import format_amount
from dnevnik.services.shipments import ShipmentRow, Totals

COLUMNS = [
    ("Rb.", 10),
    ("Datum slanja", 20),
    ("Firma", 34),
    ("Kurir", 24),
    ("Primalac", 40),
    ("Telefon", 26),
    ("Artikal", 30),
    ("Plaća", 20),
    ("Poštarina", 20),
    ("Otkup", 20),
    ("Broj pošiljke", 34),
    ("Isporuka", 24),
]

# Sistemski fontovi sa srpskom latinicom (č, ć, š, ž, đ). Bez njih ReportLab-ovi
# ugrađeni fontovi ne prikazuju ova slova.
_FONT_CANDIDATES = {
    "win32": [
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        (r"C:\Windows\Fonts\tahoma.ttf", r"C:\Windows\Fonts\tahomabd.ttf"),
        (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    ],
    "darwin": [
        (
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ),
    ],
    "linux": [
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ),
    ],
}


MONEY_FORMAT = "#,##0.00"
PLAIN_COLUMNS = {0, 1, 7, 8, 9}  # Rb., datum, plaća, poštarina, otkup


class FontNotFoundError(RuntimeError):
    pass


@dataclass
class ReportInfo:
    title: str
    company_label: str
    period_label: str


def register_fonts() -> tuple[str, str]:
    """Registruje font sa srpskim slovima i vraća (obični, podebljani)."""
    if "DnevnikSans" in pdfmetrics.getRegisteredFontNames():
        return "DnevnikSans", "DnevnikSans-Bold"
    platform_key = "win32" if sys.platform == "win32" else sys.platform
    for regular, bold in _FONT_CANDIDATES.get(platform_key, []):
        if Path(regular).is_file() and Path(bold).is_file():
            pdfmetrics.registerFont(TTFont("DnevnikSans", regular))
            pdfmetrics.registerFont(TTFont("DnevnikSans-Bold", bold))
            return "DnevnikSans", "DnevnikSans-Bold"
    raise FontNotFoundError(
        "Nije pronađen sistemski font sa srpskim slovima (Arial, Tahoma ili Segoe UI)."
    )


def _row_values(index: int, row: ShipmentRow) -> list[str]:
    return [
        str(index),
        row.sent_date.strftime("%d.%m.%Y."),
        row.company_name,
        row.courier_name,
        row.recipient_name,
        row.recipient_phone or "",
        row.article or "",
        PostagePayer(row.postage_payer).label,
        format_amount(row.postage),
        format_amount(row.cod_amount),
        row.tracking_number or "",
        DeliveryStatus(row.delivery_status).label,
    ]


def export_pdf(rows: list[ShipmentRow], totals: Totals, info: ReportInfo, path: Path) -> Path:
    regular, bold = register_fonts()
    path = Path(path)
    generated = datetime.now().strftime("%d.%m.%Y. %H:%M")

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont(regular, 8)
        width, _height = doc.pagesize
        canvas.drawString(doc.leftMargin, 8 * mm, f"Generisano: {generated}")
        canvas.drawRightString(width - doc.rightMargin, 8 * mm, f"Strana {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(path),
        pagesize=landscape(A4),
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=12 * mm,
        bottomMargin=15 * mm,
        title=info.title,
    )
    title_style = ParagraphStyle("t", fontName=bold, fontSize=14, leading=18)
    meta_style = ParagraphStyle("m", fontName=regular, fontSize=9, leading=12)
    cell_style = ParagraphStyle("c", fontName=regular, fontSize=7, leading=8.5)

    story = [
        Paragraph(info.title, title_style),
        Paragraph(f"Firma: {info.company_label} &nbsp;&nbsp; Period: {info.period_label}", meta_style),
        Spacer(1, 4 * mm),
    ]
    data = [[c for c, _w in COLUMNS]]
    # Kratke kolone kao običan tekst (manje memorije); duge kolone se prelamaju (Paragraph).
    for i, row in enumerate(rows, start=1):
        values = _row_values(i, row)
        data.append([v if c in PLAIN_COLUMNS else Paragraph(_escape(v), cell_style) for c, v in enumerate(values)])
    widths = [w * mm * 0.97 for _c, w in COLUMNS]
    table = LongTable(data, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), bold),
                ("FONTNAME", (0, 1), (-1, -1), regular),
                ("FONTSIZE", (0, 1), (-1, -1), 7),
                ("FONTSIZE", (0, 0), (-1, 0), 7.5),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B0B7C3")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F4F7")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (8, 0), (9, -1), "RIGHT"),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Zbirni pregled", ParagraphStyle("z", fontName=bold, fontSize=10, leading=13)))
    story.append(Paragraph(f"Broj pošiljaka: {totals.count}", meta_style))
    story.append(
        Paragraph(f"Poštarina koju plaća pošiljalac: {format_amount(totals.postage_sender)} RSD", meta_style)
    )
    story.append(Paragraph(f"Ukupan otkup: {format_amount(totals.cod_total)} RSD", meta_style))
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return path


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def export_xlsx(rows: list[ShipmentRow], totals: Totals, info: ReportInfo, path: Path) -> Path:
    """Excel izvoz u režimu pisanja red po red (write-only): memorija ne raste sa brojem redova."""
    path = Path(path)
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Pošiljke")
    for idx, (_c, width) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = max(8, width * 0.6)
    header_row = 5
    ws.freeze_panes = f"A{header_row + 1}"

    def cell(value, bold=False, fmt=None, header=False, size=None):
        c = WriteOnlyCell(ws, value=value)
        if header:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3A5F")
            c.alignment = Alignment(vertical="center")
        elif bold or size:
            c.font = Font(bold=bold, size=size or 11)
        if fmt:
            c.number_format = fmt
        return c

    ws.append([cell(info.title, bold=True, size=14)])
    ws.append([f"Firma: {info.company_label}", None, None, f"Period: {info.period_label}"])
    ws.append([f"Generisano: {datetime.now().strftime('%d.%m.%Y. %H:%M')}"])
    ws.append([])
    ws.append([cell(c, header=True) for c, _w in COLUMNS])
    for i, row in enumerate(rows, start=1):
        ws.append(
            [
                i,
                cell(row.sent_date, fmt="DD.MM.YYYY"),
                row.company_name,
                row.courier_name,
                row.recipient_name,
                row.recipient_phone or "",
                row.article or "",
                PostagePayer(row.postage_payer).label,
                cell(row.postage, fmt=MONEY_FORMAT),  # Decimal -> Excel broj
                cell(row.cod_amount, fmt=MONEY_FORMAT),
                row.tracking_number or "",
                DeliveryStatus(row.delivery_status).label,
            ]
        )
    ws.append([])
    ws.append([cell("Broj pošiljaka", bold=True), totals.count])
    ws.append([cell("Poštarina (plaća pošiljalac)", bold=True), cell(totals.postage_sender, fmt=MONEY_FORMAT)])
    ws.append([cell("Ukupan otkup", bold=True), cell(totals.cod_total, fmt=MONEY_FORMAT)])
    wb.save(path)
    return path
