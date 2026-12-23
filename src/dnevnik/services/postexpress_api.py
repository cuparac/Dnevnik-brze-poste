"""Provera statusa pošiljke preko zvaničnog servisa Pošte Srbije (WSP WebAPI) za Post Express (1.2.7).

Urađeno po zvaničnoj dokumentaciji (https://posta.rs/wsp-help/pocetna.aspx, pročitana 22.12.2026.): transakcija 63,
„Pojedinačno praćenje“, samo čitanje. NIJE isprobano na pravom servisu, jer vlasnik nema ugovor sa Poštom.
Pristup (korisničko ime i lozinka) daje Pošta firmi koja ima ugovor (b2b@posta.rs); korisnik ga upisuje u
Podešavanja. Program pita Poštu samo na zahtev korisnika (pravilo 16), jednu pošiljku po upitu.

Iz odgovora se uzimaju samo vreme, tekst i šifra statusa, mesto i oznake retura i privremenog statusa. Ime onoga ko je
primio pošiljku (`Potpisnik`) se ne čita, ne prikazuje i ne čuva. Korisničko ime i lozinka se ne upisuju u poruke.
Probni server iz dokumentacije se ne koristi: veza sa njim nije šifrovana.
"""

from __future__ import annotations

import http.client
import json
import re
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy.orm import Session

from dnevnik.db.models import DeliveryStatus
from dnevnik.i18n import ENGLISH, language, tr
from dnevnik.services.courier_api import CourierApiError, access_key, access_levels
from dnevnik.services.settings import get_setting
from dnevnik.services.tracking import compact
from dnevnik.services.updates import ssl_context, user_agent

COURIER_NAME = "Post Express"
USER_SETTING = "api_korisnik_post_express"
PASSWORD_SETTING = "api_lozinka_post_express"
API_URL = "https://api.posta.rs/transakcija"
TIMEOUT = 20
SERVICE, TRACK_ONE, JSON_FORMAT, DEVICE_COMPUTER = 101, 63, 2, 1
_NUMBER = re.compile(r"[A-Z]{2}\d{9}[A-Z]{2}")  # npr. PE123456789RS

# Šifarnik statusa iz dokumentacije (prvi deo polja StatusSifra); ZI („Zadužena za isporuku“) je samo u primeru.
ACCEPTED, SENT, DELIVERED, NOTICE, RETURNED = "PR", "OT", "UR", "IZ", "VR"
LOST, UNDELIVERABLE, REDIRECTED, NEXT_DELIVERY, OUT_FOR_DELIVERY = "IG", "NI", "PU", "ND", "ZI"
KNOWN = {ACCEPTED, SENT, DELIVERED, NOTICE, RETURNED, LOST, UNDELIVERABLE, REDIRECTED, NEXT_DELIVERY,
         OUT_FOR_DELIVERY}
RECALLED = "OZ"  # dopuna uz UR: uručenje je opozvano


class PostExpressError(CourierApiError):
    pass


@dataclass(frozen=True)
class Event:
    time: datetime | None
    code: str
    detail: str
    description: str
    returning: bool = False
    temporary: bool = False


@dataclass(frozen=True)
class Result:
    events: tuple[Event, ...]

    @property
    def last(self) -> Event | None:
        return self.events[-1] if self.events else None

    @property
    def picked_up(self) -> bool:
        return any(e.code in KNOWN and not e.temporary for e in self.events)

    @property
    def delivery(self) -> DeliveryStatus:
        """Stanje po redosledu događaja; privremeni statusi (*) se ne računaju, jer mogu biti povučeni."""
        state = DeliveryStatus.IN_TRANSIT
        for e in self.events:
            if e.temporary:
                continue
            if e.code == DELIVERED and e.detail != RECALLED:
                state = DeliveryStatus.RETURNED if e.returning else DeliveryStatus.DELIVERED
            elif e.code == RETURNED or (e.code in KNOWN and e.returning):
                state = DeliveryStatus.RETURNED
            elif e.code in (LOST, UNDELIVERABLE):
                state = DeliveryStatus.PROBLEM
            elif e.code in KNOWN:
                state = DeliveryStatus.IN_TRANSIT
        return state

    @property
    def picked_up_day(self) -> date | None:
        """Dan prvog statusa koji znači da je pošiljka kod kurira."""
        return next((e.time.date() for e in self.events if e.code in KNOWN and not e.temporary and e.time), None)

    @property
    def delivered_day(self) -> date | None:
        """Dan uručenja po Pošti; None ako nije isporučena ili vreme nije navedeno."""
        if self.delivery != DeliveryStatus.DELIVERED:
            return None
        return next((e.time.date() for e in reversed(self.events) if e.code == DELIVERED and e.detail != RECALLED
                     and not e.temporary and not e.returning and e.time), None)

    def summary(self) -> str:
        last = self.last
        if last is None:
            return tr("Post Express: pošiljka još nema nijedan status.")
        when = f" ({last.time:%d.%m.%Y. %H:%M})" if last.time else ""
        return tr("Post Express: {0}{1}", last.description, when)


def access(session: Session, company_id: int | None = None) -> tuple[str, str] | None:
    """Korisničko ime i lozinka te firme, a ako ih nema, zajednički; None ako nisu upisani (oba)."""
    for level in access_levels(company_id):
        user = (get_setting(session, access_key(USER_SETTING, level)) or "").strip()
        password = get_setting(session, access_key(PASSWORD_SETTING, level)) or ""
        if user and password:
            return user, password
    return None


def api_number(number: str | None) -> str | None:
    """„pe 123456789 rs“ → „PE123456789RS“; None ako broj nije u tom obliku."""
    text = compact(number).upper()
    return text if _NUMBER.fullmatch(text) else None


def _time(event: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(str(event.get("DatumKretanja"))[:19])
    except ValueError:
        pass
    try:
        return datetime.strptime(str(event.get("Datum")), "%d.%m.%Y %H:%M:%S")
    except ValueError:
        return None


def _unpack(value):
    """`StrOut` i `StrRezultat` su JSON tekst unutar JSON-a."""
    if isinstance(value, str) and value.strip():
        return json.loads(value)
    return value


def _unexpected() -> PostExpressError:
    return PostExpressError(tr("Post Express je vratio neočekivan odgovor."))


def _refused(data: dict, secrets: tuple[str, str]) -> PostExpressError:
    """Poruka koju Pošta šalje za korisnika (`PorukaKorisnik`), bez pristupnih podataka."""
    try:
        info = _unpack(data.get("StrRezultat"))
    except ValueError:
        info = None
    text = str((info.get("PorukaKorisnik") if isinstance(info, dict) else None) or "").strip()
    for secret in secrets:
        text = text.replace(secret, "…")
    # Isti odgovor stiže i za pogrešnu prijavu i za nepoznatu pošiljku, pa zbirna provera staje posle tri ista.
    if not text:
        return PostExpressError(tr("Post Express je vratio grešku{0}. Pokušajte kasnije.", f" {data.get('Rezultat')}"),
                                stop_after=3)
    return PostExpressError(tr("Post Express nije dao status. Njihova poruka: {0}", text[:300]), stop_after=3)


def parse_result(data, number: str, secrets: tuple[str, str] = ()) -> Result:
    if not isinstance(data, dict) or not isinstance(data.get("Rezultat"), int):
        raise _unexpected()
    if data["Rezultat"] != 0:
        raise _refused(data, secrets)
    try:
        out = _unpack(data.get("StrOut"))
    except ValueError:
        raise _unexpected() from None
    if not isinstance(out, dict):
        raise _unexpected()
    events = []
    for e in out.get("Kretanja") or []:
        if not isinstance(e, dict):
            continue
        other = compact(str(e.get("PrijemniBroj") or "")).upper()
        if other and other != number:
            raise PostExpressError(tr("Post Express je vratio pošiljku sa drugim brojem ({0}). Proverite broj "
                                      "pošiljke.", other))
        code, _, detail = str(e.get("StatusSifra") or "").strip().upper().partition(";")
        text = str(e.get("Status") or code).strip()
        place = str(e.get("Mesto") or "").strip()
        temporary = str(e.get("Privremen") or "").strip() == "*"
        if place:
            text += f" — {place}"
        if temporary:
            text += tr(" (privremen status)")
        events.append(Event(_time(e), code.strip(), detail.strip(), text,
                            str(e.get("Retur") or "").strip().upper() == "D", temporary))
    events.reverse()  # Pošta šalje najnovije prvo; uz isto vreme ostaje njihov redosled
    events.sort(key=lambda e: e.time or datetime.min)
    return Result(tuple(events))


def request_body(user: str, password: str, number: str) -> dict:
    client = {"Username": user, "Password": password, "Jezik": "ENG" if language() == ENGLISH else "LAT",
              "IdTipUredjaja": DEVICE_COMPUTER}  # podaci o uređaju nisu obavezni, pa se ne šalju
    query = {"VrstaUsluge": 1, "EksterniBroj": "", "PrijemniBroj": number}
    return {"StrKlijent": json.dumps(client), "Servis": SERVICE, "IdVrstaTransakcije": TRACK_ONE,
            "TipSerijalizacije": JSON_FORMAT, "IdTransakcija": str(uuid.uuid4()), "StrIn": json.dumps(query)}


def check(credentials: tuple[str, str] | None, number: str, opener=None) -> Result:
    """Pita Poštu za kretanje jedne pošiljke. `opener` je zamenjiv u testovima."""
    if not credentials or not all(credentials):
        raise PostExpressError(tr("Nisu upisani korisničko ime i lozinka za Post Express (Podešavanja)."))
    clean = api_number(number)
    if clean is None:
        raise PostExpressError(tr("Broj pošiljke nije u obliku Post Express-a (PE123456789RS), pa ne može da se "
                                  "proveri preko API-ja."))
    request = urllib.request.Request(
        API_URL, data=json.dumps(request_body(*credentials, clean)).encode("utf-8"), method="POST",
        headers={"User-Agent": user_agent(), "Accept": "application/json",
                 "Content-Type": "application/json; charset=utf-8"})
    try:
        if opener is not None:
            response = opener(request, timeout=TIMEOUT)
        else:
            response = urllib.request.urlopen(request, timeout=TIMEOUT, context=ssl_context())
        with response:
            raw = response.read()
    except urllib.error.HTTPError as err:
        err.close()
        if err.code in (401, 403):
            raise PostExpressError(tr("Post Express nije prihvatio korisničko ime i lozinku. Proverite ih u "
                                      "Podešavanjima."), stop_after=1) from None
        raise PostExpressError(tr("Post Express je vratio grešku{0}. Pokušajte kasnije.", f" {err.code}"),
                               stop_after=3) from None
    except (urllib.error.URLError, OSError, http.client.HTTPException) as err:
        reason = str(getattr(err, "reason", "") or err.__class__.__name__)
        raise PostExpressError(tr("Nema veze sa Post Express-om. Proverite internet vezu i pokušajte ponovo.\n({0})",
                                  reason), stop_after=1) from None
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise _unexpected() from None
    return parse_result(data, clean, credentials)
