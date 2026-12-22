"""1.2.7: Post Express preko servisa Pošte (bez mreže: odgovori su u obliku primera iz zvanične dokumentacije)."""

import io
import json
import urllib.error

import pytest

from dnevnik.db.models import DeliveryStatus
from dnevnik.services import postexpress_api as pe

ACCESS = ("korisnik@primer.rs", "tajnalozinka")
NUMBER = "PE123456789RS"


def _move(code, hour, retur="N", temporary="", number=NUMBER, status=None):
    return {"BrojPosiljkeOTK": "", "DatumKretanja": f"2026-12-21T{hour:02}:00:00", "Konacno": False,
            "Status": status or f"Opis {code}", "Mesto": "11077 BEOGRAD 99", "Datum": f"21.12.2026 {hour:02}:00:00",
            "StatusSifra": code, "Potpisnik": "NE SME DA SE KORISTI", "Retur": retur, "Privremen": temporary,
            "PrijemniBroj": number, "Masa": 300}


def _body(moves):  # Pošta šalje najnovije prvo
    return {"Rezultat": 0, "StrOut": json.dumps({"OtkupniDokumenti": None, "Kretanja": moves and moves[::-1]}),
            "StrRezultat": '{"Poruka":null,"PorukaKorisnik":null,"Info":null}'}


def _codes(*codes):
    return _body([_move(*(c if isinstance(c, tuple) else (c,))[:1], 8 + i, *(c[1:] if isinstance(c, tuple) else ()))
                  for i, c in enumerate(codes)])


class Opener:
    def __init__(self, body=None, exc=None, raw=None):
        self.body, self.exc, self.raw, self.requests = body, exc, raw, []

    def __call__(self, request, timeout):
        self.requests.append(request)
        if self.exc:
            raise self.exc
        return io.BytesIO(self.raw if self.raw is not None else json.dumps(self.body).encode())


def _check(body, number=NUMBER):
    return pe.check(ACCESS, number, opener=Opener(body))


@pytest.mark.parametrize("codes, picked, delivery", [
    (("PR",), True, DeliveryStatus.IN_TRANSIT),
    (("PR", "OT", "ZI;"), True, DeliveryStatus.IN_TRANSIT),
    (("PR", "OT", "IZ;"), True, DeliveryStatus.IN_TRANSIT),                       # čeka u pošti
    (("PR", "OT", "UR;"), True, DeliveryStatus.DELIVERED),
    (("PR", ("UR;", "N", "*"), "ND;"), True, DeliveryStatus.IN_TRANSIT),          # primer 1 iz dokumentacije
    (("PR", ("UR;", "N", "*")), True, DeliveryStatus.IN_TRANSIT),                 # privremeno uručena se ne računa
    (("PR", "UR;", "UR;OZ"), True, DeliveryStatus.IN_TRANSIT),                    # opozvano uručenje
    (("PR", "VR;NP"), True, DeliveryStatus.RETURNED),
    (("PR", "VR;NP", ("OT", "D"), ("UR;", "D")), True, DeliveryStatus.RETURNED),  # uručena pošiljaocu
    (("PR", "IG"), True, DeliveryStatus.PROBLEM),
    (("PR", "NI"), True, DeliveryStatus.PROBLEM),
    (("PR", "UR;", "XX"), True, DeliveryStatus.DELIVERED),                        # nepoznata šifra ne menja stanje
    (("XX",), False, DeliveryStatus.IN_TRANSIT),
    ((), False, DeliveryStatus.IN_TRANSIT),
])
def test_status_mapping(codes, picked, delivery):
    result = _check(_codes(*codes))
    assert (result.picked_up, result.delivery) == (picked, delivery)


def test_events_order_text_and_privacy():
    result = _check(_body([_move("PR", 8), _move("UR;", 11, status="Uručena (primaocu)"), _move("UR;", 12, "N", "*")]))
    assert [e.code for e in result.events] == ["PR", "UR", "UR"]
    assert result.events[1].description == "Uručena (primaocu) — 11077 BEOGRAD 99"
    assert "privremen" in result.last.description
    assert result.summary().startswith("Post Express: Opis UR; — ") and "21.12.2026. 12:00" in result.summary()
    assert "NE SME" not in repr(result)
    assert "nema nijedan status" in _check(_body(None)).summary()


def test_request_follows_documentation():
    opener = Opener(_codes("PR"))
    pe.check(ACCESS, " pe 123456789 rs", opener=opener)
    request = opener.requests[0]
    assert request.full_url == "https://api.posta.rs/transakcija" and request.get_method() == "POST"
    body = json.loads(request.data)
    assert (body["Servis"], body["IdVrstaTransakcije"], body["TipSerijalizacije"]) == (101, 63, 2)
    assert json.loads(body["StrIn"]) == {"VrstaUsluge": 1, "EksterniBroj": "", "PrijemniBroj": NUMBER}
    assert json.loads(body["StrKlijent"]) == {"Username": ACCESS[0], "Password": ACCESS[1], "Jezik": "LAT",
                                              "IdTipUredjaja": 1}


def test_language_is_sent(monkeypatch):
    monkeypatch.setattr(pe, "language", lambda: pe.ENGLISH)
    assert json.loads(pe.request_body(*ACCESS, NUMBER)["StrKlijent"])["Jezik"] == "ENG"


def test_refused_message_is_shown_without_access_data():
    body = {"Rezultat": 1, "StrOut": None, "StrRezultat": json.dumps(
        {"Poruka": "interno", "PorukaKorisnik": f"Prijava {ACCESS[0]}/{ACCESS[1]} nije uspela"})}
    with pytest.raises(pe.PostExpressError, match="nije uspela") as info:
        _check(body)
    assert not any(part in str(info.value) for part in ACCESS) and "interno" not in str(info.value)
    for text in (None, "", "nije json"):
        with pytest.raises(pe.PostExpressError, match="grešku 3"):
            _check({"Rezultat": 3, "StrOut": None, "StrRezultat": text})


def test_bad_input_network_and_garbage():
    opener = Opener(_codes("PR"))
    for access in (None, ("", "x"), ("x", "")):
        with pytest.raises(pe.PostExpressError, match="Nisu upisani"):
            pe.check(access, NUMBER, opener=opener)
    for number in ("", "123456789", "688 001/12345678"):
        with pytest.raises(pe.PostExpressError, match="nije u obliku"):
            pe.check(ACCESS, number, opener=opener)
    assert opener.requests == []
    for exc, text in ((urllib.error.URLError("timed out"), "Nema veze"), (ConnectionResetError(), "Nema veze"),
                      (urllib.error.HTTPError("u", 401, "x", {}, io.BytesIO(b"")), "nije prihvatio"),
                      (urllib.error.HTTPError("u", 500, "x", {}, io.BytesIO(b"")), "grešku 500")):
        with pytest.raises(pe.PostExpressError, match=text):
            pe.check(ACCESS, NUMBER, opener=Opener(exc=exc))
    for raw in (b"<html>", b"[]", b'{"Rezultat": 0, "StrOut": null}', b'{"Rezultat": 0, "StrOut": "x"}'):
        with pytest.raises(pe.PostExpressError, match="neočekivan"):
            pe.check(ACCESS, NUMBER, opener=Opener(raw=raw))
    with pytest.raises(pe.PostExpressError, match="drugim brojem"):
        _check(_body([_move("PR", 8, number="PE999999999RS")]))
