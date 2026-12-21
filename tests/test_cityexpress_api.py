"""1.2.5: provera statusa preko API-ja City Express-a (bez mreže: odgovori su izmišljeni, u obliku pravih)."""

import io
import json
import urllib.error

import pytest

from dnevnik.db.models import DeliveryStatus
from dnevnik.services import cityexpress_api as ce

KEY = "testkljuc0123456789abcdef"


def _events(*ids):
    return [{"TimeOfScan": f"2026-12-2{i}T10:00:00", "StatusID": sid, "StatusName": f"S{sid}",
             "StatusDescription": f"Opis {sid}", "StatusDescriptionEN": f"Text {sid}"}
            for i, sid in enumerate(ids)]


def _body(events, full="6880011234567816", canceled=False):
    return {"data": {"ShipmentID": 1, "CargoID": 12345678, "FullCargoID": full, "IsCanceled": canceled,
                     "Cosignee": {"Name": "Ne sme da se koristi"}, "Events": events}, "status": 0}


class Opener:
    def __init__(self, body=None, error_code=None, http_status=400, exc=None):
        self.body, self.error_code, self.http_status, self.exc = body, error_code, http_status, exc
        self.urls = []

    def __call__(self, request, timeout):
        self.urls.append(request.full_url)
        if self.exc:
            raise self.exc
        if self.error_code is not None:
            payload = json.dumps({"status": 1, "error": {"code": self.error_code, "message": "x"}}).encode()
            raise urllib.error.HTTPError(request.full_url, self.http_status, "Bad Request", {}, io.BytesIO(payload))
        return io.BytesIO(json.dumps(self.body).encode())


def test_cargo_id_from_number():
    assert ce.cargo_id("688 001/12345678") == "12345678"
    assert ce.cargo_id("6880051234567816") == "12345678"  # sa dve kontrolne cifre
    for bad in (None, "", "12345678", "688 001/1234567", "PE123456789RS", "689 001/12345678"):
        assert ce.cargo_id(bad) is None
    assert ce.number_problem("12345678") and ce.number_problem("688 001/12345678") is None


@pytest.mark.parametrize("ids, picked, delivery", [
    ((8, 10), False, DeliveryStatus.IN_TRANSIT),                 # samo uneti podaci
    ((8, 44, 20, 30), True, DeliveryStatus.IN_TRANSIT),          # preuzeta, na dostavi
    ((8, 44, 30, 40, 41), True, DeliveryStatus.DELIVERED),       # isporučena, pa potvrđena gotovina
    ((8, 44, 130), True, DeliveryStatus.PROBLEM),                # primalac odsutan
    ((8, 44, 130, 30), True, DeliveryStatus.IN_TRANSIT),         # posle problema ponovo na dostavi
    ((8, 44, 100, 260, 134), True, DeliveryStatus.RETURNED),     # odbijena, vraćena pošiljaocu
    ((8, 300), False, DeliveryStatus.PROBLEM),                   # otkazana
    ((8, 44, 71), True, DeliveryStatus.IN_TRANSIT),              # u ParcelShop-u, čeka primaoca
])
def test_status_mapping(ids, picked, delivery):
    result = ce.check(KEY, "688 001/12345678", opener=Opener(_body(_events(*ids))))
    assert (result.picked_up, result.delivery) == (picked, delivery)
    assert result.summary().startswith(f"City Express: Opis {ids[-1]} (2")


def test_events_are_sorted_by_time_and_canceled_flag():
    events = _events(8, 44)
    events[0]["TimeOfScan"], events[1]["TimeOfScan"] = "2026-12-21T15:00:00", "2026-12-21T13:00:00"
    result = ce.check(KEY, "688 001/12345678", opener=Opener(_body(events, canceled=True)))
    assert [e.status_id for e in result.events] == [44, 8]
    assert result.delivery == DeliveryStatus.PROBLEM and "otkazana" in result.summary()
    empty = ce.check(KEY, "688 001/12345678", opener=Opener(_body([])))
    assert empty.last is None and "nema nijedan status" in empty.summary()


def test_request_uses_cargo_id_and_key():
    opener = Opener(_body(_events(8)))
    ce.check(f" {KEY} ", "688 001/12345678", opener=opener)
    assert opener.urls == [f"https://api.cityexpress.rs/shipmentbycargoid?apikey={KEY}&cargoid=12345678"]


def test_other_number_is_rejected():
    with pytest.raises(ce.CityExpressError, match="drugim brojem"):
        ce.check(KEY, "688 002/12345678", opener=Opener(_body(_events(8), full="6880011234567816")))


@pytest.mark.parametrize("code, text", [(7000, "API ključ"), (1024, "ne pronalazi"), (1026, "nije ispravan"),
                                        (55, "grešku 55")])
def test_api_errors(code, text):
    with pytest.raises(ce.CityExpressError, match=text):
        ce.check(KEY, "688 001/12345678", opener=Opener(error_code=code))


def test_no_key_bad_number_network_and_garbage():
    with pytest.raises(ce.CityExpressError, match="Nije upisan"):
        ce.check("  ", "688 001/12345678", opener=Opener(_body([])))
    with pytest.raises(ce.CityExpressError, match="nije u obliku"):
        ce.check(KEY, "12345678", opener=Opener(_body([])))
    err = urllib.error.URLError(f"timed out for apikey={KEY}")
    with pytest.raises(ce.CityExpressError, match="Nema veze") as info:
        ce.check(KEY, "688 001/12345678", opener=Opener(exc=err))
    assert KEY not in str(info.value) and info.value.__cause__ is None
    with pytest.raises(ce.CityExpressError, match="neočekivan"):
        ce.check(KEY, "688 001/12345678", opener=Opener({"data": None}))
    with pytest.raises(ce.CityExpressError, match="Nema veze"):
        ce.check(KEY, "688 001/12345678", opener=Opener(exc=ConnectionResetError()))


def test_english_descriptions(monkeypatch):
    monkeypatch.setattr(ce, "language", lambda: ce.ENGLISH)
    result = ce.check(KEY, "688 001/12345678", opener=Opener(_body(_events(8, 40))))
    assert result.last.description == "Text 40"
