"""Uvoz pošiljaka iz Excel-a (.xlsx): prepoznavanje kolona, provera svakog reda, provera duplikata,
pregled pre upisa i upis tek posle potvrde (sve u jednoj transakciji).

Duplikat:
- isti kurir i isti broj pošiljke kao postojeća pošiljka (ili raniji red u istom fajlu);
- bez broja pošiljke: ista firma, kurir, datum, primalac, poštarina i otkup kao postojeća pošiljka.
Postojeća pošiljka sa istim kurirom i brojem se menja samo ako korisnik to izričito izabere;
tada se menjaju samo kolone koje postoje u fajlu.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

# openpyxl se učitava u funkcijama, tek pri uvozu ili šablonu (brže pokretanje programa, FAZA 5).

from sqlalchemy import Date, func, or_, select
from sqlalchemy.orm import Session

from dnevnik.dates import DateError, format_date, parse_date
from dnevnik.db.models import Company, Courier, DeliveryStatus, PickupStatus, PostagePayer, RecipientKind, Shipment
from dnevnik.i18n import both_languages, tr
from dnevnik.money import format_amount
from dnevnik.services import ValidationError
from dnevnik.services.shipments import (
    SOURCE_IMPORT,
    ShipmentInput,
    _validate,
    create_shipment,
    shipment_to_input,
    update_shipment,
)
from dnevnik.services.tables import Progress, no_progress
from dnevnik.services.tracking import normalize_tracking


@dataclass(frozen=True)
class ImportColumn:
    field: str
    label: str
    aliases: tuple[str, ...]
    required: bool = False
    help: str = ""


IMPORT_COLUMNS: list[ImportColumn] = [
    ImportColumn("sent_date", tr("Datum slanja"), ("datum slanja", "datum"), False,
                 tr("datum kada je kurir preuzeo (dan.mesec.godina ili Excel datum); prazno = još nije preuzeta, "
                 "a uz Preuzeto = Da upisuje se današnji datum")),
    ImportColumn("company", tr("Firma"), ("firma", "firma posiljalac", "posiljalac"), False,
                 tr("naziv firme iz programa; ako kolone nema ili je prazna, koristi se firma izabrana pri uvozu")),
    ImportColumn("courier", tr("Kurir"), ("kurir", "kurirska sluzba"), True, tr("naziv kurirske službe iz programa")),
    ImportColumn("recipient_name", tr("Primalac"), ("primalac", "ime i prezime", "naziv primaoca"), True,
                 tr("ime i prezime ili naziv firme")),
    ImportColumn("recipient_kind", tr("Vrsta primaoca"), ("vrsta primaoca", "vrsta lica"), False,
                 tr("Fizičko lice ili Pravno lice (prazno = fizičko)")),
    ImportColumn("recipient_phone", tr("Telefon"), ("telefon", "telefon primaoca"), False),
    ImportColumn("address", tr("Adresa"), ("adresa",), False),
    ImportColumn("city", tr("Mesto"), ("mesto", "grad"), False),
    ImportColumn("article", tr("Artikal"), ("artikal",), False),
    ImportColumn("postage_payer", tr("Plaća poštarinu"), ("placa postarinu", "placa", "nacin placanja postarine"), False,
                 tr("Pošiljalac, Primalac ili Kurir (prazno = pošiljalac; Kurir = kasni ili greška, ne fakturiše se)")),
    ImportColumn("postage", tr("Poštarina"), ("postarina", "iznos postarine"), False,
                 tr("obavezna kada plaća pošiljalac; npr. 350,00")),
    ImportColumn("cod_amount", tr("Otkup"), ("otkup", "iznos otkupa"), False, tr("prazno ili 0 = bez otkupa")),
    ImportColumn("tracking_number", tr("Broj pošiljke"), ("broj posiljke", "broj za pracenje"), False,
                 tr("proverava se prema pravilima kurira")),
    ImportColumn("note", tr("Napomena"), ("napomena",), False),
    ImportColumn("picked_up", tr("Preuzeto"), ("preuzeto", "preuzimanje", "status preuzimanja"), False,
                 tr("Da / Kurir preuzeo ili prazno / Čeka kurira")),
    ImportColumn("delivery_status", tr("Isporuka"), ("isporuka", "status isporuke"), False,
                 tr("U transportu, Isporučena, Vraćena ili Problem sa isporukom (prazno = u transportu)")),
    ImportColumn("delivered_date", tr("Datum isporuke"), ("datum isporuke", "isporuceno dana"), False,
                 tr("samo za isporučene; prazno = ne zna se")),
]

ACTION_NEW = tr("Novo")
ACTION_UPDATE = tr("Izmena")
ACTION_DUPLICATE = tr("Duplikat")
ACTION_ERROR = tr("Greška")


def _fold(text) -> str:
    """Mala slova, bez kvačica i znakova * : — za poređenje naziva kolona i vrednosti."""
    text = str(text or "").strip().lower().replace("đ", "dj").replace("*", "").replace(":", "")
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn").strip()


@lru_cache(maxsize=1)
def _aliases() -> dict[str, str]:
    """Naziv kolone (srpski i engleski) → polje."""
    own = {_fold(a): c.field for c in IMPORT_COLUMNS for a in (c.aliases + (c.label,))}
    other = {n: c.field for c in IMPORT_COLUMNS for n in both_languages(c.aliases + (c.label,), _fold)}
    return other | own


def _is(value, *serbian: str) -> bool:
    """Da li je vrednost iz fajla jedan od ovih tekstova, na srpskom ili engleskom."""
    return _fold(value) in both_languages(serbian, _fold)


@dataclass
class ImportRow:
    row_number: int  # red u Excel-u
    action: str
    messages: list[str] = field(default_factory=list)
    data: ShipmentInput | None = None
    existing_id: int | None = None
    sent_date: date | None = None
    company: str = ""
    courier: str = ""
    recipient: str = ""
    tracking: str = ""
    postage: str = ""
    cod: str = ""


@dataclass
class ImportPreview:
    path: Path
    header_row: int
    columns: dict[str, int]  # polje → indeks kolone u fajlu
    unknown_headers: list[str]
    rows: list[ImportRow]

    def count(self, action: str) -> int:
        return sum(1 for r in self.rows if r.action == action)

    @property
    def to_write(self) -> list[ImportRow]:
        return [r for r in self.rows if r.action in (ACTION_NEW, ACTION_UPDATE)]


# Naslov zbirnog pregleda u Excel izvozu programa (od 1.1.3 „Zbirni pregled“, ranije „Zbirni finansijski pregled“).
SUMMARY_TITLES = ("zbirni pregled", "zbirni finansijski pregled", "summary")


class ImportFileError(ValueError):
    pass


# --- čitanje vrednosti ------------------------------------------------------------------
def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        return format_date(value.date())
    if isinstance(value, date):
        return format_date(value)
    return str(value).strip()


def _amount(value) -> str:
    """Iznos kao tekst za ShipmentInput. Broj iz Excel-a se pretvara preko teksta (nikad kao float)."""
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        try:
            return str(Decimal(str(value))).replace(".", ",")
        except InvalidOperation:
            return str(value)
    return str(value).strip()


def _date(value, errors: list[str], label: str = tr("Datum slanja")) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _text(value)
    if not text:
        return None
    try:
        return parse_date(text)
    except DateError as err:
        errors.append(f"{label}: {err}")
        return None


def _kind(value) -> RecipientKind:
    return RecipientKind.COMPANY if _fold(value).startswith("pravn") or _is(value, "Pravno lice", "Firma") else RecipientKind.PERSON


def _payer(value, errors: list[str]) -> PostagePayer:
    v = _fold(value)
    if not v or v.startswith("posiljalac") or _is(value, "Pošiljalac"):
        return PostagePayer.SENDER
    if v.startswith("primalac") or _is(value, "Primalac"):
        return PostagePayer.RECIPIENT
    if v.startswith("kurir") or _is(value, "Kurir"):
        return PostagePayer.COURIER
    errors.append(tr("Plaća poštarinu: nepoznata vrednost „{0}“ (Pošiljalac, Primalac ili Kurir).", value))
    return PostagePayer.SENDER


def _picked(value) -> bool:
    if isinstance(value, bool):
        return value
    v = _fold(value)
    return v in ("da", "1", "x", "true", "preuzeto", "kurir preuzeo") or _is(value, "Da", "Preuzeto", "Kurir preuzeo")


def _delivery(value, errors: list[str]) -> DeliveryStatus:
    v = _fold(value)
    if not v:
        return DeliveryStatus.IN_TRANSIT
    for status in DeliveryStatus:
        if _is(value, status.label) or v == status.value or (status == DeliveryStatus.PROBLEM and v == "problem"):
            return status
    errors.append(tr("Isporuka: nepoznat status „{0}“.", value))
    return DeliveryStatus.IN_TRANSIT


# --- pregled ----------------------------------------------------------------------------
def _find_header(ws) -> tuple[int, dict[str, int], list[str]]:
    required = {c.field for c in IMPORT_COLUMNS if c.required}
    for r_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=30, values_only=True), start=1):
        found: dict[str, int] = {}
        unknown = []
        for c_idx, value in enumerate(row):
            key = _aliases().get(_fold(value))
            if key and key not in found:
                found[key] = c_idx
            elif value not in (None, "") and _fold(value) not in ("rb", "rb.", "redni broj", "no", "no."):
                unknown.append(str(value))
        if required <= set(found):
            return r_idx, found, unknown
    names = ", ".join(c.label for c in IMPORT_COLUMNS if c.required)
    raise ImportFileError(tr("U prvih 30 redova nije pronađen red sa nazivima kolona ({0}).", names))


def preview_import(session: Session, path: Path, default_company_id: int | None,
                   update_existing: bool = False, progress: Progress = no_progress) -> ImportPreview:
    """Čita fajl i proverava svaki red; ništa ne upisuje u bazu."""
    from openpyxl import load_workbook
    path = Path(path)
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception as err:  # oštećen ili pogrešan fajl
        raise ImportFileError(tr("Fajl nije moguće otvoriti kao Excel (.xlsx): {0}", err)) from err
    try:
        ws = wb.worksheets[0]
        total = ws.max_row or 0
        header_row, columns, unknown = _find_header(ws)
        companies = {_fold(c.name): c for c in session.scalars(select(Company))}
        couriers = {_fold(c.name): c for c in session.scalars(select(Courier))}
        default_company = session.get(Company, default_company_id) if default_company_id else None
        seen: set[tuple[int, str]] = set()
        rows: list[ImportRow] = []
        for r_idx, values in enumerate(ws.iter_rows(min_row=header_row + 1, values_only=True), start=header_row + 1):
            progress(r_idx, max(total, r_idx))

            def get(key):
                i = columns.get(key)
                return values[i] if i is not None and i < len(values) else None

            if values and _fold(values[0]) in SUMMARY_TITLES:
                break  # zbirni pregled na kraju Excel izvoza programa: ispod njega nema pošiljaka
            if all(_text(get(c.field)) == "" for c in IMPORT_COLUMNS):
                continue  # prazan red
            if _fold(get("recipient_name")) == "" and _fold(get("courier")) == "" and _date(get("sent_date"), []) is None:
                continue  # npr. zbirni pregled ispod tabele izvoza
            rows.append(_check_row(session, r_idx, get, columns, companies, couriers, default_company,
                                   update_existing, seen))
        return ImportPreview(path, header_row, columns, unknown, rows)
    finally:
        wb.close()


def _check_row(session, r_idx, get, columns, companies, couriers, default_company, update_existing, seen):
    errors: list[str] = []
    sent = _date(get("sent_date"), errors)
    company_name = _text(get("company"))
    company = companies.get(_fold(company_name)) if company_name else default_company
    if company_name and company is None:
        errors.append(tr("Firma „{0}“ ne postoji u programu.", company_name))
    elif company is None:
        errors.append(tr("Firma nije navedena, a pri uvozu nije izabrana firma."))
    courier_name = _text(get("courier"))
    courier = couriers.get(_fold(courier_name))
    if courier is None:
        errors.append(tr("Kurirska služba „{0}“ ne postoji u programu.", courier_name) if courier_name
                      else tr("Kurirska služba je obavezna."))
    row = ImportRow(r_idx, ACTION_ERROR, sent_date=sent, company=company.name if company else company_name,
                    courier=courier.name if courier else courier_name, recipient=_text(get("recipient_name")),
                    tracking=_text(get("tracking_number")), postage=_amount(get("postage")), cod=_amount(get("cod_amount")))
    data = ShipmentInput(
        company_id=company.id if company else None,
        courier_id=courier.id if courier else None,
        sent_date=sent,
        recipient_name=row.recipient,
        recipient_phone=_text(get("recipient_phone")),
        recipient_kind=_kind(get("recipient_kind")),
        address=_text(get("address")),
        city=_text(get("city")),
        article=_text(get("article")),
        postage_payer=_payer(get("postage_payer"), errors),
        postage=row.postage,
        cod_amount=row.cod,
        tracking_number=row.tracking,
        note=_text(get("note")),
        picked_up=_picked(get("picked_up")),
        delivery_status=_delivery(get("delivery_status"), errors),
        delivered_date=_date(get("delivered_date"), errors, tr("Datum isporuke")),
    )
    if errors:
        row.messages = errors
        return row

    tracking, _tracking_errors = normalize_tracking(courier, row.tracking)
    existing = None
    if tracking:
        key = (courier.id, tracking)
        if key in seen:
            row.action, row.messages = ACTION_DUPLICATE, [tr("Isti kurir i broj pošiljke već postoje ranije u fajlu.")]
            return row
        seen.add(key)
        existing = session.scalar(select(Shipment).where(
            Shipment.courier_id == courier.id, Shipment.tracking_number == tracking, Shipment.is_deleted.is_(False)))
    if existing is not None:
        if not update_existing:
            row.action = ACTION_DUPLICATE
            row.messages = [tr("Pošiljka {0} ({1}) već postoji — preskače se.", tracking, courier.name)]
            row.existing_id = existing.id
            return row
        current = shipment_to_input(session, existing.id)
        data = _merge(current, data, columns)
        kept = [label for field, label in ((c.field, c.label) for c in IMPORT_COLUMNS)
                if field in ("recipient_phone", "address", "city") and field not in columns and getattr(current, field)]
        if kept and _other_recipient(current, data):
            row.messages = [tr("Primalac je promenjen, a iz fajla se ne uvozi: {0}. Ostaje podatak ranijeg primaoca — proverite.",
                               ", ".join(kept))]
        row.existing_id = existing.id
    elif not tracking and (same := _same_shipment(session, data)) is not None:
        row.action = ACTION_DUPLICATE
        if data.sent_date is None and same.sent_date is not None:
            row.messages = [tr("Red nema datum slanja, a pošiljka sa istom firmom, kurirom, primaocem i iznosima je već uneta "
                               "{0} — preskače se. Ako je ovo nova pošiljka, upišite joj datum slanja.",
                               format_date(same.created_at.date()))]
            return row
        row.messages = [tr("Pošiljka sa istim datumom, firmom, kurirom, primaocem i iznosima već postoji — preskače se.")]
        return row
    try:
        _validate(session, data, existing)
    except ValidationError as err:
        row.messages = err.errors
        return row
    row.data = data
    row.action = ACTION_UPDATE if existing is not None else ACTION_NEW
    return row


def _other_recipient(current: ShipmentInput, new: ShipmentInput) -> bool:
    return new.recipient_name.strip().lower() != current.recipient_name.strip().lower()


def _merge(current: ShipmentInput, new: ShipmentInput, columns: dict[str, int]) -> ShipmentInput:
    """Izmena postojeće pošiljke: menjaju se samo kolone koje postoje u fajlu."""
    mapping = {"company": "company_id", "courier": "courier_id"}
    changes = {}
    for key in columns:
        attr = mapping.get(key, key)
        if key == "company" and new.company_id is None:
            continue
        changes[attr] = getattr(new, attr)
    merged = replace(current, **changes)
    if _other_recipient(current, merged):
        merged.recipient_pib = ""  # PIB je pripadao ranijem primaocu, a fajl nema kolonu PIB
    merged.recipient_id = None if "recipient_name" in columns or "recipient_phone" in columns else current.recipient_id
    return merged


def _same_shipment(session: Session, data: ShipmentInput) -> Shipment | None:
    """Ista pošiljka već uneta (za redove bez broja). Preuzeta bez datuma slanja pri upisu dobija datum tog dana ili raniji
    datum isporuke (`sent_on_pickup`), pa se takav red poredi sa pošiljkama kojima je datum slanja tako nastao."""
    from dnevnik.money import parse_amount, MoneyError

    try:
        postage = parse_amount(data.postage) if data.postage.strip() else None
        cod = parse_amount(data.cod_amount) if data.cod_amount.strip() else Decimal("0.00")
    except MoneyError:
        return None
    sent = Shipment.sent_date == data.sent_date
    if data.sent_date is None and data.picked_up:
        created = func.date(Shipment.created_at, type_=Date)
        sent = or_(sent, Shipment.sent_date == func.min(created, func.coalesce(Shipment.delivered_date, created), type_=Date))
    return session.scalars(select(Shipment).where(
        Shipment.is_deleted.is_(False), Shipment.company_id == data.company_id, Shipment.courier_id == data.courier_id,
        sent, func.lower(Shipment.recipient_name) == data.recipient_name.strip().lower(),
        Shipment.cod_amount == cod,
        Shipment.postage.is_(None) if postage is None else Shipment.postage == postage,
    ).order_by(Shipment.id.desc()).limit(1)).first()


# --- upis -------------------------------------------------------------------------------
@dataclass
class ImportResult:
    created: int
    updated: int
    skipped: int


def run_import(session: Session, preview: ImportPreview, progress: Progress = no_progress) -> ImportResult:
    """Upisuje redove „Novo“ i „Izmena“ u jednoj transakciji; ako bilo koji red ne prođe, ništa se ne upisuje."""
    created = updated = 0
    try:
        rows = preview.to_write
        for done, row in enumerate(rows):
            progress(done, len(rows))
            try:
                if row.action == ACTION_NEW:
                    create_shipment(session, row.data, commit=False)
                    created += 1
                else:
                    update_shipment(session, row.existing_id, row.data, commit=False, source=SOURCE_IMPORT)
                    updated += 1
            except ValidationError as err:
                raise ValidationError([tr("Red {0}: ", row.row_number) + " ".join(err.errors),
                                       tr("Uvoz je prekinut i ništa nije upisano.")]) from err
        session.commit()
    except Exception:
        session.rollback()
        raise
    return ImportResult(created, updated, len(preview.rows) - created - updated)


# --- šablon -----------------------------------------------------------------------------
def export_import_template(session: Session, path: Path) -> Path:
    """Prazan šablon za uvoz (bez primera podataka) i list „Uputstvo“ sa dozvoljenim vrednostima."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    path = Path(path)
    wb = Workbook()
    ws = wb.active
    ws.title = tr("Pošiljke")
    for idx, c in enumerate(IMPORT_COLUMNS, start=1):
        cell = ws.cell(row=1, column=idx, value=c.label + (" *" if c.required else ""))
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3A5F")
        ws.column_dimensions[get_column_letter(idx)].width = max(12, len(c.label) + 6)
    ws.freeze_panes = "A2"
    help_ws = wb.create_sheet(tr("Uputstvo"))
    help_ws.column_dimensions["A"].width = 20
    help_ws.column_dimensions["B"].width = 90
    help_ws.append([tr("Uvoz pošiljaka — uputstvo")])
    help_ws["A1"].font = Font(bold=True, size=13)
    help_ws.append([tr("Popunite list „Pošiljke“ od drugog reda. Kolone sa * su obavezne. Redosled kolona nije važan;"
                    " program prepoznaje kolone po nazivu (radi i sa fajlom iz Excel izvoza programa).")])
    help_ws.append([])
    help_ws.append([tr("Kolona"), tr("Opis")])
    for c in IMPORT_COLUMNS:
        help_ws.append([c.label + (" *" if c.required else ""), c.help])
    help_ws.append([])
    help_ws.append([tr("Firme u programu"), ", ".join(c.name for c in session.scalars(select(Company).order_by(Company.name)))])
    help_ws.append([tr("Kurirske službe"), ", ".join(c.name for c in session.scalars(select(Courier).order_by(Courier.id)))])
    help_ws.append([])
    help_ws.append([tr("Duplikati"), tr("Pošiljka sa istim kurirom i brojem pošiljke koja već postoji se preskače, osim ako"
                    " pri uvozu izaberete „Izmeni postojeće pošiljke“. Pre upisa program prikazuje pregled svih redova.")])
    from dnevnik.services.exports import no_formulas

    no_formulas(wb)
    wb.save(path)
    return path


def amount_text(text: str) -> str:
    """Za prikaz u pregledu (1250,5 → 1.250,50); neispravan iznos ostaje kakav je."""
    from dnevnik.money import MoneyError, parse_amount

    try:
        return format_amount(parse_amount(text)) if text else ""
    except MoneyError:
        return text
