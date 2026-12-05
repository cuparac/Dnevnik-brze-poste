"""FAZA 2: fakture, isplate otkupa, statusi, istorija finansija, zbirovi i filteri."""

from datetime import date
from decimal import Decimal

import pytest

from dnevnik.db.models import CodStatus, InvoiceStatus, PostagePayer, Shipment
from dnevnik.services import ValidationError
from dnevnik.services.couriers import list_couriers
from dnevnik.services.finance import (
    DocumentInput,
    create_invoice,
    create_payout,
    delete_invoice,
    delete_payout,
    finance_history,
    invoice_candidates,
    invoice_items,
    invoice_to_input,
    list_invoices,
    list_payouts,
    payout_candidates,
    shipment_documents,
    update_invoice,
)
from dnevnik.services.shipments import (
    NOT_INVOICED_ANY,
    NOT_PAID_ANY,
    PRESET_VIEWS,
    ShipmentFilter,
    ShipmentInput,
    create_shipment,
    delete_shipments,
    list_rows,
    shipment_to_input,
    status_history,
    totals,
    update_shipment,
)


def _ship(session, company, courier, postage="300,00", cod="", payer=PostagePayer.SENDER, name="Petar"):
    return create_shipment(session, ShipmentInput(
        company_id=company.id, courier_id=courier.id, sent_date=date(2026, 12, 1), recipient_name=name,
        postage=postage, cod_amount=cod, postage_payer=payer,
    ))


@pytest.fixture
def bex(session):
    return next(c for c in list_couriers(session) if c.name == "BEX")


def _invoice(company, courier, items, number="F-1", when=date(2026, 12, 10)):
    return DocumentInput(company.id, courier.id, number, when, "", items)


def test_new_shipments_get_initial_statuses(session, two_companies, bex):
    a, _ = two_companies
    s1 = _ship(session, a, bex, postage="300", cod="1.000,00")
    s2 = _ship(session, a, bex, postage="250", payer=PostagePayer.RECIPIENT)
    s3 = _ship(session, a, bex, postage="0")
    assert (s1.invoice_status, s1.cod_status) == (InvoiceStatus.NOT_INVOICED.value, CodStatus.NOT_PAID.value)
    assert (s2.invoice_status, s2.cod_status) == (None, None)  # plaća primalac, nema otkupa
    assert s3.invoice_status is None


def test_invoice_full_and_partial(session, two_companies, bex):
    a, _ = two_companies
    s1 = _ship(session, a, bex, postage="300,00")
    s2 = _ship(session, a, bex, postage="500,00")
    items, company_id, courier_id = invoice_candidates(session, [s1.id, s2.id])
    assert (company_id, courier_id) == (a.id, bex.id)
    assert [i.amount for i in items] == [Decimal("300.00"), Decimal("500.00")]

    inv = create_invoice(session, _invoice(a, bex, [(s1.id, "300,00"), (s2.id, "200,00")]))
    assert s1.invoice_status == InvoiceStatus.INVOICED.value
    assert s2.invoice_status == InvoiceStatus.PARTIAL.value

    # Druga faktura pokriva ostatak; ponuđen je samo preostali iznos.
    with pytest.raises(ValidationError):
        invoice_candidates(session, [s1.id])  # već u potpunosti fakturisana
    items, *_ = invoice_candidates(session, [s2.id])
    assert items[0].amount == Decimal("300.00") and items[0].covered == Decimal("200.00")
    with pytest.raises(ValidationError):
        create_invoice(session, _invoice(a, bex, [(s2.id, "300,01")], number="F-2"))  # više od preostalog
    create_invoice(session, _invoice(a, bex, [(s2.id, "300,00")], number="F-2"))
    assert s2.invoice_status == InvoiceStatus.INVOICED.value

    rows = list_invoices(session, a.id)
    assert [(r.number, r.count, r.total) for r in rows] == [("F-2", 1, Decimal("300.00")),
                                                           ("F-1", 2, Decimal("500.00"))]

    # Brisanje fakture vraća status i upisuje istoriju.
    delete_invoice(session, inv.id)
    assert s1.invoice_status == InvoiceStatus.NOT_INVOICED.value
    assert s2.invoice_status == InvoiceStatus.PARTIAL.value
    kinds = [(h.kind, h.new_label, h.source) for h in status_history(session, s1.id)]
    assert ("Fakturisanje", "Nije fakturisano", "Faktura") in kinds
    assert ("Fakturisanje", "Fakturisano", "Faktura") in kinds
    assert any(e.field == "Faktura" and e.new_value == "obrisano" for e in finance_history(session, s1.id))


def test_invoice_validation(session, two_companies, bex, city_express):
    a, b = two_companies
    s1 = _ship(session, a, bex)
    s_other_company = _ship(session, b, bex)
    s_other_courier = _ship(session, a, city_express)
    s_recipient = _ship(session, a, bex, payer=PostagePayer.RECIPIENT)
    for ids in ([s1.id, s_other_company.id], [s1.id, s_other_courier.id], [s_recipient.id]):
        with pytest.raises(ValidationError):
            invoice_candidates(session, ids)
    with pytest.raises(ValidationError) as err:
        create_invoice(session, _invoice(a, bex, [(s1.id, "100")], number=""))
    assert "Broj fakture je obavezan." in err.value.errors
    with pytest.raises(ValidationError):
        create_invoice(session, _invoice(a, bex, [(s_other_company.id, "100")]))  # druga firma
    with pytest.raises(ValidationError):
        create_invoice(session, _invoice(a, bex, [(s1.id, "0")]))
    create_invoice(session, _invoice(a, bex, [(s1.id, "100")]))
    s2 = _ship(session, a, bex)
    with pytest.raises(ValidationError) as err:
        create_invoice(session, _invoice(a, bex, [(s2.id, "100")], number="f-1"))  # isti broj
    assert "već postoji" in err.value.errors[0]


def test_update_invoice_changes_items(session, two_companies, bex):
    a, _ = two_companies
    s1 = _ship(session, a, bex, postage="300")
    s2 = _ship(session, a, bex, postage="400")
    inv = create_invoice(session, _invoice(a, bex, [(s1.id, "300"), (s2.id, "400")]))
    data = invoice_to_input(session, inv.id)
    assert data.number == "F-1" and len(data.items) == 2
    items = invoice_items(session, inv.id)
    assert [i.amount for i in items] == [Decimal("300.00"), Decimal("400.00")]
    data.items = [(s1.id, "150")]
    data.number = "F-1a"
    update_invoice(session, inv.id, data)
    assert s1.invoice_status == InvoiceStatus.PARTIAL.value
    assert s2.invoice_status == InvoiceStatus.NOT_INVOICED.value
    assert [d.amount for d in shipment_documents(session, s1.id)] == [Decimal("150.00")]
    assert shipment_documents(session, s2.id) == []
    history = [(e.field, e.old_value, e.new_value) for e in finance_history(session, s1.id)]
    assert ("Faktura", "faktura F-1a od 10.12.2026.: 300,00 RSD", "faktura F-1a od 10.12.2026.: 150,00 RSD") in history


def test_cod_payouts_partial_and_full(session, two_companies, bex):
    a, _ = two_companies
    s1 = _ship(session, a, bex, cod="2.000,00")
    s2 = _ship(session, a, bex, cod="1.000,00")
    s_no_cod = _ship(session, a, bex)
    with pytest.raises(ValidationError):
        payout_candidates(session, [s_no_cod.id])
    items, *_ = payout_candidates(session, [s1.id, s2.id])
    assert [i.amount for i in items] == [Decimal("2000.00"), Decimal("1000.00")]
    p1 = create_payout(session, DocumentInput(a.id, bex.id, "izvod 15", date(2026, 12, 12), "",
                                              [(s1.id, "1.500,00"), (s2.id, "1.000,00")]))
    assert s1.cod_status == CodStatus.PARTIAL.value
    assert s2.cod_status == CodStatus.PAID.value
    create_payout(session, DocumentInput(a.id, bex.id, "", date(2026, 12, 20), "", [(s1.id, "500")]))
    assert s1.cod_status == CodStatus.PAID.value
    assert [r.count for r in list_payouts(session, a.id)] == [1, 2]
    delete_payout(session, p1.id)
    assert (s1.cod_status, s2.cod_status) == (CodStatus.PARTIAL.value, CodStatus.NOT_PAID.value)


def test_shipment_edit_respects_finance(session, two_companies, bex):
    a, _ = two_companies
    s = _ship(session, a, bex, postage="300", cod="1000")
    create_invoice(session, _invoice(a, bex, [(s.id, "300")]))
    create_payout(session, DocumentInput(a.id, bex.id, "", date(2026, 12, 12), "", [(s.id, "600")]))
    data = shipment_to_input(session, s.id)
    for change in ({"postage": "200"}, {"postage_payer": PostagePayer.RECIPIENT}, {"cod_amount": "500"}):
        bad = shipment_to_input(session, s.id)
        for k, v in change.items():
            setattr(bad, k, v)
        with pytest.raises(ValidationError):
            update_shipment(session, s.id, bad)
    # Povećanje poštarine: faktura više ne pokriva sve → delimično; istorija pamti izmenu iznosa.
    data.postage = "350"
    data.cod_amount = "600"
    update_shipment(session, s.id, data)
    assert s.invoice_status == InvoiceStatus.PARTIAL.value
    assert s.cod_status == CodStatus.PAID.value
    fields = {(e.field, e.old_value, e.new_value) for e in finance_history(session, s.id)}
    assert ("Poštarina", "300,00 RSD", "350,00 RSD") in fields
    assert ("Otkup", "1.000,00 RSD", "600,00 RSD") in fields
    sources = {h.source for h in status_history(session, s.id)}
    assert "Izmena pošiljke" in sources
    # Pošiljka na fakturi se ne može obrisati.
    with pytest.raises(ValidationError):
        delete_shipments(session, [s.id])
    assert not session.get(Shipment, s.id).is_deleted


def test_totals_and_filters(session, two_companies, bex):
    a, _ = two_companies
    s1 = _ship(session, a, bex, postage="300", cod="1000", name="Jedan")
    s2 = _ship(session, a, bex, postage="200", cod="500", name="Dva")
    _ship(session, a, bex, postage="150", payer=PostagePayer.RECIPIENT, name="Tri")
    create_invoice(session, _invoice(a, bex, [(s1.id, "300"), (s2.id, "50")]))
    create_payout(session, DocumentInput(a.id, bex.id, "", date(2026, 12, 12), "", [(s1.id, "1000")]))
    t = totals(session, ShipmentFilter(company_id=a.id))
    assert t.postage_sender == Decimal("500.00")
    assert t.postage_invoiced == Decimal("350.00") and t.postage_not_invoiced == Decimal("150.00")
    assert t.cod_total == Decimal("1500.00") and t.cod_paid == Decimal("1000.00")
    assert t.cod_unpaid == Decimal("500.00")
    assert t.postage_recipient == Decimal("150.00")

    def names(**kw):
        return sorted(r.recipient_name for r in list_rows(session, ShipmentFilter(company_id=a.id, **kw)))

    assert names(invoice=NOT_INVOICED_ANY) == ["Dva"]
    assert names(invoice=InvoiceStatus.INVOICED.value) == ["Jedan"]
    assert names(cod_paid=NOT_PAID_ANY) == ["Dva"]
    assert names(cod_paid=CodStatus.PAID.value) == ["Jedan"]
    presets = dict(PRESET_VIEWS)
    assert names(**presets["Nisu fakturisane"]) == ["Dva"]
    assert names(**presets["Otkupi nisu isplaćeni"]) == ["Dva"]
    row = next(r for r in list_rows(session, ShipmentFilter(company_id=a.id)) if r.recipient_name == "Dva")
    assert (row.invoice_status, row.cod_status) == (InvoiceStatus.PARTIAL.value, CodStatus.NOT_PAID.value)
