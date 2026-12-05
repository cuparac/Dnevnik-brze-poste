"""Vraćanje obrisanih pošiljaka i faktura / isplata otkupa kao poseban PDF dokument."""

from datetime import date
from decimal import Decimal

import pytest

from dnevnik.db.models import Shipment
from dnevnik.services import ValidationError
from dnevnik.services.companies import CompanyInput, update_company
from dnevnik.services.couriers import list_couriers
from dnevnik.services.exports import export_document_pdf, resolve_columns
from dnevnik.services.finance import DocumentInput, create_invoice, create_payout, document_detail
from dnevnik.services.shipments import (
    ShipmentFilter,
    ShipmentInput,
    create_shipment,
    delete_shipments,
    list_deleted,
    list_rows,
    restore_shipments,
    status_history,
)


@pytest.fixture
def bex(session):
    return next(c for c in list_couriers(session) if c.name == "BEX")


def _ship(session, company, courier, name, day=1, postage="300,00", cod="", city=""):
    return create_shipment(session, ShipmentInput(
        company_id=company.id, courier_id=courier.id, sent_date=date(2026, 12, day), recipient_name=name,
        postage=postage, cod_amount=cod, city=city, tracking_number=f"20689{day:04d}",
    ))


def test_deleted_list_and_restore(session, two_companies, bex):
    a, b = two_companies
    s1 = _ship(session, a, bex, "Prvi")
    s2 = _ship(session, a, bex, "Drugi", day=2)
    s3 = _ship(session, b, bex, "Treći", day=3)
    assert list_deleted(session) == []
    delete_shipments(session, [s1.id, s3.id])
    deleted = list_deleted(session)
    assert {r.id for r in deleted} == {s1.id, s3.id}
    assert all(r.deleted_at is not None for r in deleted)
    assert [r.id for r in list_deleted(session, a.id)] == [s1.id]  # samo izabrana firma
    assert {r.id for r in list_rows(session, ShipmentFilter())} == {s2.id}

    assert restore_shipments(session, [s1.id, s2.id]) == 1  # s2 nije obrisana: ne broji se
    assert {r.id for r in list_rows(session, ShipmentFilter())} == {s1.id, s2.id}
    assert [r.id for r in list_deleted(session)] == [s3.id]
    history = [(h.kind, h.old_label, h.new_label) for h in status_history(session, s1.id)]
    assert history == [("Brisanje", "Obrisana", "Aktivna"), ("Brisanje", "Aktivna", "Obrisana")]


def test_deleted_shipment_from_old_version_without_date(session, two_companies, bex):
    a, _ = two_companies
    s = _ship(session, a, bex, "Stara")
    session.query(Shipment).filter_by(id=s.id).update({Shipment.is_deleted: True, Shipment.updated_at: None})
    session.commit()
    row = list_deleted(session)[0]
    assert row.id == s.id and row.deleted_at is None
    assert restore_shipments(session, [s.id]) == 1


def test_invoice_document_detail_and_pdf(session, two_companies, bex, tmp_path):
    a, _ = two_companies
    update_company(session, a.id, CompanyInput(name="Firma A", pib="100000001", address="Glavna 1", city="Beograd"))
    s1 = _ship(session, a, bex, "Zoran", day=5, postage="300,00", city="Niš")
    s2 = _ship(session, a, bex, "Ana", day=2, postage="500,00")
    inv = create_invoice(session, DocumentInput(a.id, bex.id, "F-12/2026", date(2026, 12, 10), "decembar",
                                                [(s1.id, "300,00"), (s2.id, "200,00")]))
    d = document_detail(session, True, inv.id)
    assert d.title == "Faktura kurira broj F-12/2026"
    assert (d.company_name, d.courier_name, d.note) == ("Firma A", "BEX", "decembar")
    assert d.company_details == ["PIB: 100000001", "Adresa: Glavna 1, Beograd"]
    assert [(line.recipient_name, line.total, line.amount) for line in d.lines] == [
        ("Ana", Decimal("500.00"), Decimal("200.00")), ("Zoran", Decimal("300.00"), Decimal("300.00"))]
    assert d.lines[1].city == "Niš" and d.lines[1].tracking_number
    assert d.total == Decimal("500.00")
    path = export_document_pdf(d, tmp_path / "faktura.pdf")
    assert path.read_bytes().startswith(b"%PDF")


def test_payout_document_and_many_items(session, two_companies, bex, tmp_path):
    a, _ = two_companies
    ships = [_ship(session, a, bex, f"Primalac {i}", day=1 + i % 28, cod="1.000,00") for i in range(120)]
    payout = create_payout(session, DocumentInput(a.id, bex.id, "", date(2026, 12, 20), "",
                                                  [(s.id, "1.000,00") for s in ships]))
    d = document_detail(session, False, payout.id)
    assert d.title == "Isplata otkupa" and d.number == ""
    assert d.total == Decimal("120000.00") and len(d.lines) == 120
    assert export_document_pdf(d, tmp_path / "isplata.pdf").stat().st_size > 0  # više strana
    with pytest.raises(ValidationError):
        document_detail(session, False, 9999)


def test_report_columns_follow_given_order():
    keys = [c.key for c in resolve_columns(["postage", "recipient_name", "rb", "nepostojeca"], [])]
    assert keys == ["rb", "postage", "recipient_name"]
