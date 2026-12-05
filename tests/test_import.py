"""FAZA 2c: uvoz iz Excel-a — prepoznavanje kolona, provera, duplikati, izmena uz kontrolu, šablon."""

from datetime import date, datetime
from decimal import Decimal

import pytest
from openpyxl import Workbook, load_workbook

from dnevnik.db.models import DeliveryStatus, PostagePayer, Shipment
from dnevnik.services import ValidationError
from dnevnik.services.exports import ReportInfo, export_xlsx
from dnevnik.services.importer import (
    ACTION_DUPLICATE,
    ACTION_ERROR,
    ACTION_NEW,
    ACTION_UPDATE,
    ImportFileError,
    export_import_template,
    preview_import,
    run_import,
)
from dnevnik.services.shipments import ShipmentFilter, ShipmentInput, create_shipment, list_rows, status_history, totals


def _write(path, header, rows, title_rows=0):
    wb = Workbook()
    ws = wb.active
    for _ in range(title_rows):
        ws.append(["Naslov"])
    ws.append(header)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


HEADER = ["Datum slanja *", "Firma", "Kurir *", "Primalac *", "Telefon", "Plaća poštarinu", "Poštarina", "Otkup",
          "Broj pošiljke", "Isporuka", "Nepoznata"]


def test_preview_and_import(tmp_path, session, two_companies, city_express):
    a, b = two_companies
    path = _write(tmp_path / "uvoz.xlsx", HEADER, [
        [datetime(2026, 12, 1), "Firma A", "BEX", "Đorđe Đokić", "064 111 222", "Pošiljalac", 350, 1200.5,
         206897445, "Isporučena", "x"],
        ["02.12.2026.", "", "City Express", "Ana", "", "primalac", "", "", "688 002 12345678", "", ""],
        ["03.12.2026", "firma b", "bex", "Marko", "", "", "abc", "", "", "", ""],  # neispravna poštarina
        ["04.12.2026", "Nema Firme", "BEX", "Jovan", "", "", 300, "", "", "", ""],  # nepoznata firma
        ["05.12.2026", "Firma A", "City Express", "Mile", "", "", 300, "", "999", "", ""],  # loš broj
        ["06.12.2026", "Firma A", "BEX", "Duplikat", "", "", 300, "", "206897445", "", ""],  # isti broj u fajlu
        [None, None, None, None, None, None, None, None, None, None, None],  # prazan red
    ], title_rows=2)
    preview = preview_import(session, path, default_company_id=b.id)
    assert preview.header_row == 3
    assert preview.unknown_headers == ["Nepoznata"]
    actions = [(r.row_number, r.action) for r in preview.rows]
    assert actions == [(4, ACTION_NEW), (5, ACTION_NEW), (6, ACTION_ERROR), (7, ACTION_ERROR), (8, ACTION_ERROR),
                       (9, ACTION_DUPLICATE)]
    assert "Poštarina: neispravan iznos." in preview.rows[2].messages
    assert "ne postoji" in preview.rows[3].messages[0]
    assert preview.rows[1].company == "Firma B"  # firma izabrana pri uvozu
    assert session.query(Shipment).count() == 0  # pregled ništa ne upisuje

    result = run_import(session, preview)
    assert (result.created, result.updated, result.skipped) == (2, 0, 4)
    rows = {r.recipient_name: r for r in list_rows(session, ShipmentFilter())}
    first = rows["Đorđe Đokić"]
    assert first.sent_date == date(2026, 12, 1) and first.cod_amount == Decimal("1200.50")
    assert first.postage == Decimal("350.00") and first.tracking_number == "206897445"
    assert first.delivery_status == DeliveryStatus.DELIVERED.value
    assert rows["Ana"].postage_payer == PostagePayer.RECIPIENT.value
    assert rows["Ana"].tracking_number == "688 002/12345678"
    # Isti fajl ponovo: sve što je upisano su sada duplikati.
    again = preview_import(session, path, default_company_id=b.id)
    assert [r.action for r in again.rows][:2] == [ACTION_DUPLICATE, ACTION_DUPLICATE]


def test_update_existing_only_when_chosen(tmp_path, session, two_companies):
    a, _ = two_companies
    from dnevnik.services.couriers import list_couriers

    bex = next(c for c in list_couriers(session) if c.name == "BEX")
    s = create_shipment(session, ShipmentInput(a.id, bex.id, date(2026, 12, 1), "Petar", "060 1", "Majica",
                                               postage="300", tracking_number="111", note="stara napomena"))
    path = _write(tmp_path / "izmena.xlsx", ["Datum slanja", "Kurir", "Primalac", "Broj pošiljke", "Poštarina",
                                              "Isporuka"],
                  [["01.12.2026", "BEX", "Petar", "111", 320, "Vraćena"]])
    assert preview_import(session, path, a.id).rows[0].action == ACTION_DUPLICATE
    preview = preview_import(session, path, a.id, update_existing=True)
    assert preview.rows[0].action == ACTION_UPDATE
    run_import(session, preview)
    session.refresh(s)
    assert s.postage == Decimal("320.00") and s.delivery_status == DeliveryStatus.RETURNED.value
    assert s.note == "stara napomena" and s.article == "Majica"  # kolona nije u fajlu → ne menja se
    assert [h.source for h in status_history(session, s.id)] == ["Uvoz iz Excel-a"]


def test_duplicate_without_tracking_number(tmp_path, session, two_companies):
    a, _ = two_companies
    from dnevnik.services.couriers import list_couriers

    bex = next(c for c in list_couriers(session) if c.name == "BEX")
    create_shipment(session, ShipmentInput(a.id, bex.id, date(2026, 12, 1), "Petar", postage="300"))
    path = _write(tmp_path / "d.xlsx", ["Datum slanja", "Firma", "Kurir", "Primalac", "Poštarina"],
                  [["01.12.2026", "Firma A", "BEX", "petar", "300,00"],
                   ["01.12.2026", "Firma A", "BEX", "Petar", "310,00"]])
    assert [r.action for r in preview_import(session, path, None).rows] == [ACTION_DUPLICATE, ACTION_NEW]


def test_import_is_all_or_nothing(tmp_path, session, two_companies):
    a, _ = two_companies
    path = _write(tmp_path / "x.xlsx", ["Datum slanja", "Kurir", "Primalac", "Poštarina"],
                  [["01.12.2026", "BEX", "Prvi", "100"], ["02.12.2026", "BEX", "Drugi", "100"]])
    preview = preview_import(session, path, a.id)
    preview.rows[1].data.postage = "-5"  # npr. podaci promenjeni između pregleda i upisa
    with pytest.raises(ValidationError) as err:
        run_import(session, preview)
    assert "ništa nije upisano" in err.value.errors[-1]
    assert session.query(Shipment).count() == 0


def test_wrong_files(tmp_path, session):
    bad = tmp_path / "nije.xlsx"
    bad.write_text("tekst")
    with pytest.raises(ImportFileError):
        preview_import(session, bad, None)
    no_header = _write(tmp_path / "bez.xlsx", ["A", "B"], [[1, 2]])
    with pytest.raises(ImportFileError):
        preview_import(session, no_header, None)


def test_program_export_can_be_imported(tmp_path, session, two_companies, city_express):
    """Fajl iz Excel izvoza programa se prepoznaje (zaglavlje u 5. redu, zbirni pregled ispod se ignoriše)."""
    a, b = two_companies
    for i in range(3):
        create_shipment(session, ShipmentInput(a.id, city_express.id, date(2026, 3, 1 + i), f"Primalac {i}",
                                               "064 1", postage="350", cod_amount="1.000,00",
                                               tracking_number=f"68800100000{i:03d}"))
    flt = ShipmentFilter()
    path = export_xlsx(list_rows(session, flt), totals(session, flt), ReportInfo("T", "Sve", "2026"),
                       tmp_path / "izvoz.xlsx")
    preview = preview_import(session, path, None)
    assert preview.header_row == 5
    assert [r.action for r in preview.rows] == [ACTION_DUPLICATE] * 3
    session.query(Shipment).update({Shipment.is_deleted: True})
    session.commit()
    preview = preview_import(session, path, None)
    assert [r.action for r in preview.rows] == [ACTION_NEW] * 3, [r.messages for r in preview.rows]


def test_template(tmp_path, session, two_companies):
    path = export_import_template(session, tmp_path / "sablon.xlsx")
    wb = load_workbook(path)
    ws = wb["Pošiljke"]
    assert ws["A1"].value == "Datum slanja *" and ws.max_row == 1  # bez primera podataka
    text = " ".join(str(c.value) for row in wb["Uputstvo"].iter_rows() for c in row if c.value)
    assert "Firma A" in text and "City Express" in text
    preview = preview_import(session, path, None)  # prazan šablon: nema redova, nema greške
    assert preview.rows == []
