"""PDF (ReportLab) i Excel (openpyxl) izvoz: lista pošiljaka sa izborom kolona i zbirnim finansijskim
pregledom, šablon za uvoz i izvoz primalaca."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

# openpyxl i ReportLab se učitavaju u funkcijama, tek pri izveštaju (brže pokretanje programa, FAZA 5).

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dnevnik.db.models import (
    CodStatus,
    DeliveryStatus,
    InvoiceStatus,
    PickupStatus,
    PostagePayer,
    Recipient,
    RecipientKind,
    Shipment,
)
from dnevnik.dates import format_date
from dnevnik.money import format_amount
from dnevnik.services.finance import DocumentDetail
from dnevnik.services.shipments import SENT_OR_CREATED, ShipmentRow, Totals


@dataclass(frozen=True)
class ReportColumn:
    key: str  # isti ključevi kao kolone glavne tabele ("rb" = redni broj)
    label: str
    width: int  # osnovna širina u PDF-u (mm, pre prilagođavanja širini strane)
    text: Callable[[ShipmentRow], str]
    kind: str = "text"  # text, date, money


def _label(enum_cls, value) -> str:
    return enum_cls(value).label if value else ""


REPORT_COLUMNS: list[ReportColumn] = [
    ReportColumn("rb", "Rb.", 12, lambda r: "", "index"),
    ReportColumn("created_at", "Kreirano", 20, lambda r: r.created_at.strftime("%d.%m.%Y."), "date"),
    ReportColumn("sent_date", "Datum slanja", 20, lambda r: format_date(r.sent_date), "date"),
    ReportColumn("company_name", "Firma", 34, lambda r: r.company_name),
    ReportColumn("courier_name", "Kurir", 24, lambda r: r.courier_name),
    ReportColumn("recipient_name", "Primalac", 40, lambda r: r.recipient_name),
    ReportColumn("recipient_kind", "Vrsta primaoca", 22, lambda r: _label(RecipientKind, r.recipient_kind)),
    ReportColumn("recipient_phone", "Telefon", 26, lambda r: r.recipient_phone or ""),
    ReportColumn("address", "Adresa", 36, lambda r: r.address or ""),
    ReportColumn("city", "Mesto", 24, lambda r: r.city or ""),
    ReportColumn("article", "Artikal", 30, lambda r: r.article or ""),
    ReportColumn("postage_payer", "Plaća", 20, lambda r: PostagePayer(r.postage_payer).label),
    ReportColumn("postage", "Poštarina", 20, lambda r: format_amount(r.postage), "money"),
    ReportColumn("cod_amount", "Otkup", 20, lambda r: format_amount(r.cod_amount), "money"),
    ReportColumn("tracking_number", "Broj pošiljke", 34, lambda r: r.tracking_number or ""),
    ReportColumn("picked_up", "Preuzimanje", 22, lambda r: PickupStatus.from_bool(bool(r.picked_up)).label),
    ReportColumn("delivery_status", "Isporuka", 24, lambda r: DeliveryStatus(r.delivery_status).label),
    ReportColumn("invoice_status", "Fakturisanje", 26, lambda r: _label(InvoiceStatus, r.invoice_status)),
    ReportColumn("cod_status", "Isplata otkupa", 26, lambda r: _label(CodStatus, r.cod_status)),
    ReportColumn("note", "Napomena", 36, lambda r: r.note or ""),
]
COLUMN_BY_KEY = {c.key: c for c in REPORT_COLUMNS}

DEFAULT_PDF_COLUMNS = ["rb", "sent_date", "company_name", "courier_name", "recipient_name", "recipient_phone",
                       "article", "postage_payer", "postage", "cod_amount", "tracking_number", "delivery_status",
                       "invoice_status", "cod_status"]

PAGE_WIDTH_MM = 277  # A4 položeno, bez margina od 10 mm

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


class FontNotFoundError(RuntimeError):
    pass


@dataclass
class ReportInfo:
    title: str
    company_label: str
    period_label: str


def register_fonts() -> tuple[str, str]:
    """Registruje font sa srpskim slovima i vraća (obični, podebljani)."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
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


def resolve_columns(keys: list[str] | None, default: list[str]) -> list[ReportColumn]:
    """Kolone izveštaja redom kojim su zadate (kao u glavnoj tabeli); redni broj je uvek prvi."""
    wanted = ["rb"] + [k for k in (keys if keys else default) if k != "rb"]
    return [COLUMN_BY_KEY[k] for k in dict.fromkeys(wanted) if k in COLUMN_BY_KEY]


def finance_summary(totals: Totals) -> list[tuple[str, str]]:
    """Zbirni finansijski pregled; poštarina i otkup su odvojeni."""
    return [
        ("Broj pošiljaka", str(totals.count)),
        ("Poštarina koju plaća pošiljalac", f"{format_amount(totals.postage_sender)} RSD"),
        ("— fakturisano", f"{format_amount(totals.postage_invoiced)} RSD"),
        ("— nefakturisano", f"{format_amount(totals.postage_not_invoiced)} RSD"),
        ("Poštarina koju plaća primalac (kada je poznata)", f"{format_amount(totals.postage_recipient)} RSD"),
        ("Ukupan otkup", f"{format_amount(totals.cod_total)} RSD"),
        ("— isplaćeno", f"{format_amount(totals.cod_paid)} RSD"),
        ("— neisplaćeno", f"{format_amount(totals.cod_unpaid)} RSD"),
    ]


def export_pdf(rows: list[ShipmentRow], totals: Totals, info: ReportInfo, path: Path,
               columns: list[str] | None = None) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, LongTable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    regular, bold = register_fonts()
    path = Path(path)
    cols = resolve_columns(columns, DEFAULT_PDF_COLUMNS)
    generated = datetime.now().strftime("%d.%m.%Y. %H:%M")

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont(regular, 8)
        width, _height = doc.pagesize
        canvas.drawString(doc.leftMargin, 8 * mm, f"{info.title} — {info.company_label} — generisano: {generated}")
        canvas.drawRightString(width - doc.rightMargin, 8 * mm, f"Strana {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(path), pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm,
        topMargin=12 * mm, bottomMargin=15 * mm, title=info.title,
    )
    # Mnogo kolona: manja slova; širine se srazmerno uklapaju u širinu strane.
    font_size = 7 if len(cols) <= 14 else 6
    title_style = ParagraphStyle("t", fontName=bold, fontSize=14, leading=18)
    meta_style = ParagraphStyle("m", fontName=regular, fontSize=9, leading=12)
    cell_style = ParagraphStyle("c", fontName=regular, fontSize=font_size, leading=font_size + 1.5)
    head_style = ParagraphStyle("h", fontName=bold, fontSize=font_size, leading=font_size + 1.5,
                                textColor=colors.white)

    story = [
        Paragraph(_escape(info.title), title_style),
        Paragraph(f"Firma: {_escape(info.company_label)} &nbsp;&nbsp; Period: {_escape(info.period_label)}"
                  f" &nbsp;&nbsp; Generisano: {generated}", meta_style),
        Spacer(1, 4 * mm),
    ]
    data = [[Paragraph(_escape(c.label), head_style) for c in cols]]  # dugi nazivi se prelamaju
    # Kratke kolone kao običan tekst (manje memorije); duge kolone se prelamaju (Paragraph).
    for i, row in enumerate(rows, start=1):
        line = []
        for c in cols:
            if c.kind == "index":
                line.append(str(i))
            elif c.kind in ("date", "money"):
                line.append(c.text(row))
            else:
                line.append(Paragraph(_escape(c.text(row)), cell_style))
        data.append(line)
    base = sum(c.width for c in cols)
    scale = min(1.0, PAGE_WIDTH_MM / base)
    widths = [c.width * scale * mm for c in cols]
    style = [
        ("FONTNAME", (0, 0), (-1, 0), bold),
        ("FONTNAME", (0, 1), (-1, -1), regular),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B0B7C3")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F4F7")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    for idx, c in enumerate(cols):
        if c.kind == "money":
            style.append(("ALIGN", (idx, 0), (idx, -1), "RIGHT"))
    table = LongTable(data, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle(style))
    story.append(table)
    story.append(Spacer(1, 5 * mm))
    summary = Table([[k, v] for k, v in finance_summary(totals)], colWidths=[85 * mm, 45 * mm], hAlign="LEFT")
    summary.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), regular),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#B0B7C3")),
    ]))
    story.append(KeepTogether([
        Paragraph("Zbirni finansijski pregled", ParagraphStyle("z", fontName=bold, fontSize=10, leading=13)),
        Spacer(1, 2 * mm), summary,
    ]))
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return path


def export_document_pdf(detail: DocumentDetail, path: Path) -> Path:
    """Faktura kurira ili isplata otkupa kao poseban dokument (A4 uspravno): zaglavlje, stavke, ukupno."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    regular, bold = register_fonts()
    path = Path(path)
    generated = datetime.now().strftime("%d.%m.%Y. %H:%M")
    what = "Poštarina" if detail.invoice else "Otkup"

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont(regular, 8)
        width, _height = doc.pagesize
        canvas.drawString(doc.leftMargin, 8 * mm, f"{detail.title} — generisano: {generated}")
        canvas.drawRightString(width - doc.rightMargin, 8 * mm, f"Strana {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm, title=detail.title)
    title_style = ParagraphStyle("t", fontName=bold, fontSize=15, leading=19)
    meta_style = ParagraphStyle("m", fontName=regular, fontSize=9.5, leading=13)
    meta_bold = ParagraphStyle("mb", fontName=bold, fontSize=9.5, leading=13)
    cell_style = ParagraphStyle("c", fontName=regular, fontSize=8, leading=10)
    head_style = ParagraphStyle("h", fontName=bold, fontSize=8, leading=10, textColor=colors.white)

    def pair(label: str, value: str):
        return [Paragraph(_escape(label), meta_bold), Paragraph(_escape(value), meta_style)]

    head = [
        pair("Firma:", detail.company_name),
        *[pair("", line) for line in detail.company_details],
        pair("Kurirska služba:", detail.courier_name),
        pair("Broj fakture:" if detail.invoice else "Izvod / nalog:", detail.number or "—"),
        pair("Datum fakture:" if detail.invoice else "Datum isplate:", format_date(detail.doc_date)),
    ]
    if detail.note:
        head.append(pair("Napomena:", detail.note))
    head_table = Table(head, colWidths=[38 * mm, 142 * mm], hAlign="LEFT")
    head_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1)]))
    labels = ["Rb.", "Datum slanja", "Primalac", "Mesto", "Broj pošiljke", f"{what} ukupno",
              "Na ovoj fakturi" if detail.invoice else "Isplaćeno"]
    data = [[Paragraph(_escape(x), head_style) for x in labels]]
    for i, line in enumerate(detail.lines, start=1):
        data.append([str(i), format_date(line.sent_date), Paragraph(_escape(line.recipient_name), cell_style),
                     Paragraph(_escape(line.city), cell_style), Paragraph(_escape(line.tracking_number), cell_style),
                     format_amount(line.total), format_amount(line.amount)])
    data.append(["", "", Paragraph("Ukupno", ParagraphStyle("u", fontName=bold, fontSize=8, leading=10)),
                 "", "", "", format_amount(detail.total)])
    widths = [10, 21, 48, 26, 33, 21, 21]
    table = LongTable(data, colWidths=[w * mm for w in widths], repeatRows=1)
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), regular),
        ("FONTNAME", (0, -1), (-1, -1), bold),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
        ("GRID", (0, 0), (-1, -2), 0.25, colors.HexColor("#B0B7C3")),
        ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.HexColor("#1F3A5F")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F2F4F7")]),
        ("ALIGN", (5, 0), (6, -1), "RIGHT"),
        ("ALIGN", (0, 1), (0, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story = [
        Paragraph(_escape(detail.title), title_style), Spacer(1, 4 * mm), head_table, Spacer(1, 6 * mm), table,
        Spacer(1, 5 * mm),
        Paragraph(f"Pošiljaka: {len(detail.lines)} &nbsp;&nbsp; Ukupno "
                  + ("na fakturi" if detail.invoice else "isplaćeno") + f": <font name=\"{bold}\">{format_amount(detail.total)} RSD</font>",
                  meta_style),
    ]
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return path


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _xlsx_cell(ws, value, bold=False, fmt=None, header=False, size=None):
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill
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


def export_xlsx(rows: list[ShipmentRow], totals: Totals, info: ReportInfo, path: Path,
                columns: list[str] | None = None) -> Path:
    """Excel izvoz u režimu pisanja red po red (write-only): memorija ne raste sa brojem redova.

    Datumi su Excel datumi, iznosi su brojevi (sa formatom), pa se mogu sabirati u Excel-u.
    """
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    path = Path(path)
    cols = resolve_columns(columns, [c.key for c in REPORT_COLUMNS])
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Pošiljke")
    for idx, c in enumerate(cols, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = max(8, c.width * 0.6)
    header_row = 5
    ws.freeze_panes = f"A{header_row + 1}"

    def cell(value, **kw):
        return _xlsx_cell(ws, value, **kw)

    ws.append([cell(info.title, bold=True, size=14)])
    ws.append([f"Firma: {info.company_label}", None, None, f"Period: {info.period_label}"])
    ws.append([f"Generisano: {datetime.now().strftime('%d.%m.%Y. %H:%M')}"])
    ws.append([])
    ws.append([cell(c.label, header=True) for c in cols])
    for i, row in enumerate(rows, start=1):
        line = []
        for c in cols:
            if c.kind == "index":
                line.append(i)
            elif c.kind == "date":
                value = row.created_at.date() if c.key == "created_at" else row.sent_date
                line.append(cell(value, fmt="DD.MM.YYYY"))
            elif c.kind == "money":
                line.append(cell(getattr(row, c.key), fmt=MONEY_FORMAT))  # Decimal -> Excel broj
            else:
                line.append(c.text(row))
        ws.append(line)
    ws.append([])
    ws.append([cell("Zbirni finansijski pregled", bold=True)])
    numbers = [totals.count, totals.postage_sender, totals.postage_invoiced, totals.postage_not_invoiced,
               totals.postage_recipient, totals.cod_total, totals.cod_paid, totals.cod_unpaid]
    for (label, _text), value in zip(finance_summary(totals), numbers):
        ws.append([cell(label, bold=True), value if isinstance(value, int) else cell(value, fmt=MONEY_FORMAT)])
    wb.save(path)
    return path


# --- izvoz primalaca --------------------------------------------------------------------
RECIPIENT_COLUMNS = [("Ime i prezime / naziv", 34), ("Vrsta lica", 14), ("PIB", 12), ("Matični broj", 13),
                     ("Telefon", 16), ("Dodatni telefon", 16), ("Adresa", 32), ("Mesto", 18), ("Napomena", 30),
                     ("Broj pošiljaka", 14), ("Poslednja pošiljka", 16)]


def export_recipients_xlsx(session: Session, path: Path) -> int:
    """Svi primaoci (zajednički za sve firme) sa brojem pošiljaka; vraća broj primalaca."""
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    path = Path(path)
    stats = (select(Shipment.recipient_id, func.count(Shipment.id).label("n"),
                    func.max(SENT_OR_CREATED).label("last"))
             .where(Shipment.is_deleted.is_(False)).group_by(Shipment.recipient_id).subquery())
    stmt = (select(Recipient, stats.c.n, stats.c.last).outerjoin(stats, stats.c.recipient_id == Recipient.id)
            .order_by(Recipient.name, Recipient.id))
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Primaoci")
    for idx, (_l, width) in enumerate(RECIPIENT_COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = "A2"
    ws.append([_xlsx_cell(ws, label, header=True) for label, _w in RECIPIENT_COLUMNS])
    count = 0
    for r, n, last in session.execute(stmt):
        ws.append([r.name, _label(RecipientKind, r.kind), r.pib or "", r.registration_number or "",
                   r.phone or "", r.phone2 or "", r.address or "", r.city or "", r.note or "", n or 0,
                   _xlsx_cell(ws, last, fmt="DD.MM.YYYY") if last else ""])
        count += 1
    wb.save(path)
    return count
