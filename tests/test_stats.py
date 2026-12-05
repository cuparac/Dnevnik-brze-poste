"""FAZA 2b: statistika — zbirni pregled, raspodele i filteri za otvaranje liste."""

from datetime import date
from decimal import Decimal

import pytest

from dnevnik.db.models import DeliveryStatus, PostagePayer
from dnevnik.services.couriers import list_couriers
from dnevnik.services.finance import DocumentInput, create_invoice, create_payout
from dnevnik.services.shipments import (
    ShipmentFilter,
    ShipmentInput,
    create_shipment,
    list_rows,
    set_delivery_status,
    set_picked_up,
    totals,
)
from dnevnik.services.stats import apply, breakdown, summary, tiles


@pytest.fixture
def data(session, two_companies):
    a, b = two_companies
    couriers = {c.name: c for c in list_couriers(session)}
    bex, aks = couriers["BEX"], couriers["AKS"]

    def ship(company, courier, day, postage="300", cod="", payer=PostagePayer.SENDER):
        return create_shipment(session, ShipmentInput(company.id, courier.id, day, "P", postage=postage,
                                                      cod_amount=cod, postage_payer=payer))

    s1 = ship(a, bex, date(2026, 11, 3), "300", "1000")
    s2 = ship(a, bex, date(2026, 12, 1), "200")
    s3 = ship(a, aks, date(2026, 12, 15), "150", "500", PostagePayer.RECIPIENT)
    s4 = ship(b, bex, date(2025, 6, 1), "100", "700")
    set_delivery_status(session, [s1.id, s4.id], DeliveryStatus.DELIVERED)
    set_picked_up(session, [s1.id, s2.id, s4.id], True)
    create_invoice(session, DocumentInput(a.id, bex.id, "F1", date(2026, 12, 20), "", [(s1.id, "300"), (s2.id, "50")]))
    create_payout(session, DocumentInput(a.id, bex.id, "", date(2026, 12, 20), "", [(s1.id, "400")]))
    return a, b, bex, aks


def test_summary_and_tiles(session, data):
    a, *_ = data
    flt = ShipmentFilter(company_id=a.id)
    fig = summary(session, flt)
    assert (fig.count, fig.delivered, fig.not_delivered, fig.waiting_pickup) == (3, 1, 2, 1)
    assert fig.postage_sender == Decimal("500.00") and fig.postage_not_invoiced == Decimal("150.00")
    assert fig.cod_total == Decimal("1500.00") and fig.cod_paid == Decimal("400.00")
    assert fig.cod_unpaid == Decimal("1100.00")
    t = totals(session, flt)  # isti brojevi kao statusna traka
    assert (t.postage_sender, t.postage_not_invoiced, t.cod_unpaid) == (fig.postage_sender,
                                                                        fig.postage_not_invoiced, fig.cod_unpaid)
    by_key = {t.key: t for t in tiles(fig)}
    assert by_key["not_invoiced"].value == "150,00 RSD"
    # Klik na vrednost: lista prikazuje tačno te pošiljke.
    for key, expected in (("delivered", 1), ("not_delivered", 2), ("waiting", 1), ("not_invoiced", 1),
                          ("cod_unpaid", 2), ("cod", 2)):
        assert len(list_rows(session, apply(flt, by_key[key].filter))) == expected, key


def test_breakdowns(session, data):
    a, b, bex, aks = data
    flt = ShipmentFilter()
    by_courier = {r.label: r for r in breakdown(session, flt, "courier")}
    assert by_courier["BEX"].figures.count == 3 and by_courier["AKS"].figures.count == 1
    assert by_courier["BEX"].figures.cod_unpaid == Decimal("1300.00")  # obaveza kurira
    assert [r.label for r in breakdown(session, flt, "company")] == ["Firma A", "Firma B"]
    years = breakdown(session, flt, "year")
    assert [(r.label, r.figures.count) for r in years] == [("2025", 1), ("2026", 3)]
    months = breakdown(session, ShipmentFilter(year=2026), "month")
    assert [(r.label, r.figures.count) for r in months] == [("novembar 2026.", 1), ("decembar 2026.", 2)]
    dec = months[1]
    assert dec.filter["date_from"] == date(2026, 12, 1) and dec.filter["date_to"] == date(2026, 12, 31)
    assert len(list_rows(session, apply(ShipmentFilter(year=2026), dec.filter))) == 2
    inv = {r.label: r for r in breakdown(session, flt, "invoice")}
    assert inv["Fakturisano"].figures.count == 1 and inv["Delimično fakturisano"].figures.count == 1
    assert inv["Ne odnosi se (plaća primalac / bez iznosa)"].filter is None
    cod = {r.label: r.figures.count for r in breakdown(session, flt, "cod")}
    assert cod == {"Nije isplaćen": 2, "Delimično isplaćen": 1, "Bez otkupa": 1}
    pick = [(r.label, r.figures.count) for r in breakdown(session, flt, "pickup")]
    assert pick == [("Čeka kurira", 1), ("Kurir preuzeo", 3)]
    dl = [(r.label, r.figures.count) for r in breakdown(session, flt, "delivery")]
    assert dl == [("U transportu", 2), ("Isporučena", 2)]
    # Svaki red sa filterom prikazuje onoliko pošiljaka koliko piše u redu.
    for grouping in ("courier", "company", "year", "delivery", "pickup", "invoice", "cod"):
        for r in breakdown(session, flt, grouping):
            if r.filter is not None:
                assert len(list_rows(session, apply(flt, r.filter))) == r.figures.count, (grouping, r.label)


def test_empty_database(session):
    fig = summary(session, ShipmentFilter())
    assert fig.count == 0 and fig.cod_unpaid == Decimal("0.00")
    assert breakdown(session, ShipmentFilter(), "courier") == []
