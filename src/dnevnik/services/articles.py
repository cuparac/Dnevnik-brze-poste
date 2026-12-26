"""Spisak artikala (šifra, naziv, težina) i uvoz artikala iz Excel/CSV fajla (zahtev vlasnika 2026-12-10).

Pri unosu pošiljke artikal se bira po šifri ili nazivu; ako artikal ima težinu, za pojedinačni paket se doda
paket te težine. Pošiljka čuva naziv artikla kao tekst.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from dnevnik.db.models import Article
from dnevnik.db.session import fold_text, sql_fold
from dnevnik.i18n import tr
from dnevnik.services import ValidationError
from dnevnik.services.article_stats import change_code, remember_codes
from dnevnik.services.pricing import format_weight, parse_weight
from dnevnik.services.tables import WRITE_BATCH, ImportField, Progress, Table, no_progress, save_template

ACTION_NEW = tr("Novo")
ACTION_UPDATE = tr("Izmena")
ACTION_SAME = tr("Bez izmene")
ACTION_ERROR = tr("Greška")

FIELDS = [
    ImportField("code", tr("Šifra"), True, ("sifra", "šifra artikla", "sifra artikla", "code", "kod", "id artikla",
                                        "artikal sifra", "kataloski broj", "kat. broj", "sku"),
                tr("Šifra artikla (jedinstvena). Po njoj se artikal bira pri unosu pošiljke.")),
    ImportField("name", tr("Naziv"), True, ("naziv artikla", "artikal", "naziv proizvoda", "proizvod", "opis",
                                        "name", "roba", "naziv robe"),
                tr("Naziv artikla; upisuje se u polje Artikal pošiljke.")),
    ImportField("weight", tr("Težina (kg)"), False, ("tezina", "težina", "masa", "kg", "tezina kg", "neto tezina",
                                                 "bruto tezina", "weight"),
                tr("Nije obavezno. Težina u kg (npr. 2,5); ako je upisana, izbor artikla doda paket te težine.")),
]


@dataclass
class ArticleInput:
    code: str
    name: str
    weight: str = ""


def _values(data: ArticleInput) -> dict:
    errors = []
    code = (data.code or "").strip()
    name = (data.name or "").strip()
    if not code:
        errors.append(tr("Šifra artikla je obavezna."))
    elif len(code) > 50:
        errors.append(tr("Šifra artikla može imati najviše 50 znakova."))
    if not name:
        errors.append(tr("Naziv artikla je obavezan."))
    elif len(name) > 200:
        errors.append(tr("Naziv artikla može imati najviše 200 znakova."))
    weight_g = None
    if (data.weight or "").strip():
        try:
            weight_g = parse_weight(data.weight)
        except ValueError as err:
            errors.append(tr("Težina: {0}", err))
    if errors:
        raise ValidationError(errors)
    return dict(code=code, name=name, weight_g=weight_g)


def _find_code(session: Session, code: str) -> Article | None:
    return session.scalars(select(Article).where(func.lower(Article.code) == code.strip().lower())).first()


def create_article(session: Session, data: ArticleInput) -> Article:
    values = _values(data)
    if _find_code(session, values["code"]) is not None:
        raise ValidationError([tr("Artikal sa šifrom „{0}“ već postoji.", values['code'])])
    article = Article(**values)
    session.add(article)
    session.commit()
    return article


def update_article(session: Session, article_id: int, data: ArticleInput) -> Article:
    article = session.get(Article, article_id)
    if article is None:
        raise ValidationError([tr("Artikal ne postoji.")])
    values = _values(data)
    other = _find_code(session, values["code"])
    if other is not None and other.id != article_id:
        raise ValidationError([tr("Artikal sa šifrom „{0}“ već postoji.", values['code'])])
    old_code = article.code
    if (old_code, article.name) != (values["code"], values["name"]):  # veza sa ranijim pošiljkama ostaje
        remember_codes(session)
    for key, value in values.items():
        setattr(article, key, value)
    if old_code != values["code"]:
        change_code(session, old_code, values["code"])
    session.commit()
    return article


def delete_article(session: Session, article_id: int) -> None:
    """Brisanje iz spiska; pošiljke sa tim artiklom ostaju iste (naziv je u pošiljci)."""
    article = session.get(Article, article_id)
    if article is not None:
        remember_codes(session)
        session.delete(article)
        session.commit()


def delete_articles(session: Session, article_ids: list[int] | None) -> int:
    """Briše izabrane artikle, ili ceo spisak (None). Pošiljke ostaju iste, a naziv i šifra
    ostaju zapamćeni uz njih (`remember_codes`). Vraća broj obrisanih."""
    remember_codes(session)
    if article_ids is None:
        deleted = session.execute(delete(Article)).rowcount
    else:
        deleted = sum(session.execute(delete(Article).where(Article.id.in_(article_ids[i:i + 500]))).rowcount
                      for i in range(0, len(article_ids), 500))
    session.commit()
    return deleted


def article_to_input(a: Article) -> ArticleInput:
    return ArticleInput(a.code, a.name, format_weight(a.weight_g))


def search_articles(session: Session, text: str = "", limit: int | None = 20) -> list[Article]:
    """Pretraga po šifri i nazivu. Prvo tačna šifra, pa šifre koje počinju upisanim tekstom, pa nazivi."""
    stmt = select(Article)
    text = (text or "").strip()
    if text:
        folded = fold_text(text)
        code = func.lower(Article.code)
        stmt = stmt.where(or_(code.like(f"%{text.lower()}%"), sql_fold(Article.name).like(f"%{folded}%")))
        stmt = stmt.order_by((code == text.lower()).desc(), code.like(f"{text.lower()}%").desc(),
                             sql_fold(Article.name).like(f"{folded}%").desc(), Article.code)
    else:
        stmt = stmt.order_by(Article.code)
    if limit:
        stmt = stmt.limit(limit)
    return list(session.scalars(stmt))


def find_by_code(session: Session, code: str) -> Article | None:
    return _find_code(session, code) if (code or "").strip() else None


def article_label(a: Article) -> str:
    """Tekst predloga: „šifra — naziv (2,5 kg)“."""
    weight = f" ({format_weight(a.weight_g)} kg)" if a.weight_g else ""
    return f"{a.code} — {a.name}{weight}"


def count_articles(session: Session) -> int:
    return session.scalar(select(func.count(Article.id))) or 0


# --- uvoz ----------------------------------------------------------------------------------
@dataclass
class ImportItem:
    row_number: int
    action: str
    values: dict[str, str]
    messages: list[str] = field(default_factory=list)


@dataclass
class ImportPreview:
    items: list[ImportItem]

    def count(self, action: str) -> int:
        return sum(1 for i in self.items if i.action == action)

    @property
    def to_write(self) -> list[ImportItem]:
        return [i for i in self.items if i.action in (ACTION_NEW, ACTION_UPDATE)]


def _get(table_row: list[str], mapping: dict[str, int | None], key: str) -> str:
    idx = mapping.get(key)
    return table_row[idx].strip() if idx is not None and idx < len(table_row) else ""


def preview_articles(session: Session, table: Table, mapping: dict[str, int | None],
                     progress: Progress = no_progress) -> ImportPreview:
    """Svaki red: novo, izmena (ista šifra, drugi naziv/težina), bez izmene ili greška. U bazu se ne upisuje."""
    existing = {a.code.lower(): a for a in session.scalars(select(Article))}
    seen: set[str] = set()
    items = []
    for done, (number, row) in enumerate(zip(table.row_numbers, table.rows)):
        progress(done, len(table.rows))
        values = {f.key: _get(row, mapping, f.key) for f in FIELDS}
        if mapping.get("weight") is None:
            values.pop("weight")
        try:
            clean = _values(ArticleInput(values["code"], values["name"], values.get("weight", "")))
        except ValidationError as err:
            items.append(ImportItem(number, ACTION_ERROR, values, err.errors))
            continue
        key = clean["code"].lower()
        if key in seen:
            items.append(ImportItem(number, ACTION_ERROR, values, [tr("šifra se ponavlja u fajlu")]))
            continue
        seen.add(key)
        old = existing.get(key)
        if old is None:
            items.append(ImportItem(number, ACTION_NEW, values))
            continue
        weight_g = clean["weight_g"] if "weight" in values else old.weight_g
        if (old.name, old.weight_g) == (clean["name"], weight_g):
            items.append(ImportItem(number, ACTION_SAME, values))
        else:
            items.append(ImportItem(number, ACTION_UPDATE, values, [tr("naziv/težina se menja prema fajlu")]))
    return ImportPreview(items)


def apply_articles(session: Session, preview: ImportPreview, progress: Progress = no_progress) -> tuple[int, int]:
    """Upisuje nove artikle i izmene postojećih (iste šifre). Vraća (novih, izmenjenih).

    Postojeći artikli se pročitaju jednom: pretraga baze za svaki red je kod 12.000 artikala trajala minutima."""
    existing = {a.code.lower(): a for a in session.scalars(select(Article).order_by(Article.id.desc()))}
    new = updated = 0
    rows = preview.to_write
    if any(item.action == ACTION_UPDATE for item in rows):  # uvoz menja nazive: prvo zapamti šifre uz pošiljke
        remember_codes(session)
    for done, item in enumerate(rows, start=1):
        values = item.values
        clean = _values(ArticleInput(values["code"], values["name"], values.get("weight", "")))
        key = clean["code"].lower()
        old = existing.get(key)
        if old is None:
            existing[key] = article = Article(**clean)
            session.add(article)
            new += 1
        else:
            old.name = clean["name"]
            if "weight" in values:  # bez kolone težine u fajlu težina ostaje
                old.weight_g = clean["weight_g"]
            updated += 1
        if done % WRITE_BATCH == 0:
            session.flush()
            progress(done, len(rows))
    session.commit()
    return new, updated


def export_template(path: Path) -> Path:
    return save_template(path, tr("Artikli"), FIELDS, tr("Uvoz artikala — uputstvo"), [
        tr("Popunite list „Artikli“ od drugog reda, jedan artikal u redu. Kolone sa * su obavezne."),
        tr("Može se uvesti i drugi Excel (.xlsx, .xls) ili CSV fajl: posle izbora fajla birate koja kolona fajla je"
        " šifra, naziv i težina."),
        tr("Artikal čija šifra već postoji dobija naziv i težinu iz fajla."),
    ])
