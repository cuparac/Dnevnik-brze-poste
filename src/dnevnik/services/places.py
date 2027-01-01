"""Predlozi za polje „Mesto“: poštanski brojevi pošta u Srbiji i mesta koja je korisnik već upisivao.

Spisak poštanskih brojeva je iz zvaničnog spiska pošta Pošte Srbije (resources/postanski_brojevi.csv, pravi ga
packaging/postanski_brojevi.py). U spisku su brojevi pošta (npr. 21101 Novi Sad), pa neki gradovi nemaju broj
koji se obično piše za ceo grad (21000); zato se prvo nude mesta iz ranijih pošiljaka i primalaca — kad se jednom
upiše „21000 Novi Sad“, program ga posle nudi.
"""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import func, select, union_all
from sqlalchemy.orm import Session

from dnevnik.db.models import Recipient, Shipment
from dnevnik.db.session import fold_text, sql_fold
from dnevnik.paths import resource_dir

MIN_CHARS = 2


@lru_cache(maxsize=1)
def postal_codes() -> tuple[tuple[str, str], ...]:
    """(poštanski broj, mesto) iz zvaničnog spiska; učitava se jednom, pri prvom predlogu."""
    path = resource_dir() / "resources" / "postanski_brojevi.csv"
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or line.startswith("postanski_broj;"):
            continue
        code, place = line.split(";", 1)
        rows.append((code, place))
    return tuple(rows)


def _matches(folded_text: str, entry: str) -> int | None:
    """Rang poklapanja (manji = bolji) ili None: broj ili mesto počinje ukucanim, pa reč u nazivu počinje njime."""
    folded = fold_text(entry)
    code, _, place = folded.partition(" ")
    if folded.startswith(folded_text) or (place and place.startswith(folded_text)):
        return 0
    if any(word.startswith(folded_text) for word in place.replace("-", " ").split()):
        return 1
    return None


def used_places(session: Session, text: str, limit: int) -> list[str]:
    """Mesta iz ranijih pošiljaka i primalaca koja sadrže ukucani tekst, najčešća prva."""
    folded = fold_text(text)
    cities = union_all(
        select(Shipment.city.label("city")).where(Shipment.is_deleted.is_(False), Shipment.city.is_not(None)),
        select(Recipient.city.label("city")).where(Recipient.city.is_not(None)),
    ).subquery()
    stmt = (select(cities.c.city, func.count().label("n"))
            .where(sql_fold(cities.c.city).contains(folded, autoescape=True))
            .group_by(cities.c.city)
            .order_by(func.count().desc(), cities.c.city)
            .limit(limit * 4))
    rows = [(city.strip(), n) for city, n in session.execute(stmt) if city and city.strip()]
    ranked = [(rank, -n, city) for city, n in rows if (rank := _matches(folded, city)) is not None]
    return [city for _r, _n, city in sorted(ranked)][:limit]


def suggest_places(session: Session, text: str, limit: int = 8) -> list[str]:
    """Predlozi za „Mesto“ u obliku „16000 Leskovac“: prvo ranije upisana mesta, pa zvanični spisak."""
    text = (text or "").strip()
    if len(text) < MIN_CHARS:
        return []
    folded = fold_text(text)
    result = used_places(session, text, limit)
    seen = {fold_text(c) for c in result}
    listed = []
    for code, place in postal_codes():
        entry = f"{code} {place}"
        rank = _matches(folded, entry)
        if rank is not None and fold_text(entry) not in seen:
            listed.append((rank, code, entry))
    for _rank, _code, entry in sorted(listed):
        if len(result) >= limit:
            break
        result.append(entry)
    return result
