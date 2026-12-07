"""Predlozi za polje „Mesto“: zvanični spisak poštanskih brojeva i ranije upisana mesta."""

from datetime import date

from dnevnik.services.places import postal_codes, suggest_places
from dnevnik.services.recipients import RecipientInput, create_recipient
from dnevnik.services.shipments import ShipmentInput, create_shipment


def test_postal_list_from_post_office_list():
    codes = dict(postal_codes())
    assert len(codes) > 1300  # spisak pošta Pošte Srbije: 1.334 pošte
    assert codes["16000"] == "Leskovac" and codes["11000"] == "Beograd" and codes["21101"] == "Novi Sad"
    assert codes["22000"] == "Sremska Mitrovica"  # „Sr. Mitrovica“ punim nazivom
    assert all(len(c) == 5 and c.isdigit() and p and not p[-1].isdigit() for c, p in codes.items())


def test_suggest_by_code_and_name_without_diacritics(session):
    assert suggest_places(session, "160") == ["16000 Leskovac"]
    assert suggest_places(session, "lesk")[0] == "16000 Leskovac"
    assert suggest_places(session, "sabac")[0] == "15000 Šabac"  # bez kvačica
    assert suggest_places(session, "mitrov")[0] == "31251 Mitrovac"  # prvo mesta koja počinju ukucanim…
    assert "22000 Sremska Mitrovica" in suggest_places(session, "mitrov")  # …pa reč u sredini naziva
    assert len(suggest_places(session, "beograd")) == 8  # najviše 8 predloga
    assert suggest_places(session, "l") == []  # tek od 2 znaka
    assert suggest_places(session, "xyz") == []


def test_own_places_first_and_not_repeated(session, two_companies, city_express):
    a, _ = two_companies
    for name in ("A", "B"):
        create_shipment(session, ShipmentInput(a.id, city_express.id, date(2026, 12, 1), name, postage="100",
                                               city="21000 Novi Sad"))
    create_recipient(session, RecipientInput(name="Primalac", city="16000 Leskovac"))
    novi = suggest_places(session, "novi s")
    assert novi[0] == "21000 Novi Sad" and novi[1] == "21101 Novi Sad"  # broj grada iz ranijih unosa, pa spisak
    assert suggest_places(session, "16000") == ["16000 Leskovac"]  # isto mesto se ne ponavlja
    assert suggest_places(session, "21000") == ["21000 Novi Sad"]
    create_shipment(session, ShipmentInput(a.id, city_express.id, None, "C", postage="1", city="Selo bez broja"))
    assert suggest_places(session, "selo b") == ["Selo bez broja"]  # i mesto upisano bez broja
