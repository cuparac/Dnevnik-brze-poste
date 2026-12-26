"""Uvoz primalaca (partnera) iz Excel/CSV fajla (zahtev vlasnika 2026-12-10).

Postojeći primalac se ne duplira: isti PIB, ili isto ime i isti telefon. Postojećem primaocu se popune samo
prazna polja iz fajla; podaci koji su već upisani u programu ostaju (odluka vlasnika 2026-12-10).
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from dnevnik.db.models import Recipient, RecipientKind
from dnevnik.i18n import both_languages, tr
from dnevnik.services import ValidationError
from dnevnik.services.articles import ImportItem, ImportPreview, _get
from dnevnik.services.recipients import RecipientInput, _fields, phone_digits
from dnevnik.services.tables import WRITE_BATCH, ImportField, Progress, Table, fold, no_progress, save_template

ACTION_NEW = tr("Novo")
ACTION_FILL = tr("Dopuna")
ACTION_SAME = tr("Postoji")
ACTION_ERROR = tr("Greška")

FIELDS = [
    ImportField("name", tr("Naziv / ime i prezime"), True,
                ("naziv", "ime i prezime", "ime", "partner", "naziv partnera", "kupac", "naziv kupca", "primalac",
                 "firma", "komitent", "naziv komitenta", "name", "full name", "company name"),
                tr("Naziv firme ili ime i prezime.")),
    ImportField("kind", tr("Vrsta lica"), False, ("vrsta", "tip", "tip lica", "vrsta primaoca", "fizicko/pravno"),
                tr("„Fizičko lice“ ili „Pravno lice“. Ako je prazno: pravno lice kada je upisan PIB, inače fizičko.")),
    ImportField("pib", "PIB", False, ("pib", "poreski broj", "poreski identifikacioni broj", "tax id"),
                tr("9 cifara.")),
    ImportField("mb", tr("Matični broj"), False, ("mb", "maticni broj", "mat. broj", "maticni br"), tr("8 cifara.")),
    ImportField("phone", tr("Telefon"), False, ("telefon", "tel", "tel.", "mobilni", "mob", "broj telefona", "phone"),
                ""),
    ImportField("phone2", tr("Dodatni telefon"), False, ("telefon 2", "telefon2", "drugi telefon", "fiksni"), ""),
    ImportField("address", tr("Adresa"), False, ("adresa", "ulica", "ulica i broj", "adresa isporuke", "address"),
                ""),
    ImportField("city", tr("Mesto"), False, ("mesto", "grad", "opstina", "postanski broj i mesto", "ptt i mesto",
                                         "city"),
                tr("Npr. „16000 Leskovac“.")),
    ImportField("note", tr("Napomena"), False, ("napomena", "komentar", "opis", "note"), ""),
]

_FILL = ("pib", "registration_number", "phone", "phone2", "address", "city", "note")


def _kind(text: str, pib: str) -> RecipientKind:
    folded = fold(text)
    if folded.startswith("pravn") or folded in ("p", "pl", "firma", "company") or folded in both_languages(["Pravno lice"], fold):
        return RecipientKind.COMPANY
    if folded.startswith("fizi") or folded in ("f", "fl", "person") or folded in both_languages(["Fizičko lice"], fold):
        return RecipientKind.PERSON
    return RecipientKind.COMPANY if pib.strip() else RecipientKind.PERSON


def _input(values: dict[str, str]) -> RecipientInput:
    return RecipientInput(
        name=values.get("name", ""), kind=_kind(values.get("kind", ""), values.get("pib", "")),
        pib=values.get("pib", ""), registration_number=values.get("mb", ""), phone=values.get("phone", ""),
        phone2=values.get("phone2", ""), address=values.get("address", ""), city=values.get("city", ""),
        note=values.get("note", ""),
    )


class _Index:
    """Postojeći primaoci po PIB-u i po (ime, cifre telefona) — brzo i za hiljade redova."""

    def __init__(self, session: Session):
        self.by_pib: dict[str, Recipient] = {}
        self.by_name_phone: dict[tuple[str, str], Recipient] = {}
        for r in session.scalars(select(Recipient).order_by(Recipient.id)):
            self.add(r)

    def add(self, r: Recipient) -> None:
        if r.pib:
            self.by_pib.setdefault(r.pib, r)
        self.by_name_phone.setdefault((fold(r.name), phone_digits(r.phone)), r)

    def find(self, clean: dict) -> Recipient | None:
        if clean["pib"] and clean["pib"] in self.by_pib:
            return self.by_pib[clean["pib"]]
        return self.by_name_phone.get((fold(clean["name"]), phone_digits(clean["phone"])))


def _missing(old: Recipient, clean: dict) -> list[str]:
    return [k for k in _FILL if clean.get(k) and not getattr(old, k)]


def preview_recipients(session: Session, table: Table, mapping: dict[str, int | None],
                       progress: Progress = no_progress) -> ImportPreview:
    index = _Index(session)
    seen: set[tuple] = set()
    items = []
    for done, (number, row) in enumerate(zip(table.row_numbers, table.rows)):
        progress(done, len(table.rows))
        values = {f.key: _get(row, mapping, f.key) for f in FIELDS}
        try:
            clean = _fields(_input(values))
        except ValidationError as err:
            items.append(ImportItem(number, ACTION_ERROR, values, err.errors))
            continue
        key = (clean["pib"],) if clean["pib"] else (fold(clean["name"]), phone_digits(clean["phone"]))
        if key in seen:
            items.append(ImportItem(number, ACTION_ERROR, values, [tr("isti primalac se ponavlja u fajlu")]))
            continue
        seen.add(key)
        old = index.find(clean)
        if old is None:
            items.append(ImportItem(number, ACTION_NEW, values))
        elif _missing(old, clean):
            names = {"pib": "PIB", "registration_number": tr("matični broj"), "phone": tr("telefon"),
                     "phone2": tr("dodatni telefon"), "address": tr("adresa"), "city": tr("mesto"), "note": tr("napomena")}
            items.append(ImportItem(number, ACTION_FILL, values,
                                    [tr("postoji „{0}“ — dopunjuje se: ", old.name)
                                     + ", ".join(names[k] for k in _missing(old, clean))]))
        else:
            items.append(ImportItem(number, ACTION_SAME, values, [tr("već postoji: „{0}“", old.name)]))
    return ImportPreview(items)


def apply_recipients(session: Session, preview: ImportPreview,
                     progress: Progress = no_progress) -> tuple[int, int]:
    """Upisuje nove primaoce i dopunjuje prazna polja postojećih. Vraća (novih, dopunjenih)."""
    index = _Index(session)
    new = filled = 0
    rows = [i for i in preview.items if i.action in (ACTION_NEW, ACTION_FILL)]
    for done, item in enumerate(rows, start=1):
        if done % WRITE_BATCH == 0:
            session.flush()
            progress(done, len(rows))
        clean = _fields(_input(item.values))
        old = index.find(clean)
        if old is None:
            r = Recipient(**clean)
            session.add(r)
            index.add(r)
            new += 1
        else:
            changed = _missing(old, clean)
            for key in changed:
                setattr(old, key, clean[key])
            if changed:
                if "pib" in changed and old.kind == RecipientKind.PERSON.value and clean["kind"] == "pravno":
                    old.kind = clean["kind"]
                index.add(old)
                filled += 1
    session.commit()
    return new, filled


def export_template(path: Path) -> Path:
    return save_template(path, tr("Primaoci"), FIELDS, tr("Uvoz primalaca (partnera) — uputstvo"), [
        tr("Popunite list „Primaoci“ od drugog reda, jedan primalac u redu. Kolona sa * je obavezna."),
        tr("Može se uvesti i drugi Excel (.xlsx, .xls) ili CSV fajl (npr. spisak kupaca iz knjigovodstvenog programa):"
        " posle izbora fajla birate koja kolona fajla odgovara kom podatku."),
        tr("Primalac koji već postoji (isti PIB, ili isto ime i telefon) se ne duplira: popune mu se samo prazna polja."),
    ])
