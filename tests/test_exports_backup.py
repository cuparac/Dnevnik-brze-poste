import sqlite3
from datetime import date

import pytest
from openpyxl import load_workbook

from dnevnik.services.backup import BackupError, create_backup, integrity_ok
from dnevnik.services.companies import CompanyInput, create_company
from dnevnik.services.exports import ReportInfo, export_pdf, export_xlsx
from dnevnik.services.shipments import ShipmentFilter, ShipmentInput, create_shipment, list_rows, totals

INFO = ReportInfo(title="Pregled pošiljaka", company_label="Šećer d.o.o.", period_label="2026")


@pytest.fixture
def filled(session, city_express):
    company = create_company(session, CompanyInput(name="Šećer d.o.o."))
    for i in range(120):
        create_shipment(
            session,
            ShipmentInput(company_id=company.id, courier_id=city_express.id, sent_date=date(2026, 3, 1),
                          recipient_name=f"Đorđe Čavić {i}", recipient_phone="0641112233", article="Žica",
                          postage="350,00", cod_amount="1.000,00", tracking_number=f"688 001/{i:08d}"),
        )
    flt = ShipmentFilter()
    return list_rows(session, flt), totals(session, flt)


def test_pdf_export(tmp_path, filled):
    rows, t = filled
    path = export_pdf(rows, t, INFO, tmp_path / "izvestaj.pdf")
    data = path.read_bytes()
    assert data.startswith(b"%PDF")
    assert data.count(b"/Type /Page") >= 3  # 120 redova -> više strana
    assert b"/FontFile2" in data  # ugrađen TrueType font sa srpskim slovima (ne samo Helvetica)


def test_pdf_font_has_serbian_letters():
    from reportlab.pdfbase import pdfmetrics

    from dnevnik.services.exports import register_fonts

    regular, _ = register_fonts()
    face = pdfmetrics.getFont(regular).face
    for ch in "čćšžđČĆŠŽĐ":
        assert ord(ch) in face.charToGlyph, f"font nema slovo {ch}"


def test_excel_export(tmp_path, filled):
    rows, t = filled
    path = export_xlsx(rows, t, INFO, tmp_path / "izvoz.xlsx")
    ws = load_workbook(path).active
    assert ws["A1"].value == "Pregled pošiljaka"
    assert ws.cell(row=5, column=1).value == "Rb."
    assert ws.cell(row=6, column=5).value.startswith("Đorđe Čavić")
    assert ws.cell(row=6, column=9).value == 350
    assert ws.cell(row=6, column=9).number_format == "#,##0.00"
    assert ws.max_row >= 5 + 120


def test_backup_creates_valid_copy(db, filled, tmp_path):
    target_dir = tmp_path / "rezervne"
    target_dir.mkdir()
    copy = create_backup(db.path, target_dir)
    assert copy.parent == target_dir and integrity_ok(copy)
    con = sqlite3.connect(copy)
    try:
        assert con.execute("SELECT count(*) FROM shipment").fetchone()[0] == 120
    finally:
        con.close()


def test_backup_missing_folder(db, tmp_path):
    with pytest.raises(BackupError):
        create_backup(db.path, tmp_path / "ne_postoji")
