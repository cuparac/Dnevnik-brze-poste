"""Brojevi pošiljaka: provera i automatsko formatiranje prema podešavanjima kurirske službe.

Pravila nisu ugrađena u kod za pojedinačne kurire; čitaju se iz tabele `courier`
(početci broja, oblik broja, dužina, samo cifre) i menjaju kroz prozor „Kurirske službe“.
"""

from __future__ import annotations

import re

from dnevnik.db.models import Courier
from dnevnik.i18n import tr

# Znaci koji se ignorišu pri poređenju i pretrazi broja (razmak, kosa crta, crtica, tačka).
_SEPARATORS = re.compile(r"[\s/\-.]")


def compact(text: str | None) -> str:
    """Broj bez razmaka i razdvajača: „688 001/12345678“ → „68800112345678“."""
    return _SEPARATORS.sub("", text or "")


def format_digit_count(number_format: str | None) -> int:
    return (number_format or "").count("#")


def apply_format(number_format: str, digits: str) -> str:
    """Popunjava oblik ciframa: „### ###/########“ + „68800112345678“ → „688 001/12345678“."""
    it = iter(digits)
    return "".join(next(it) if ch == "#" else ch for ch in number_format)


def _or_list(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + tr(" ili ") + items[-1]


def _shape(number: str) -> str:
    return "".join("9" if ch.isdigit() else "A" for ch in number)


def recognize_courier(couriers: list[tuple], text: str | None) -> int | None:
    """Id kurira čijem pravilu odgovara ceo broj (1.2.2), ili None ako se ne zna pouzdano.

    Prepoznaje se samo kurir sa zadatim početkom broja (City Express 688…, Post Express PE…), i to kada broj ima
    i dužinu i raspored cifara kao njegov oblik ili primer. `couriers`: (id, naziv, početci, oblik, primer).
    """
    number = compact(text).upper()
    found = []
    for courier_id, _name, prefixes, number_format, example in couriers:
        pattern = "9" * format_digit_count(number_format) or _shape(compact(example))
        if prefixes and pattern and number.startswith(tuple(p.upper() for p in prefixes)) and _shape(number) == pattern:
            found.append(courier_id)
    return found[0] if len(found) == 1 else None


def normalize_tracking(courier: Courier | None, text: str | None) -> tuple[str | None, list[str]]:
    """Vraća (broj za čuvanje, greške). Prazan broj je dozvoljen (vraća None)."""
    raw = "".join((text or "").split()).upper()  # slova u broju se čuvaju kao velika (pe → PE)
    if not raw:
        return None, []
    if courier is None:
        return raw, []
    name = courier.name
    errors: list[str] = []
    if courier.number_format:
        digits = compact(raw)
        needed = format_digit_count(courier.number_format)
        if not digits.isdigit() or len(digits) != needed:
            errors.append(
                tr("Broj pošiljke za {0} mora imati {1} cifara (oblik {2}, # je cifra).", name, needed, courier.number_format)
            )
            return None, errors
        if courier.prefixes and not digits.startswith(tuple(courier.prefixes)):
            errors.append(tr("Broj pošiljke za {0} mora počinjati sa {1}.", name, _or_list(courier.prefixes)))
            return None, errors
        return apply_format(courier.number_format, digits), []

    if courier.digits_only and not raw.isdigit():
        errors.append(tr("Broj pošiljke za {0} može sadržati samo cifre.", name))
    if courier.min_length and len(raw) < courier.min_length:
        errors.append(tr("Broj pošiljke za {0} mora imati najmanje {1} znakova.", name, courier.min_length))
    if courier.max_length and len(raw) > courier.max_length:
        errors.append(tr("Broj pošiljke za {0} može imati najviše {1} znakova.", name, courier.max_length))
    if courier.prefixes and not compact(raw).startswith(tuple(courier.prefixes)):
        errors.append(tr("Broj pošiljke za {0} mora počinjati sa {1}.", name, _or_list(courier.prefixes)))
    return (None, errors) if errors else (raw, [])
