import time
from datetime import date, datetime
from decimal import Decimal

import pytest

from dnevnik.db.models import PostagePayer, Shipment
from dnevnik.services import ValidationError
from dnevnik.services.companies import CompanyInput, create_company
from dnevnik.services.shipments import (
    ShipmentFilter,
    ShipmentInput,
    create_shipment,
    list_rows,
    totals,
    years_with_data,
)


def _new(session, company, courier, sent, name="Primalac", postage="300", cod="", payer=PostagePayer.SENDER,
         phone="", article="", tracking=""):
    return create_shipment(
        session,
        ShipmentInput(company_id=company.id, courier_id=courier.id, sent_date=sent, recipient_name=name,
                      recipient_phone=phone, article=article, postage_payer=payer, postage=postage,
                      cod_amount=cod, tracking_number=tracking),
    )


def test_create_shipment_requires_company_and_fields(session, city_express, today):
    with pytest.raises(ValidationError) as err:
        create_shipment(session, ShipmentInput(company_id=None, courier_id=None, sent_date=None, recipient_name=""))
    msgs = err.value.errors
    assert "Firma pošiljalac je obavezna." in msgs
    assert "Kurirska služba je obavezna." in msgs
    assert not any("Datum slanja" in m for m in msgs)  # datum slanja nije obavezan (upisuje se kad kurir preuzme)
    assert "Primalac je obavezan." in msgs


def test_sender_must_enter_postage_recipient_need_not(session, two_companies, city_express, today):
    a, _ = two_companies
    with pytest.raises(ValidationError):
        _new(session, a, city_express, today, postage="")
    s = _new(session, a, city_express, today, postage="", payer=PostagePayer.RECIPIENT)
    assert s.postage is None


def test_no_cod_means_zero(session, two_companies, city_express, today):
    a, _ = two_companies
    s = _new(session, a, city_express, today, cod="")
    assert s.cod_amount == Decimal("0.00")


def test_negative_amount_rejected(session, two_companies, city_express, today):
    a, _ = two_companies
    with pytest.raises(ValidationError):
        _new(session, a, city_express, today, postage="-5")


def test_archived_company_rejected(session, two_companies, city_express, today):
    a, _ = two_companies
    a.is_archived = True
    session.commit()
    with pytest.raises(ValidationError):
        _new(session, a, city_express, today)


def test_filter_by_company_and_all_companies(session, two_companies, city_express, today):
    a, b = two_companies
    _new(session, a, city_express, today, name="A1")
    _new(session, a, city_express, today, name="A2")
    _new(session, b, city_express, today, name="B1")
    assert {r.recipient_name for r in list_rows(session, ShipmentFilter(company_id=a.id))} == {"A1", "A2"}
    assert {r.recipient_name for r in list_rows(session, ShipmentFilter(company_id=b.id))} == {"B1"}
    assert len(list_rows(session, ShipmentFilter())) == 3


def test_filter_by_year_and_search(session, two_companies, city_express):
    a, _ = two_companies
    _new(session, a, city_express, date(2025, 12, 31), name="Stari", tracking="688 001/11111111")
    _new(session, a, city_express, date(2026, 1, 1), name="Novi", phone="0641234567")
    assert [r.recipient_name for r in list_rows(session, ShipmentFilter(year=2025))] == ["Stari"]
    assert [r.recipient_name for r in list_rows(session, ShipmentFilter(year=2026))] == ["Novi"]
    assert [r.recipient_name for r in list_rows(session, ShipmentFilter(search="11111111"))] == ["Stari"]
    assert [r.recipient_name for r in list_rows(session, ShipmentFilter(search="064123"))] == ["Novi"]
    assert years_with_data(session) == [2025, 2026]


def test_sort_by_money_column_is_numeric(session, two_companies, city_express, today):
    a, _ = two_companies
    for amount in ["900", "1.000", "50"]:
        _new(session, a, city_express, today, postage=amount)
    values = [r.postage for r in list_rows(session, ShipmentFilter(), sort_key="postage", descending=False)]
    assert values == [Decimal("50.00"), Decimal("900.00"), Decimal("1000.00")]


def test_totals_keep_postage_and_cod_separate(session, two_companies, city_express, today):
    a, b = two_companies
    _new(session, a, city_express, today, postage="300,50", cod="1000")
    _new(session, a, city_express, today, postage="200", cod="", payer=PostagePayer.RECIPIENT)
    _new(session, b, city_express, today, postage="100", cod="50,25")
    t_all = totals(session, ShipmentFilter())
    assert t_all.count == 3
    assert t_all.postage_sender == Decimal("400.50")  # samo poštarina koju plaća pošiljalac
    assert t_all.cod_total == Decimal("1050.25")
    t_a = totals(session, ShipmentFilter(company_id=a.id))
    assert (t_a.count, t_a.postage_sender, t_a.cod_total) == (2, Decimal("300.50"), Decimal("1000.00"))


def test_50000_shipments_performance(db, session, two_companies, city_express):
    """Opterećenje: 50.000 zapisa (test podaci postoje samo u testu)."""
    a, b = two_companies
    rows = [
        {
            "company_id": a.id if i % 2 else b.id, "courier_id": city_express.id,
            "created_at": datetime(2026, 1, 1), "sent_date": date(2024 + i % 3, 1 + i % 12, 1 + i % 28),
            "recipient_name": f"Primalac {i}", "recipient_phone": f"06{i:08d}", "article": "Artikal",
            "postage_payer": "posiljalac", "postage": Decimal("350.00"), "cod_amount": Decimal("1000.00"),
            "tracking_number": f"688 001/{i:08d}", "picked_up": False, "delivery_status": "u_transportu",
            "is_deleted": False,
        }
        for i in range(50_000)
    ]
    t0 = time.perf_counter()
    session.execute(Shipment.__table__.insert(), rows)
    session.commit()
    insert_s = time.perf_counter() - t0

    t0 = time.perf_counter()
    all_rows = list_rows(session, ShipmentFilter())
    load_all_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    filtered = list_rows(session, ShipmentFilter(company_id=a.id, year=2025))
    t = totals(session, ShipmentFilter())
    filter_s = time.perf_counter() - t0
    search = list_rows(session, ShipmentFilter(search="00012345"))

    print(f"\n50k: upis {insert_s:.2f}s, učitavanje svih {load_all_s:.2f}s, filter+zbir {filter_s:.2f}s")
    assert len(all_rows) == 50_000
    assert 0 < len(filtered) < 50_000
    assert t.count == 50_000 and t.postage_sender == Decimal("17500000.00")
    assert [r.recipient_name for r in search] == ["Primalac 12345"]
    assert load_all_s < 10, "učitavanje 50.000 redova traje predugo"


def test_city_express_has_tracking_prefixes(city_express, session):
    from dnevnik.services.couriers import list_couriers

    assert city_express.prefixes == ["688001", "688002", "688005"]
    others = {c.name: c.prefixes for c in list_couriers(session) if c.name != "City Express"}
    assert others == {"BEX": [], "D Express": [], "AKS": [], "Post Express": ["PE"], "X Express": [], "GLS": [],
                      "M-ONE": [], "DHL Express": [],
                      "Speedy Express": [], "Pakster": [], "Ostalo": []}


@pytest.mark.parametrize(
    "number, stored",
    [
        ("68800112345678", "688 001/12345678"),
        ("688 002 12345678", "688 002/12345678"),
        ("688005/12345678", "688 005/12345678"),
        ("688 005/12345678", "688 005/12345678"),
    ],
)
def test_city_express_number_is_formatted(session, two_companies, city_express, today, number, stored):
    s = _new(session, two_companies[0], city_express, today, tracking=number)
    assert s.tracking_number == stored


def test_city_express_rejects_other_prefix(session, two_companies, city_express, today):
    with pytest.raises(ValidationError) as err:
        _new(session, two_companies[0], city_express, today, tracking="68800312345678")
    assert "Broj pošiljke za City Express mora počinjati sa 688001, 688002 ili 688005." in err.value.errors


@pytest.mark.parametrize("number", ["123456", "6880011234567", "688001123456789", "688001/1234567A"])
def test_city_express_rejects_wrong_length(session, two_companies, city_express, today, number):
    with pytest.raises(ValidationError) as err:
        _new(session, two_companies[0], city_express, today, tracking=number)
    assert err.value.errors == ["Broj pošiljke za City Express mora imati 14 cifara (oblik ### ###/########, # je cifra)."]


def test_other_courier_has_no_prefix_rule_and_empty_number_is_allowed(session, two_companies, city_express, today):
    from dnevnik.services.couriers import list_couriers

    bex = next(c for c in list_couriers(session) if c.name == "BEX")
    assert _new(session, two_companies[0], bex, today, tracking="123 ABC").tracking_number == "123ABC"
    assert _new(session, two_companies[0], city_express, today, tracking="").tracking_number is None


def test_search_finds_tracking_number_typed_with_spaces(session, two_companies, city_express, today):
    _new(session, two_companies[0], city_express, today, tracking="68800577788899")
    for text in ("688 005 777", "688005/7778", "6880057778", "005/777"):
        assert len(list_rows(session, ShipmentFilter(search=text))) == 1, text


def test_search_ignores_serbian_diacritics(session, two_companies, city_express, today):
    from dnevnik.services.recipients import search_recipients

    _new(session, two_companies[0], city_express, today, name="Đorđe Šćekić", article="Čaše i žice")
    _new(session, two_companies[0], city_express, today, name="Sava Savić")
    for text in ("scekic", "ŠĆEKIĆ", "Scekić", "dorde", "Djordje", "djordje sc", "case", "zice", "ČAŠE"):
        assert [r.recipient_name for r in list_rows(session, ShipmentFilter(search=text))] == ["Đorđe Šćekić"], text
    assert len(list_rows(session, ShipmentFilter(search="savic"))) == 1
    assert len(list_rows(session, ShipmentFilter(search="s"))) == 2  # „s“ nalazi i „š“
    assert [r.name for r in search_recipients(session, "djordje")] == ["Đorđe Šćekić"]
    assert [r.name for r in search_recipients(session, "sava")] == ["Sava Savić"]


# --- datum slanja = datum kada je kurir preuzeo (odluka vlasnika 2026-12-07) ------------
def test_sent_date_empty_until_courier_picks_up(session, two_companies, city_express):
    from dnevnik.services.shipments import set_picked_up, shipment_to_input, update_shipment
    from dnevnik.services.status_check import apply_check
    from dnevnik.db.models import DeliveryStatus

    a, _ = two_companies
    s = _new(session, a, city_express, None)
    assert s.sent_date is None and s.created_at is not None  # datum unosa postoji
    set_picked_up(session, [s.id], True)  # Promeni status / desni klik
    assert s.sent_date == date.today()
    set_picked_up(session, [s.id], False)  # poništeno: datum se briše
    assert s.sent_date is None
    apply_check(session, s.id, True, DeliveryStatus.IN_TRANSIT)  # provera statusa kod kurira
    assert s.sent_date == date.today()

    data = shipment_to_input(session, s.id)  # ručna izmena datuma u prozoru pošiljke ostaje
    data.sent_date = date(2026, 12, 1)
    update_shipment(session, s.id, data)
    assert s.sent_date == date(2026, 12, 1)
    set_picked_up(session, [s.id], True)  # već preuzeta: datum se ne menja
    assert s.sent_date == date(2026, 12, 1)

    s2 = create_shipment(session, ShipmentInput(a.id, city_express.id, None, "P", postage="100", picked_up=True))
    assert s2.sent_date == date.today()  # „Kurir preuzeo“ pri unosu, bez datuma: današnji


def test_old_dates_kept_and_filters_use_entry_date_when_empty(session, two_companies, city_express):
    from dnevnik.services.stats import breakdown

    a, _ = two_companies
    old = _new(session, a, city_express, date(2025, 3, 1))  # stara pošiljka, nije preuzeta: datum ostaje
    new = _new(session, a, city_express, None)
    new.created_at = datetime(2026, 11, 20, 9, 30)
    session.commit()
    assert old.sent_date == date(2025, 3, 1)

    def ids(**kw):
        return sorted(r.id for r in list_rows(session, ShipmentFilter(**kw)))

    assert ids(date_from=date(2026, 11, 1), date_to=date(2026, 11, 30)) == [new.id]  # po datumu unosa
    assert ids(year=2025) == [old.id]
    assert years_with_data(session) == [2025, 2026]
    labels = [r.label for r in breakdown(session, ShipmentFilter(), "month")]
    assert labels == ["mart 2025.", "novembar 2026."]
    rows = list_rows(session, ShipmentFilter(), "sent_date", False)
    assert [r.id for r in rows] == [old.id, new.id] and rows[1].sent_date is None


def test_company_pib_saved_with_recipient_and_matched(session, two_companies, city_express):
    """PIB pravnog lica iz pošiljke ide u bazu primalaca; ista firma po imenu i PIB-u je isti primalac."""
    from dnevnik.db.models import Recipient, RecipientKind
    from dnevnik.services.shipments import shipment_to_input

    a, _b = two_companies
    data = ShipmentInput(a.id, city_express.id, None, "Kupac d.o.o.", postage="300",
                         recipient_kind=RecipientKind.COMPANY, recipient_pib="101234567")
    first = create_shipment(session, data)
    second = create_shipment(session, ShipmentInput(a.id, city_express.id, None, "Kupac d.o.o.", postage="300",
                                                    recipient_kind=RecipientKind.COMPANY,
                                                    recipient_pib="101234567"))
    assert first.recipient_id == second.recipient_id
    assert session.get(Recipient, first.recipient_id).pib == "101234567"
    assert shipment_to_input(session, first.id).recipient_pib == "101234567"
    # Fizičko lice: PIB se ne upisuje
    person = create_shipment(session, ShipmentInput(a.id, city_express.id, None, "Pera", postage="300",
                                                    recipient_pib="101234567"))
    assert session.get(Recipient, person.recipient_id).pib is None
