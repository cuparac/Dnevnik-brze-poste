"""FAZA 1: firme, primaoci, kurirske službe i formati brojeva, izmena/kopiranje/brisanje, statusi, filteri."""

from datetime import date

import pytest

from dnevnik.db.models import DeliveryStatus, PostagePayer, Recipient, RecipientKind, Shipment
from dnevnik.services import ValidationError
from dnevnik.services.companies import (
    CompanyInput,
    company_to_input,
    list_companies,
    set_company_archived,
    update_company,
)
from dnevnik.services.couriers import CourierInput, create_courier, list_couriers, update_courier
from dnevnik.services.recipients import (
    RecipientInput,
    create_recipient,
    recipient_addresses,
    search_recipients,
    update_recipient,
)
from dnevnik.services.settings import get_setting, set_setting
from dnevnik.services.shipments import (
    NOT_DELIVERED,
    ShipmentFilter,
    ShipmentInput,
    copy_input,
    create_shipment,
    delete_shipments,
    list_rows,
    set_delivery_status,
    set_picked_up,
    shipment_to_input,
    status_history,
    totals,
    update_shipment,
)


def _input(company, courier, **kw):
    base = dict(company_id=company.id, courier_id=courier.id, sent_date=date(2026, 12, 5),
                recipient_name="Petar Petrović", recipient_phone="064 111 222", postage="350")
    base.update(kw)
    return ShipmentInput(**base)


@pytest.fixture
def bex(session):
    return next(c for c in list_couriers(session) if c.name == "BEX")


# --- firme -------------------------------------------------------------------
def test_update_and_archive_company(session, two_companies, city_express):
    a, b = two_companies
    data = company_to_input(a)
    data.city = "Novi Sad"
    data.pib = "12345"
    with pytest.raises(ValidationError):
        update_company(session, a.id, data)
    data.pib = "987654321"
    assert update_company(session, a.id, data).city == "Novi Sad"

    create_shipment(session, _input(a, city_express))
    set_company_archived(session, a.id, True)
    assert [c.name for c in list_companies(session)] == ["Firma B"]
    assert [c.name for c in list_companies(session, include_archived=True)] == ["Firma B", "Firma A"]
    # Pošiljke arhivirane firme ostaju u evidenciji i mogu se menjati, ali nove se ne mogu praviti.
    assert len(list_rows(session, ShipmentFilter(company_id=a.id))) == 1
    with pytest.raises(ValidationError):
        create_shipment(session, _input(a, city_express))
    sid = list_rows(session, ShipmentFilter(company_id=a.id))[0].id
    update_shipment(session, sid, _input(a, city_express, article="Izmena"))
    set_company_archived(session, a.id, False)
    assert len(list_companies(session)) == 2


# --- primaoci ----------------------------------------------------------------
def test_new_recipient_is_saved_automatically_and_reused(session, two_companies, city_express):
    a, _ = two_companies
    s1 = create_shipment(session, _input(a, city_express, address="Glavna 1", city="Šabac"))
    s2 = create_shipment(session, _input(a, city_express, recipient_phone="064/111-222"))
    assert s1.recipient_id is not None and s1.recipient_id == s2.recipient_id
    r = session.get(Recipient, s1.recipient_id)
    assert (r.name, r.phone, r.address, r.city) == ("Petar Petrović", "064 111 222", "Glavna 1", "Šabac")


def test_same_name_different_phone_is_not_merged(session, two_companies, city_express):
    a, _ = two_companies
    s1 = create_shipment(session, _input(a, city_express))
    s2 = create_shipment(session, _input(a, city_express, recipient_phone="065 999 888"))
    s3 = create_shipment(session, _input(a, city_express, recipient_phone=""))
    assert len({s1.recipient_id, s2.recipient_id, s3.recipient_id}) == 3


def test_chosen_recipient_gets_second_phone_and_addresses(session, two_companies, city_express):
    a, _ = two_companies
    r = create_recipient(session, RecipientInput(name="Firma Kupac", kind=RecipientKind.COMPANY,
                                                 pib="111222333", phone="011 123 456"))
    create_shipment(session, _input(a, city_express, recipient_id=r.id, recipient_name="Firma Kupac",
                                    recipient_phone="063 555 666", address="Magacin 2", city="Beograd"))
    create_shipment(session, _input(a, city_express, recipient_id=r.id, recipient_name="Firma Kupac",
                                    recipient_phone="011 123 456", address="Kancelarija 5", city="Beograd"))
    session.refresh(r)
    assert r.phone2 == "063 555 666"
    assert r.address == "Magacin 2"  # prazna glavna adresa dopunjena prvom poznatom
    assert recipient_addresses(session, r.id) == [("Magacin 2", "Beograd"), ("Kancelarija 5", "Beograd")]
    assert len(list_rows(session, ShipmentFilter(recipient_id=r.id))) == 2


def test_recipient_suggestions_by_name_phone_pib(session):
    create_recipient(session, RecipientInput(name="Marko Marković", phone="064 123 4567"))
    create_recipient(session, RecipientInput(name="Ana Marković", phone2="011/222-333"))
    create_recipient(session, RecipientInput(name="Doo Primer", kind=RecipientKind.COMPANY, pib="100200300"))
    assert [r.name for r in search_recipients(session, "mark")] == ["Marko Marković", "Ana Marković"]
    assert [r.name for r in search_recipients(session, "Ana")] == ["Ana Marković"]
    assert [r.name for r in search_recipients(session, "0641234")] == ["Marko Marković"]
    assert [r.name for r in search_recipients(session, "222 333")] == ["Ana Marković"]
    assert [r.name for r in search_recipients(session, "100200")] == ["Doo Primer"]


def test_update_recipient_validation(session):
    r = create_recipient(session, RecipientInput(name="X"))
    with pytest.raises(ValidationError) as err:
        update_recipient(session, r.id, RecipientInput(name="", pib="12"))
    assert len(err.value.errors) == 2
    assert update_recipient(session, r.id, RecipientInput(name="Y", city="Niš")).city == "Niš"


# --- kurirske službe ---------------------------------------------------------
def test_courier_management_and_rules(session, two_companies):
    a, _ = two_companies
    c = create_courier(session, CourierInput(name="Novi Kurir", min_length="5", max_length="8", digits_only=True))
    with pytest.raises(ValidationError):
        create_courier(session, CourierInput(name="novi kurir"))  # isti naziv
    for bad in ("1234", "123456789", "12A45"):
        with pytest.raises(ValidationError):
            create_shipment(session, _input(a, c, tracking_number=bad))
    assert create_shipment(session, _input(a, c, tracking_number="12 345")).tracking_number == "12345"

    update_courier(session, c.id, CourierInput(name="Novi Kurir", prefixes="77", number_format="##-####"))
    assert create_shipment(session, _input(a, c, tracking_number="771234")).tracking_number == "77-1234"
    with pytest.raises(ValidationError):
        create_shipment(session, _input(a, c, tracking_number="881234"))

    update_courier(session, c.id, CourierInput(name="Novi Kurir", is_active=False))
    assert "Novi Kurir" not in [x.name for x in list_couriers(session)]


@pytest.mark.parametrize(
    "data",
    [
        CourierInput(name=""),
        CourierInput(name="K", number_format="abc"),
        CourierInput(name="K", number_format="###", prefixes="12345"),
        CourierInput(name="K", min_length="9", max_length="3"),
        CourierInput(name="K", min_length="-1"),
    ],
)
def test_courier_validation(session, data):
    with pytest.raises(ValidationError):
        create_courier(session, data)


def test_city_express_rules_editable(session, city_express):
    assert city_express.number_format == "### ###/########"
    assert city_express.prefixes == ["688001", "688002", "688005"]


# --- izmena, kopiranje, brisanje ---------------------------------------------
def test_edit_copy_delete(session, two_companies, city_express, bex):
    a, b = two_companies
    s = create_shipment(session, _input(a, city_express, tracking_number="68800112345678", cod_amount="1.500,00",
                                        address="Ulica 1", city="Šabac", note="Lomljivo"))
    data = shipment_to_input(session, s.id)
    assert (data.tracking_number, data.cod_amount, data.note) == ("688 001/12345678", "1.500,00", "Lomljivo")
    data.company_id, data.courier_id, data.tracking_number, data.article = b.id, bex.id, "BX99", "Novi artikal"
    update_shipment(session, s.id, data)
    session.refresh(s)
    assert (s.company_id, s.courier_id, s.tracking_number, s.article) == (b.id, bex.id, "BX99", "Novi artikal")
    assert s.updated_at is not None

    copy = copy_input(session, s.id)  # kopija nema datum slanja (upisuje se kad kurir preuzme)
    assert (copy.sent_date, copy.tracking_number, copy.recipient_name, copy.address) == (
        None, "", "Petar Petrović", "Ulica 1")
    s2 = create_shipment(session, copy)
    assert s2.id != s.id and s2.recipient_id == s.recipient_id

    assert delete_shipments(session, [s.id]) == 1
    assert [r.id for r in list_rows(session, ShipmentFilter())] == [s2.id]
    assert session.get(Shipment, s.id).is_deleted  # zapis ostaje, samo je označen
    with pytest.raises(ValidationError):
        update_shipment(session, s.id, data)


# --- statusi i istorija ------------------------------------------------------
def test_status_changes_are_recorded(session, two_companies, city_express):
    a, _ = two_companies
    s1 = create_shipment(session, _input(a, city_express))
    s2 = create_shipment(session, _input(a, city_express))
    assert set_picked_up(session, [s1.id, s2.id], True) == 2
    assert set_picked_up(session, [s1.id], True) == 0  # bez promene: nema novog zapisa
    assert set_delivery_status(session, [s1.id], DeliveryStatus.DELIVERED) == 1
    data = shipment_to_input(session, s1.id)
    data.delivery_status = DeliveryStatus.RETURNED
    update_shipment(session, s1.id, data)

    history = status_history(session, s1.id)
    assert [(h.kind, h.old_label, h.new_label, h.source) for h in history] == [
        ("Isporuka", "Isporučena", "Vraćena", "Ručno"),
        ("Isporuka", "U transportu", "Isporučena", "Ručno"),
        ("Preuzimanje", "Čeka kurira", "Kurir preuzeo", "Ručno"),
    ]
    assert len(status_history(session, s2.id)) == 1


# --- filteri -----------------------------------------------------------------
def test_combined_filters(session, two_companies, city_express, bex):
    a, b = two_companies
    s1 = create_shipment(session, _input(a, city_express, sent_date=date(2026, 1, 10), cod_amount="1000",
                                         picked_up=True))
    s2 = create_shipment(session, _input(a, bex, sent_date=date(2026, 2, 10)))
    s3 = create_shipment(session, _input(b, bex, sent_date=date(2026, 3, 10), postage_payer=PostagePayer.RECIPIENT,
                                         postage="", recipient_name="Jovan", recipient_phone="063 000 000",
                                         address="Bulevar 7", city="Niš", picked_up=True))
    set_delivery_status(session, [s1.id], DeliveryStatus.DELIVERED)
    set_delivery_status(session, [s3.id], DeliveryStatus.PROBLEM)

    def ids(**kw):
        return sorted(r.id for r in list_rows(session, ShipmentFilter(**kw)))

    assert ids(date_from=date(2026, 2, 1)) == [s2.id, s3.id]
    assert ids(date_from=date(2026, 2, 1), date_to=date(2026, 2, 28)) == [s2.id]
    assert ids(courier_id=bex.id) == [s2.id, s3.id]
    assert ids(courier_id=bex.id, company_id=a.id) == [s2.id]
    assert ids(picked_up=False) == [s2.id]
    assert ids(picked_up=True) == [s1.id, s3.id]
    assert ids(delivery=DeliveryStatus.DELIVERED.value) == [s1.id]
    assert ids(delivery=NOT_DELIVERED) == [s2.id, s3.id]
    assert ids(postage_payer=PostagePayer.RECIPIENT.value) == [s3.id]
    assert ids(with_cod=True) == [s1.id]
    assert ids(with_cod=False) == [s2.id, s3.id]
    assert ids(search="niš") == [s3.id]
    assert ids(search="bulevar") == [s3.id]
    assert ids(search="NIŠ") == [s3.id]  # velika/mala slova i za č ć š ž đ
    assert ids(search="064111") == [s1.id, s2.id]
    assert totals(session, ShipmentFilter(courier_id=bex.id)).count == 2


def test_settings_are_saved(session):
    assert get_setting(session, "active_company") is None
    set_setting(session, "active_company", "3")
    set_setting(session, "active_company", "4")
    assert get_setting(session, "active_company") == "4"
    assert get_setting(session, "nepostojeci", "x") == "x"


# --- primer broja i oblici brojeva drugih kurira ------------------------------------
def test_courier_examples_from_migration(session):
    by_name = {c.name: c for c in list_couriers(session, only_active=False)}
    assert by_name["City Express"].example == "688 001/12345678"
    assert by_name["BEX"].example == "206897445"
    assert by_name["Post Express"].example == "PE123456789RS"
    assert by_name["Post Express"].prefixes == ["PE"]
    # D Express: primer sa zvanične stranice za praćenje (migracija 0007), bez pravila
    assert by_name["D Express"].example == "CE0000172147" and by_name["D Express"].prefixes == []
    assert by_name["AKS"].example is None and by_name["AKS"].prefixes == []


def test_post_express_number_must_start_with_pe(session, two_companies):
    a, _ = two_companies
    pe = next(c for c in list_couriers(session) if c.name == "Post Express")
    assert create_shipment(session, _input(a, pe, tracking_number="pe 123456789 rs")).tracking_number == "PE123456789RS"
    with pytest.raises(ValidationError) as err:
        create_shipment(session, _input(a, pe, tracking_number="RR123456789RS"))
    assert "PE" in " ".join(err.value.errors)


def test_courier_example_is_checked_and_formatted(session):
    c = create_courier(session, CourierInput(name="Primer K", prefixes="55", number_format="##-######",
                                             example="55123456"))
    assert c.example == "55-123456"
    with pytest.raises(ValidationError) as err:
        create_courier(session, CourierInput(name="Primer L", prefixes="55", number_format="##-######",
                                             example="66123456"))
    assert "Primer broja ne odgovara pravilima" in " ".join(err.value.errors)
    update_courier(session, c.id, CourierInput(name="Primer K", example=""))
    assert c.example is None
