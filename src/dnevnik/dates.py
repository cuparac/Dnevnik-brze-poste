"""Datumi u srpskom formatu: uvek dan, pa mesec, pa godina (05.12.2026.).

Ne zavisi od jezika i regionalnih podešavanja Windows-a ili macOS-a.
"""

from __future__ import annotations

import re
from datetime import date

from dnevnik.i18n import tr

DATE_FORMAT = "%d.%m.%Y."

_SEPARATORS = re.compile(r"[.,/\- ]+")


class DateError(ValueError):
    pass


def format_date(value: date | None) -> str:
    """dd.mm.gggg.; prazno za None (npr. pošiljka koju kurir još nije preuzeo nema datum slanja)."""
    return value.strftime(DATE_FORMAT) if value else ""


def parse_date(text: str, today: date | None = None) -> date:
    """Čita datum kao dan.mesec.godina.

    Prihvata „5.12.2026.“, „05.12.2026“, „5.12.26“ (2000+), „5.12.“ i „5.12“ (tekuća godina),
    kao i samo cifre: „05122026“, „051226“, „0512“.
    Razdvajač može biti tačka, zarez, kosa crta, crtica ili razmak.
    """
    today = today or date.today()
    raw = (text or "").strip()
    if raw.isdigit() and len(raw) in (4, 6, 8):  # bez razmaka: ddmm, ddmmgg, ddmmgggg
        raw = ".".join(x for x in (raw[:2], raw[2:4], raw[4:]) if x)
    parts = [p for p in _SEPARATORS.split(raw) if p]
    if len(parts) not in (2, 3) or not all(p.isdigit() for p in parts):
        raise DateError(tr("Datum unesite kao dan.mesec.godina, npr. 05.12.2026."))
    day, month = int(parts[0]), int(parts[1])
    if len(parts) == 2:
        year = today.year
    elif len(parts[2]) == 2:
        year = 2000 + int(parts[2])
    elif len(parts[2]) == 4:
        year = int(parts[2])
    else:
        raise DateError(tr("Godinu unesite sa 4 cifre (npr. 2026) ili sa 2 cifre (npr. 26)."))
    try:
        return date(year, month, day)
    except ValueError:
        raise DateError(tr("Datum {0:02d}.{1:02d}.{2}. ne postoji.", day, month, year)) from None


def auto_dots(text: str) -> str:
    """Dodaje tačke dok korisnik kuca samo cifre: „05“ → „05.“, „0512“ → „05.12.“, „05122026“ → „05.12.2026.“.

    Ako je korisnik sam stavio tačku na drugom mestu (npr. „5.12.“), tekst ostaje kakav jeste.
    """
    if not re.fullmatch(r"[\d.]*", text or ""):
        return text
    digits = text.replace(".", "")
    if len(digits) > 8:
        return text
    # Tačke koje je korisnik već ukucao moraju biti tamo gde bi ih i program stavio (posle dd i mm).
    parts = text.split(".")
    if any(len(p) != (2 if i < 2 else 4) for i, p in enumerate(parts[:-1])):
        return text
    groups = [digits[:2], digits[2:4], digits[4:]]
    candidate = ""
    for i, g in enumerate(groups):
        if not g:
            break
        candidate += g
        full = len(g) == 2 if i < 2 else len(g) == 4
        if not full:
            break
        candidate += "."
    return candidate
