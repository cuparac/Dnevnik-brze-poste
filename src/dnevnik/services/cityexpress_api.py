"""Provera statusa pošiljke preko zvaničnog API-ja City Express-a (1.2.5, zahtev vlasnika).

Dokumentaciju, opis metoda i probni ključ City Express je poslao vlasniku 21.12.2026. Pristup se ne naplaćuje i
nema ograničenja broja upita; za pravi rad korisnik upisuje svoj API ključ koji dobija od City Express-a (uz ugovor
sa njima) u Podešavanja. Program pita City Express samo kada korisnik klikne „Proveri kod City Express-a“
(pravilo 16), jednu pošiljku po upitu, metodom `shipmentbycargoid` (samo čitanje).

Iz odgovora se uzimaju samo događaji pošiljke (vreme i opis statusa); ostali podaci (primalac, adrese,
telefoni) se ne čitaju, ne prikazuju i ne čuvaju. Ključ se ne upisuje u poruke o grešci ni u dnevnik grešaka.
Program predlaže status, a korisnik ga potvrđuje sa „Upiši“ — isto kao kod ručne provere.
"""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy.orm import Session

from dnevnik.db.models import DeliveryStatus
from dnevnik.i18n import ENGLISH, language, tr
from dnevnik.services.courier_api import CourierApiError, access_key, access_levels
from dnevnik.services.settings import get_setting
from dnevnik.services.tracking import compact
from dnevnik.services.updates import ssl_context, user_agent

COURIER_NAME = "City Express"
KEY_SETTING = "api_kljuc_city_express"
API_URL = "https://api.cityexpress.rs/shipmentbycargoid"
TIMEOUT = 20
COUNTRY_PREFIX = "688"  # Srbija; broj pošiljke: 688 + centar (3 cifre) + CargoID (8 cifara) [+ 2 kontrolne]

# Šifre statusa City Express-a (StatusID), viđene u odgovorima API-ja 21.12.2026.
# Pošiljka još nije kod kurira: unete podatke, nalog za preuzimanje, otkazana, neuspelo preuzimanje.
NOT_PICKED_UP = {8, 10, 33, 78, 300, 998}
DELIVERED = {40}                 # DELY Isporučeno
RETURNED = {134, 260}            # DELR Dostavljena povratna pošiljka, RETS Povrat pošiljaocu
CANCELED = {300}                 # STOR Pošiljka otkazana
# Poslednji događaj koji znači problem sa isporukom (adresa ili primalac nepoznati, odbijeno, odsutan…).
PROBLEM = {78, 80, 95, 100, 110, 130, 160}
ERROR_NOT_FOUND, ERROR_BAD_ID, ERROR_BAD_KEY = 1024, 1026, 7000


class CityExpressError(CourierApiError):
    """Greška koja se prikazuje korisniku (bez API ključa u tekstu)."""


@dataclass(frozen=True)
class Event:
    time: datetime | None
    status_id: int
    description: str


@dataclass(frozen=True)
class Result:
    events: tuple[Event, ...]
    canceled: bool

    @property
    def last(self) -> Event | None:
        return self.events[-1] if self.events else None

    @property
    def picked_up(self) -> bool:
        return any(e.status_id not in NOT_PICKED_UP for e in self.events)

    @property
    def delivery(self) -> DeliveryStatus:
        ids = {e.status_id for e in self.events}
        if ids & RETURNED:
            return DeliveryStatus.RETURNED
        if ids & DELIVERED:
            return DeliveryStatus.DELIVERED
        if self.canceled or ids & CANCELED or (self.last and self.last.status_id in PROBLEM):
            return DeliveryStatus.PROBLEM
        return DeliveryStatus.IN_TRANSIT

    @property
    def picked_up_day(self) -> date | None:
        """Dan prvog statusa koji znači da je pošiljka kod kurira."""
        return next((e.time.date() for e in self.events if e.status_id not in NOT_PICKED_UP and e.time), None)

    @property
    def delivered_day(self) -> date | None:
        """Dan isporuke po kuriru; None ako nije isporučena ili kurir ne navodi vreme."""
        if self.delivery != DeliveryStatus.DELIVERED:
            return None
        return next((e.time.date() for e in reversed(self.events) if e.status_id in DELIVERED and e.time), None)

    def summary(self) -> str:
        """Npr. „City Express: Isporučeno (21.12.2026. 14:22)“."""
        last = self.last
        if last is None:
            return tr("City Express: pošiljka postoji, ali još nema nijedan status.")
        when = f" ({last.time:%d.%m.%Y. %H:%M})" if last.time else ""
        text = tr("City Express: {0}{1}", last.description, when)
        if self.canceled and last.status_id not in CANCELED:
            text += tr(" — pošiljka je otkazana")
        return text


def access(session: Session, company_id: int | None = None) -> str | None:
    """API ključ te firme, a ako ga nema, zajednički; None ako nije upisan nijedan."""
    keys = (get_setting(session, access_key(KEY_SETTING, level)) for level in access_levels(company_id))
    return next((key.strip() for key in keys if key and key.strip()), None)


def cargo_id(number: str | None) -> str | None:
    """CargoID iz broja pošiljke: „688 001/12345678“ (ili sa 2 kontrolne cifre na kraju) → „12345678“."""
    digits = compact(number)
    if digits.isdigit() and digits.startswith(COUNTRY_PREFIX) and len(digits) in (14, 16):
        return digits[6:14]
    return None


def number_problem(number: str | None) -> str | None:
    if cargo_id(number) is None:
        return tr("Broj pošiljke nije u obliku City Express-a (688 001/12345678), pa ne može da se proveri preko "
                  "API-ja.")
    return None


def _time(text) -> datetime | None:
    try:
        return datetime.fromisoformat(str(text)[:19])
    except ValueError:
        return None


def parse_result(data: dict, number: str) -> Result:
    """Čita samo događaje iz odgovora `shipmentbycargoid`; proverava da je pošiljka baš sa tim brojem."""
    if not isinstance(data, dict) or not isinstance(data.get("data"), dict):
        raise CityExpressError(tr("City Express je vratio neočekivan odgovor."))
    shipment = data["data"]
    full = compact(str(shipment.get("FullCargoID") or ""))
    if full and not compact(number).startswith(full[:14]):
        raise CityExpressError(tr("City Express je vratio pošiljku sa drugim brojem ({0}). Proverite broj "
                                  "pošiljke.", full[:14]))
    english = language() == ENGLISH
    events = []
    for e in shipment.get("Events") or []:
        if not isinstance(e, dict) or not isinstance(e.get("StatusID"), int):
            continue
        text = (e.get("StatusDescriptionEN") if english else None) or e.get("StatusDescription") \
            or e.get("StatusName") or str(e["StatusID"])
        events.append(Event(_time(e.get("TimeOfScan")), e["StatusID"], str(text).strip()))
    events.sort(key=lambda e: e.time or datetime.min)
    return Result(tuple(events), bool(shipment.get("IsCanceled")))


def _error(body: bytes) -> CityExpressError:
    try:
        code = json.loads(body.decode("utf-8"))["error"]["code"]
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        code = None
    if code == ERROR_BAD_KEY:
        return CityExpressError(tr("City Express nije prihvatio API ključ. Proverite ključ u Podešavanjima."), stop_after=1)
    if code == ERROR_NOT_FOUND:
        return CityExpressError(tr("City Express ne pronalazi pošiljku sa tim brojem (možda još nije uneta kod "
                                   "njih ili ključ nije za vašu firmu)."))
    if code == ERROR_BAD_ID:
        return CityExpressError(tr("City Express kaže da broj pošiljke nije ispravan."))
    return CityExpressError(tr("City Express je vratio grešku{0}. Pokušajte kasnije.",
                               f" {code}" if code is not None else ""))


def check(key: str, number: str, opener=None) -> Result:
    """Pita City Express za status jedne pošiljke. `opener` je zamenjiv u testovima."""
    key = (key or "").strip()
    if not key:
        raise CityExpressError(tr("Nije upisan API ključ za City Express (Podešavanja)."))
    cid = cargo_id(number)
    if cid is None:
        raise CityExpressError(number_problem(number))
    url = API_URL + "?" + urllib.parse.urlencode({"apikey": key, "cargoid": cid})
    request = urllib.request.Request(url, headers={"User-Agent": user_agent(), "Accept": "application/json"})
    try:
        if opener is not None:
            response = opener(request, timeout=TIMEOUT)
        else:
            response = urllib.request.urlopen(request, timeout=TIMEOUT, context=ssl_context())
        with response:
            raw = response.read()
    except urllib.error.HTTPError as err:
        raise _error(err.read() or b"") from None
    except (urllib.error.URLError, OSError, http.client.HTTPException) as err:
        reason = str(getattr(err, "reason", "") or err.__class__.__name__).replace(key, "…")
        raise CityExpressError(tr("Nema veze sa City Express-om. Proverite internet vezu i pokušajte ponovo.\n({0})",
                                  reason), stop_after=1) from None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise CityExpressError(tr("City Express je vratio neočekivan odgovor.")) from None
    return parse_result(data, number)
