"""Najčešće slani artikli (1.2.13, zahtev vlasnika): koji artikal je poslat, koliko komada i u koliko pošiljaka.

Artikal se vezuje po šifri, a ako je nema, po nazivu. Šifra se pamti uz pošiljku (`Shipment.article_codes`), pa veza
ostaje i kada se artikal preimenuje ili obriše sa spiska. Pošiljke bez zapamćene šifre dobijaju je po nazivu, ako tačno
jedan artikal ima taj naziv.

Komadi: artikli upisani po paketima broje se kako su upisani; za vrste „po komadu“ (npr. 4 gume) uzima se broj komada;
inače je artikal u pošiljci jedan komad.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from dnevnik.db.models import Article, Company, DeliveryStatus, Shipment
from dnevnik.db.session import fold_text
from dnevnik.i18n import tr
from dnevnik.services import pricing
from dnevnik.services.monthly import month_filter
from dnevnik.services.shipments import ShipmentFilter, _apply_filter
from dnevnik.services.stats import MONTHS

_TIMES = re.compile(r"(.*\S) × (\d{1,3})")  # „Ulje 4L × 2“, kako piše `pricing.article_summary`


def _parts(text: str) -> list[tuple[str, int]]:
    out = []
    for part in text.split(", "):
        match = _TIMES.fullmatch(part.strip())
        out.append((match[1], int(match[2])) if match else (part.strip(), 1))
    return [(name, n) for name, n in out if name]


def package_articles(text: str | None, old: tuple[str, ...]) -> tuple[str, ...]:
    """Artikli jedinog paketa kada se promeni samo polje Artikal. Deli se samo spisak koji je očigledan (paket je već imao
    više artikala ili piše „× 2“), jer zarez može da bude deo naziva; raniji nazivi sa zarezom ostaju celi. Kada nije
    jasno, paket ostaje bez artikala, a izveštaj tada čita samo polje (`article_lines`)."""
    if not text:
        return ()
    marked, commas = text, [name for name in dict.fromkeys(old) if ", " in name]
    for i, name in enumerate(commas):
        marked = marked.replace(name, f"\0{i}\0")
    parts = _parts(marked)
    for i, name in enumerate(commas):
        parts = [(part.replace(f"\0{i}\0", name), n) for part, n in parts]
    if len(old) > 1 or len(parts) == 1 or any(n > 1 for _name, n in parts):
        return tuple(name for name, n in parts for _ in range(n))
    return ()


def article_lines(text: str | None, packages: list[pricing.Package], count: int | None,
                  known: Callable[[str], bool]) -> dict[str, int]:
    """Artikli pošiljke i broj komada. Tekst sa više artikala se deli samo ako su svi delovi poznati artikli: zarez
    može da bude i deo jednog naziva."""
    lines: dict[str, int] = {}
    for package in packages:
        for name in package.articles:
            lines[name] = lines.get(name, 0) + 1
    if lines:
        return lines
    text = " ".join((text or "").split())
    if not text:
        return {}
    pieces = max(count or 1, 1)
    if known(text):
        return {text: pieces}
    parts = _parts(text)
    if parts != [(text, 1)] and all(known(name) for name, _n in parts):
        for name, n in parts:
            lines[name] = lines.get(name, 0) + n
        return lines
    return {text: pieces}


def codes_for(session: Session, text: str | None, packages: list[pricing.Package], chosen: dict[str, str]) -> str | None:
    """Za bazu: šifre artikala pošiljke. Šifra izabrana sa spiska ima prednost; ostale se traže po tačnom nazivu."""
    text = " ".join((text or "").split())
    names = {name for p in packages for name in p.articles}
    if not names and text:
        names = {text, *(name for name, _n in _parts(text))}
    if not names:
        return None
    found: dict[str, set[str]] = {}
    if missing := sorted(names - set(chosen)):
        for code, name in session.execute(select(Article.code, Article.name)
                                          .where(or_(Article.name.in_(missing), Article.code.in_(missing)))):
            for key in {code, name} & set(missing):
                found.setdefault(key, set()).add(code)
    codes = {**{name: next(iter(c)) for name, c in found.items() if len(c) == 1},
             **{name: code for name, code in chosen.items() if name in names}}
    return _dump(codes)


def _dump(codes: dict[str, str]) -> str | None:
    return json.dumps(codes, ensure_ascii=False, sort_keys=True) if codes else None


def split_codes(stored: str | None) -> dict[str, str]:
    try:
        return dict(json.loads(stored)) if stored else {}
    except ValueError:
        return {}


def _packages(weights: str | None, total_g: int | None, details: str | None) -> list[pricing.Package]:
    return pricing.split_packages(weights, total_g, details) if details else []


class _Links:
    """Povezuje naziv i zapamćenu šifru iz pošiljke sa artiklom (ključ je šifra malim slovima, prazno = nema je)."""

    def __init__(self, session: Session, with_stored: bool = True):
        self.fold = lru_cache(maxsize=None)(fold_text)
        self.listed = {code.lower(): (code, name)
                       for code, name in session.execute(select(Article.code, Article.name))}
        self.original = {key: code for key, (code, _name) in self.listed.items()}
        self.by_name: dict[str, set[str]] = {}
        for key, (_code, name) in self.listed.items():
            self.by_name.setdefault(self.fold(name), set()).add(key)
        self.on_list = {name: next(iter(keys)) for name, keys in self.by_name.items() if len(keys) == 1}
        if with_stored:  # šifre zapamćene uz pošiljke važe i kada artikla više nema na spisku
            for stored in session.scalars(
                    select(Shipment.article_codes).where(Shipment.article_codes.is_not(None)).distinct()):
                for name, code in split_codes(stored).items():
                    self.original.setdefault(code.lower(), code)
                    self.by_name.setdefault(self.fold(name), set()).add(self._current(name, code))

    def _current(self, name: str, code: str) -> str:
        """Šifre više nema na spisku, a isti naziv je na njemu pod drugom (npr. obrisan pa ponovo uvezen): važi nova."""
        key = code.lower()
        return key if key in self.listed else self.on_list.get(self.fold(name), key)

    def known(self, name: str) -> bool:
        return self.fold(name) in self.by_name or name.lower() in self.listed

    def key(self, name: str, codes: dict[str, str]) -> str:
        if name in codes:
            return self._current(name, codes[name])
        if name.lower() in self.listed:
            return name.lower()
        same = self.by_name.get(self.fold(name), ())
        return next(iter(same)) if len(same) == 1 else ""


def remember_codes(session: Session) -> int:
    """Pre brisanja ili izmene artikala: pošiljkama kojima šifra nije zapamćena upisuje je po nazivu, dok se još zna.
    Zapamćene šifre ne menja. Vraća broj dopunjenih pošiljaka (bez commit-a)."""
    links = _Links(session, with_stored=False)
    if not links.listed:
        return 0
    changes = []
    for sid, text, weights, total_g, details, stored in session.execute(
            select(Shipment.id, Shipment.article, Shipment.package_weights, Shipment.weight_g, Shipment.package_details,
                   Shipment.article_codes).where(or_(Shipment.article.is_not(None), Shipment.package_details.is_not(None)))):
        codes = split_codes(stored)
        lines = article_lines(text, _packages(weights, total_g, details), None, links.known)
        new = {name: links.original[key] for name in lines if name not in codes and (key := links.key(name, codes))}
        if new:
            changes.append({"id": sid, "article_codes": _dump({**codes, **new})})
    if changes:
        session.execute(update(Shipment), changes)
    return len(changes)


def change_code(session: Session, old: str, new: str) -> None:
    """Artiklu je promenjena šifra: menja se i tamo gde je zapamćena uz pošiljke (bez commit-a)."""
    changes = []
    for sid, stored in session.execute(select(Shipment.id, Shipment.article_codes)
                                       .where(Shipment.article_codes.is_not(None))):
        codes = split_codes(stored)
        if any(code.lower() == old.lower() for code in codes.values()):
            codes = {name: new if code.lower() == old.lower() else code for name, code in codes.items()}
            changes.append({"id": sid, "article_codes": _dump(codes)})
    if changes:
        session.execute(update(Shipment), changes)


@dataclass
class ArticleRow:
    code: str  # prazno = artikal bez šifre, vezan po nazivu
    name: str
    quantity: int = 0
    shipments: int = 0
    returned: int = 0  # komada u vraćenim pošiljkama


@dataclass
class ArticleReport:
    company_name: str
    period: str
    rows: list[ArticleRow]  # od najviše poslatog
    shipments: int = 0
    without_article: int = 0

    @property
    def quantity(self) -> int:
        return sum(r.quantity for r in self.rows)


def period_filter(company_id: int | None, year: int | None, month: int | None) -> ShipmentFilter:
    if year is not None and month is not None:
        return month_filter(company_id, year, month)
    return ShipmentFilter(company_id=company_id, year=year)


def article_report(session: Session, company_id: int | None = None, year: int | None = None,
                   month: int | None = None) -> ArticleReport:
    links = _Links(session)
    fold, listed = links.fold, links.listed
    company = session.get(Company, company_id) if company_id is not None else None
    report = ArticleReport(company.name if company else tr("Sve firme"),
                           tr("Sve godine") if year is None else f"{MONTHS[month - 1]} {year}." if month else f"{year}.", [])
    rows: dict[tuple[str, str], ArticleRow] = {}
    stmt = _apply_filter(select(Shipment.article, Shipment.package_weights, Shipment.weight_g, Shipment.package_details,
                                Shipment.package_type, Shipment.package_count, Shipment.article_codes,
                                Shipment.delivery_status),
                         period_filter(company_id, year, month)).order_by(Shipment.id)
    for text, weights, total_g, details, kind, count, codes_text, delivery in session.execute(stmt):
        report.shipments += 1
        lines = article_lines(text, _packages(weights, total_g, details), count if kind != pricing.PACKAGE else None,
                              links.known)
        if not lines:
            report.without_article += 1
            continue
        codes, seen = split_codes(codes_text), set()
        for name, n in lines.items():
            code = links.key(name, codes)
            key = (code, "") if code else ("", fold(name))
            row = rows.setdefault(key, ArticleRow(links.original.get(code, code), name))
            row.name = listed[code][1] if code in listed else name  # naziv sa spiska, inače iz poslednje pošiljke
            row.quantity += n
            row.shipments += key not in seen
            row.returned += n if delivery == DeliveryStatus.RETURNED.value else 0
            seen.add(key)
    report.rows = sorted(rows.values(), key=lambda r: (-r.quantity, -r.shipments, fold(r.name), r.code))
    return report


COLUMNS = [(tr("Rb."), 6), (tr("Šifra"), 16), (tr("Naziv"), 50), (tr("Poslato (kom.)"), 15), (tr("Pošiljaka"), 12),
           (tr("Vraćeno (kom.)"), 15)]


def row_values(number: int, r: ArticleRow) -> list:
    return [number, r.code, r.name, r.quantity, r.shipments, r.returned]


def export_xlsx(report: ArticleReport, path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter

    from dnevnik.services.exports import _xlsx_cell, _xlsx_line

    wb = Workbook(write_only=True)
    ws = wb.create_sheet(tr("Artikli"))
    for i, (_label, width) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A4"
    ws.append([_xlsx_cell(ws, tr("Najčešće slani artikli — {0}", report.period), bold=True, size=14)])
    ws.append([_xlsx_cell(ws, report.company_name, bold=True)])
    ws.append([_xlsx_cell(ws, label, header=True) for label, _w in COLUMNS])
    for i, r in enumerate(report.rows, start=1):
        ws.append(_xlsx_line(ws, row_values(i, r)))
    wb.save(path)
    return path
