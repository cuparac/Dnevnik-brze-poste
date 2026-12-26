"""Jezik programa: srpski (podrazumevano) ili engleski (1.2.0, zahtev vlasnika 2026-12-19).

Tekst u kodu je srpski; `tr("…")` vraća engleski prevod iz `lang_en.py` kada je izabran engleski. Vrednosti se
upisuju u {0}, {1}… (`tr("Strana {0}", 3)`). Jezik se bira u Podešavanjima i čuva u bazi (`jezik`), a čita se pre
učitavanja ostalih modula, jer se nazivi kolona i menija prave pri učitavanju — zato program posle
promene jezika ponudi da se ponovo pokrene (`MainFrame.offer_self_restart`).

U bazi se ništa ne prevodi: statusi su šifre, a osnovne vrste pošiljke (npr. „Paleta“) čuvaju se na srpskom i
prevode samo za prikaz (`services/pricing.py`).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable
from functools import lru_cache
from pathlib import Path

LANGUAGE_SETTING = "jezik"
SERBIAN, ENGLISH = "sr", "en"
LANGUAGES = [(SERBIAN, "Srpski"), (ENGLISH, "English")]

_language = SERBIAN
_catalog: dict[str, str] = {}


def _english() -> dict[str, str]:
    from dnevnik.lang_en import EN

    return EN


def set_language(code: str | None) -> None:
    """Poziva se jednom, na početku rada programa (nepoznata oznaka = srpski)."""
    global _language, _catalog
    _language = ENGLISH if code == ENGLISH else SERBIAN
    _catalog = _english() if _language == ENGLISH else {}


def language() -> str:
    return _language


def saved_language(db_path: Path) -> str:
    """Jezik upisan u bazi; nova, stara ili nečitljiva baza = srpski (grešku baze prijavljuje njeno otvaranje)."""
    if not Path(db_path).is_file():
        return SERBIAN
    try:
        con = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
        try:
            row = con.execute("SELECT value FROM setting WHERE key = ?", (LANGUAGE_SETTING,)).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return SERBIAN
    return ENGLISH if row and row[0] == ENGLISH else SERBIAN


def english(text: str) -> str:
    """Engleski prevod bez obzira na izabrani jezik (za pitanja na oba jezika)."""
    return _english()[text]


def tr(text: str, *args) -> str:
    text = _catalog.get(text, text)
    return text.format(*args) if args else text


@lru_cache(maxsize=8)
def _folded_pairs(fold: Callable[[str], str]) -> tuple[tuple[str, str], ...]:
    return tuple((fold(serbian), fold(english)) for serbian, english in _english().items())


def both_languages(names: Iterable[str], fold: Callable[[str], str]) -> frozenset[str]:
    """Nazivi (posle `fold`) na oba jezika: Excel fajl napravljen na jednom jeziku prepoznaje se i na drugom."""
    return _both_languages(tuple(names), fold)


@lru_cache(maxsize=256)  # uvoz pita isto za svaki red
def _both_languages(names: tuple[str, ...], fold: Callable[[str], str]) -> frozenset[str]:
    wanted = {fold(n) for n in names}
    out = set(wanted)
    for sr, en in _folded_pairs(fold):
        if sr in wanted:
            out.add(en)
        if en in wanted:
            out.add(sr)
    return frozenset(out)
