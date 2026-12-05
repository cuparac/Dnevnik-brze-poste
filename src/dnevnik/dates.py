"""Datumi u srpskom formatu: uvek dan, pa mesec, pa godina (05.12.2026.).

Ne zavisi od jezika i regionalnih podešavanja Windows-a ili macOS-a.
"""

from __future__ import annotations

import re
from datetime import date

DATE_FORMAT = "%d.%m.%Y."

_SEPARATORS = re.compile(r"[.,/\- ]+")


class DateError(ValueError):
    pass


def format_date(value: date) -> str:
    return value.strftime(DATE_FORMAT)


def parse_date(text: str, today: date | None = None) -> date:
    """Čita datum kao dan.mesec.godina.

    Prihvata „5.12.2026.“, „05.12.2026“, „5.12.26“ (2000+), „5.12.“ i „5.12“ (tekuća godina).
    Razdvajač može biti tačka, zarez, kosa crta, crtica ili razmak.
    """
    today = today or date.today()
    parts = [p for p in _SEPARATORS.split((text or "").strip()) if p]
    if len(parts) not in (2, 3) or not all(p.isdigit() for p in parts):
        raise DateError("Datum unesite kao dan.mesec.godina, npr. 05.12.2026.")
    day, month = int(parts[0]), int(parts[1])
    if len(parts) == 2:
        year = today.year
    elif len(parts[2]) == 2:
        year = 2000 + int(parts[2])
    elif len(parts[2]) == 4:
        year = int(parts[2])
    else:
        raise DateError("Godinu unesite sa 4 cifre (npr. 2026) ili sa 2 cifre (npr. 26).")
    try:
        return date(year, month, day)
    except ValueError:
        raise DateError(f"Datum {day:02d}.{month:02d}.{year}. ne postoji.") from None
