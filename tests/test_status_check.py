"""FAZA 3a/3b: zvanične stranice za praćenje i provera statusa na zahtev (servisi)."""

from datetime import date

import pytest

from dnevnik.db.models import DeliveryStatus
from dnevnik.services import ValidationError
from dnevnik.services.couriers import CourierInput, courier_to_input, create_courier, list_couriers, update_courier
from dnevnik.services.shipments import ShipmentInput, create_shipment, delete_shipments, status_history
from dnevnik.services.status_check import apply_check, check_items


def _ship(session, company, courier, name, number):
    return create_shipment(session, ShipmentInput(
        company_id=company.id, courier_id=courier.id, sent_date=date(2026, 12, 5), recipient_name=name,
        recipient_phone="064 111 222", postage="350", tracking_number=number))


def test_migration_sets_official_tracking_pages(session):
    pages = {c.name: c.tracking_url for c in list_couriers(session, only_active=False)}
    assert pages["City Express"] == "https://www.cityexpress.rs/pracenje-posiljke"
    assert pages["BEX"] == "https://bexexpress.rs/pracenje-posiljke"
    assert pages["Post Express"] == "https://www.posta.rs/lat/alati/pracenje-posiljke.aspx"
    assert pages["D Express"] == "https://www.dexpress.rs/rs/pracenje-posiljaka"
    assert pages["AKS"] == "https://www.aks.rs/pracenje-posiljke/"
    assert pages["Ostalo"] is None


def test_tracking_url_is_validated_and_editable(session, city_express):
    for bad in ["www.kurir.rs", "https://kurir rs/x", "ftp://kurir.rs", "https://"]:
        with pytest.raises(ValidationError):
            create_courier(session, CourierInput(name=f"K {bad}", tracking_url=bad))
    c = create_courier(session, CourierInput(name="Novi kurir", tracking_url=" https://kurir.rs/pracenje "))
    assert c.tracking_url == "https://kurir.rs/pracenje"
    data = courier_to_input(city_express)
    data.tracking_url = ""
    assert update_courier(session, city_express.id, data).tracking_url is None


def test_check_items_order_numbers_and_problems(session, two_companies, city_express):
    a, _ = two_companies
    ostalo = next(c for c in list_couriers(session) if c.name == "Ostalo")
    s1 = _ship(session, a, city_express, "Ana", "68800112345678")
    s2 = _ship(session, a, ostalo, "Bojan", "X1")
    s3 = _ship(session, a, city_express, "Ceca", None)
    s4 = _ship(session, a, city_express, "Dejan", "68800287654321")
    delete_shipments(session, [s4.id])
    items = check_items(session, [s3.id, s1.id, s2.id, s4.id])
    assert [i.recipient_name for i in items] == ["Ceca", "Ana", "Bojan"]  # redom kao izbor, bez obrisane
    ceca, ana, bojan = items
    assert ana.tracking_number == "688 001/12345678" and ana.page_number == "12345678"
    assert ana.page_problem() is None
    assert "nema broj" in ceca.page_problem()
    assert "Ostalo" in bojan.page_problem() and "Kurirske službe" in bojan.page_problem()
    assert check_items(session, []) == []


def test_apply_check_records_history_with_source(session, two_companies, city_express):
    a, _ = two_companies
    s = _ship(session, a, city_express, "Ana", "68800112345678")
    assert apply_check(session, s.id, True, DeliveryStatus.DELIVERED) == 2
    assert apply_check(session, s.id, True, DeliveryStatus.DELIVERED) == 0  # isto stanje — bez upisa
    item = check_items(session, [s.id])[0]
    assert item.picked_up and item.delivery_status == DeliveryStatus.DELIVERED.value
    history = status_history(session, s.id)
    checked = [h for h in history if h.source == "Provera statusa kod kurira"]
    assert len(checked) == 2
    assert {h.new_label for h in checked} == {"Kurir preuzeo", "Isporučena"}


def test_page_number_city_express_without_prefix_others_whole():
    from dnevnik.services.status_check import CheckItem

    def item(courier, number, prefixes):
        return CheckItem(1, date(2026, 12, 6), "A", courier, number, "https://x", False, "u_toku", prefixes)

    city = ("688001", "688002", "688005")
    assert item("City Express", "688 005/12345678", city).page_number == "12345678"
    assert item("City Express", "688 005/12345678", city).page_prefix == "688005"
    assert item("City Express", "68800299998888", city).page_number == "99998888"
    assert item("City Express", "12345678", city).page_number == "12345678"  # bez poznatog početka: ceo broj
    assert item("Post Express", "PE123456789RS", ("PE",)).page_number == "PE123456789RS"  # ceo broj
    assert item("Post Express", "PE123456789RS", ("PE",)).page_prefix == ""
