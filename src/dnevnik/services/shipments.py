"""Pošiljke: unos, izmena, kopiranje, brisanje, ručni statusi sa istorijom, pregled sa filterima, zbirovi."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Integer, Select, extract, func, or_, select
from sqlalchemy.orm import Session

from dnevnik.db.models import (
    Company,
    Courier,
    DeliveryStatus,
    PickupStatus,
    PostagePayer,
    RecipientKind,
    Shipment,
    StatusChange,
    StatusKind,
)
from dnevnik.money import ZERO, MoneyError, format_amount, from_para, parse_amount
from dnevnik.services import ValidationError
from dnevnik.services.recipients import _sql_digits, phone_digits, resolve_recipient
from dnevnik.services.tracking import compact, normalize_tracking


@dataclass
class ShipmentInput:
    company_id: int | None
    courier_id: int | None
    sent_date: date | None
    recipient_name: str
    recipient_phone: str = ""
    article: str = ""
    postage_payer: PostagePayer = PostagePayer.SENDER
    postage: str = ""
    cod_amount: str = ""
    tracking_number: str = ""
    recipient_id: int | None = None
    recipient_kind: RecipientKind = RecipientKind.PERSON
    address: str = ""
    city: str = ""
    note: str = ""
    picked_up: bool = False
    delivery_status: DeliveryStatus = DeliveryStatus.IN_TRANSIT


# Posebne vrednosti filtera isporuke (pored pojedinačnih statusa).
NOT_DELIVERED = "neisporucene"


@dataclass
class ShipmentFilter:
    """None znači „bez ograničenja“ (npr. company_id=None je „Sve firme“)."""

    company_id: int | None = None
    year: int | None = None
    search: str = ""
    date_from: date | None = None
    date_to: date | None = None
    courier_id: int | None = None
    picked_up: bool | None = None
    delivery: str | None = None  # vrednost DeliveryStatus ili NOT_DELIVERED
    postage_payer: str | None = None
    with_cod: bool | None = None
    recipient_id: int | None = None


# Unapred definisani pregledi (FAZA 1: statusi preuzimanja i isporuke; finansijski pregledi su FAZA 2).
PRESET_VIEWS: list[tuple[str, dict]] = [
    ("Sve pošiljke", {}),
    ("Čekaju preuzimanje", {"picked_up": False}),
    ("U transportu", {"delivery": DeliveryStatus.IN_TRANSIT.value}),
    ("Nisu isporučene", {"delivery": NOT_DELIVERED}),
]


@dataclass(slots=True)
class ShipmentRow:
    id: int
    created_at: datetime
    sent_date: date
    company_name: str
    courier_name: str
    recipient_name: str
    recipient_phone: str | None
    article: str | None
    postage_payer: str
    postage: Decimal | None
    cod_amount: Decimal
    tracking_number: str | None
    picked_up: bool
    delivery_status: str
    recipient_kind: str | None
    address: str | None
    city: str | None
    note: str | None


@dataclass
class Totals:
    count: int = 0
    postage_sender: Decimal = field(default_factory=lambda: ZERO)
    cod_total: Decimal = field(default_factory=lambda: ZERO)


@dataclass
class HistoryEntry:
    changed_at: datetime
    kind: str
    old_label: str
    new_label: str
    source: str


SORT_COLUMNS = {
    "id": Shipment.id,
    "created_at": Shipment.created_at,
    "sent_date": Shipment.sent_date,
    "company_name": Company.name,
    "courier_name": Courier.name,
    "recipient_name": Shipment.recipient_name,
    "recipient_phone": Shipment.recipient_phone,
    "article": Shipment.article,
    "postage_payer": Shipment.postage_payer,
    "postage": Shipment.postage,
    "cod_amount": Shipment.cod_amount,
    "tracking_number": Shipment.tracking_number,
    "picked_up": Shipment.picked_up,
    "delivery_status": Shipment.delivery_status,
    "recipient_kind": Shipment.recipient_kind,
    "address": Shipment.address,
    "city": Shipment.city,
    "note": Shipment.note,
}


def _optional_amount(text: str, label: str, errors: list[str]) -> Decimal | None:
    if not (text or "").strip():
        return None
    try:
        amount = parse_amount(text)
    except MoneyError:
        errors.append(f"{label}: neispravan iznos.")
        return None
    if amount < 0:
        errors.append(f"{label}: iznos ne može biti negativan.")
        return None
    return amount


def _clean(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def _validate(session: Session, data: ShipmentInput, existing: Shipment | None) -> dict:
    errors: list[str] = []
    company = session.get(Company, data.company_id) if data.company_id else None
    if company is None:
        errors.append("Firma pošiljalac je obavezna.")
    elif company.is_archived and (existing is None or existing.company_id != company.id):
        errors.append("Izabrana firma je arhivirana i ne može se koristiti za nove pošiljke.")
    courier = session.get(Courier, data.courier_id) if data.courier_id else None
    if courier is None:
        errors.append("Kurirska služba je obavezna.")
    if data.sent_date is None:
        errors.append("Datum slanja je obavezan.")
    if not (data.recipient_name or "").strip():
        errors.append("Primalac je obavezan.")
    postage = _optional_amount(data.postage, "Poštarina", errors)
    cod = _optional_amount(data.cod_amount, "Otkup", errors)
    if data.postage_payer == PostagePayer.SENDER and postage is None and not errors:
        errors.append("Poštarina je obavezna kada je plaća pošiljalac.")
    tracking, tracking_errors = normalize_tracking(courier, data.tracking_number)
    errors += tracking_errors
    if errors:
        raise ValidationError(errors)
    return dict(
        company_id=company.id,
        courier_id=courier.id,
        sent_date=data.sent_date,
        recipient_name=data.recipient_name.strip(),
        recipient_phone=_clean(data.recipient_phone),
        recipient_kind=RecipientKind(data.recipient_kind).value,
        address=_clean(data.address),
        city=_clean(data.city),
        article=_clean(data.article),
        postage_payer=PostagePayer(data.postage_payer).value,
        postage=postage,
        cod_amount=cod if cod is not None else ZERO,
        tracking_number=tracking,
        note=_clean(data.note),
    )


def _link_recipient(session: Session, data: ShipmentInput, values: dict) -> int:
    recipient = resolve_recipient(
        session, data.recipient_id, values["recipient_name"], values["recipient_phone"] or "",
        RecipientKind(data.recipient_kind), values["address"] or "", values["city"] or "",
    )
    session.flush()
    return recipient.id


def create_shipment(session: Session, data: ShipmentInput) -> Shipment:
    """Čuva novu pošiljku odmah u bazu; novi primalac se automatski dodaje u bazu primalaca."""
    values = _validate(session, data, None)
    values["recipient_id"] = _link_recipient(session, data, values)
    shipment = Shipment(
        **values,
        created_at=datetime.now(),
        picked_up=bool(data.picked_up),
        delivery_status=DeliveryStatus(data.delivery_status).value,
        is_deleted=False,
    )
    session.add(shipment)
    session.commit()
    return shipment


def _get_active(session: Session, shipment_id: int) -> Shipment:
    shipment = session.get(Shipment, shipment_id)
    if shipment is None or shipment.is_deleted:
        raise ValidationError(["Pošiljka ne postoji ili je obrisana."])
    return shipment


def update_shipment(session: Session, shipment_id: int, data: ShipmentInput) -> Shipment:
    """Izmena pošiljke; promene statusa preuzimanja i isporuke se upisuju u istoriju."""
    shipment = _get_active(session, shipment_id)
    values = _validate(session, data, shipment)
    values["recipient_id"] = _link_recipient(session, data, values)
    for key, value in values.items():
        setattr(shipment, key, value)
    shipment.updated_at = datetime.now()
    _change_pickup(session, shipment, bool(data.picked_up))
    _change_delivery(session, shipment, DeliveryStatus(data.delivery_status))
    session.commit()
    return shipment


def shipment_to_input(session: Session, shipment_id: int) -> ShipmentInput:
    s = _get_active(session, shipment_id)
    return ShipmentInput(
        company_id=s.company_id, courier_id=s.courier_id, sent_date=s.sent_date,
        recipient_name=s.recipient_name, recipient_phone=s.recipient_phone or "", article=s.article or "",
        postage_payer=PostagePayer(s.postage_payer),
        postage="" if s.postage is None else format_amount(s.postage),
        cod_amount="" if not s.cod_amount else format_amount(s.cod_amount),
        tracking_number=s.tracking_number or "", recipient_id=s.recipient_id,
        recipient_kind=RecipientKind(s.recipient_kind or RecipientKind.PERSON.value),
        address=s.address or "", city=s.city or "", note=s.note or "",
        picked_up=bool(s.picked_up), delivery_status=DeliveryStatus(s.delivery_status),
    )


def copy_input(session: Session, shipment_id: int, today: date | None = None) -> ShipmentInput:
    """Podaci za novu pošiljku napravljenu kopiranjem: novi datum, bez broja pošiljke, početni statusi."""
    data = shipment_to_input(session, shipment_id)
    data.sent_date = today or date.today()
    data.tracking_number = ""
    data.picked_up = False
    data.delivery_status = DeliveryStatus.IN_TRANSIT
    return data


def delete_shipments(session: Session, shipment_ids: list[int]) -> int:
    """Brisanje (posle potvrde u prozoru). Zapis ostaje u bazi označen kao obrisan, radi zaštite od greške."""
    count = 0
    for sid in shipment_ids:
        shipment = session.get(Shipment, sid)
        if shipment is not None and not shipment.is_deleted:
            shipment.is_deleted = True
            shipment.updated_at = datetime.now()
            count += 1
    session.commit()
    return count


def _record(session: Session, shipment: Shipment, kind: StatusKind, old: str, new: str) -> None:
    session.add(StatusChange(
        shipment_id=shipment.id, kind=kind.value, old_value=old, new_value=new,
        changed_at=datetime.now(), source="rucno",
    ))


def _change_pickup(session: Session, shipment: Shipment, picked_up: bool) -> bool:
    if bool(shipment.picked_up) == picked_up:
        return False
    old = PickupStatus.from_bool(bool(shipment.picked_up)).value
    shipment.picked_up = picked_up
    _record(session, shipment, StatusKind.PICKUP, old, PickupStatus.from_bool(picked_up).value)
    return True


def _change_delivery(session: Session, shipment: Shipment, status: DeliveryStatus) -> bool:
    if shipment.delivery_status == status.value:
        return False
    old = shipment.delivery_status
    shipment.delivery_status = status.value
    _record(session, shipment, StatusKind.DELIVERY, old, status.value)
    return True


def set_picked_up(session: Session, shipment_ids: list[int], picked_up: bool) -> int:
    """Ručna promena statusa preuzimanja (jedna ili više pošiljaka); vraća broj promenjenih."""
    changed = sum(_change_pickup(session, _get_active(session, sid), picked_up) for sid in shipment_ids)
    session.commit()
    return changed


def set_delivery_status(session: Session, shipment_ids: list[int], status: DeliveryStatus) -> int:
    """Ručna promena statusa isporuke (jedna ili više pošiljaka); vraća broj promenjenih."""
    changed = sum(_change_delivery(session, _get_active(session, sid), status) for sid in shipment_ids)
    session.commit()
    return changed


def _status_label(kind: str, value: str | None) -> str:
    if value is None:
        return ""
    if kind == StatusKind.PICKUP.value:
        return PickupStatus(value).label
    return DeliveryStatus(value).label


def status_history(session: Session, shipment_id: int) -> list[HistoryEntry]:
    stmt = (
        select(StatusChange)
        .where(StatusChange.shipment_id == shipment_id)
        .order_by(StatusChange.changed_at.desc(), StatusChange.id.desc())
    )
    return [
        HistoryEntry(
            changed_at=c.changed_at, kind=StatusKind(c.kind).label,
            old_label=_status_label(c.kind, c.old_value), new_label=_status_label(c.kind, c.new_value),
            source="Ručno" if c.source == "rucno" else c.source,
        )
        for c in session.scalars(stmt)
    ]


def _apply_filter(stmt: Select, flt: ShipmentFilter) -> Select:
    stmt = stmt.where(Shipment.is_deleted.is_(False))
    if flt.company_id is not None:
        stmt = stmt.where(Shipment.company_id == flt.company_id)
    if flt.year is not None:
        stmt = stmt.where(
            Shipment.sent_date >= date(flt.year, 1, 1), Shipment.sent_date <= date(flt.year, 12, 31)
        )
    if flt.date_from is not None:
        stmt = stmt.where(Shipment.sent_date >= flt.date_from)
    if flt.date_to is not None:
        stmt = stmt.where(Shipment.sent_date <= flt.date_to)
    if flt.courier_id is not None:
        stmt = stmt.where(Shipment.courier_id == flt.courier_id)
    if flt.picked_up is not None:
        stmt = stmt.where(Shipment.picked_up.is_(flt.picked_up))
    if flt.delivery == NOT_DELIVERED:
        stmt = stmt.where(Shipment.delivery_status != DeliveryStatus.DELIVERED.value)
    elif flt.delivery is not None:
        stmt = stmt.where(Shipment.delivery_status == flt.delivery)
    if flt.postage_payer is not None:
        stmt = stmt.where(Shipment.postage_payer == flt.postage_payer)
    if flt.with_cod is True:
        stmt = stmt.where(Shipment.cod_amount > ZERO)
    elif flt.with_cod is False:
        stmt = stmt.where(Shipment.cod_amount == ZERO)
    if flt.recipient_id is not None:
        stmt = stmt.where(Shipment.recipient_id == flt.recipient_id)
    text = (flt.search or "").strip()
    if text:
        like = f"%{text}%"
        conditions = [
            Shipment.recipient_name.ilike(like),
            Shipment.recipient_phone.ilike(like),
            Shipment.article.ilike(like),
            Shipment.tracking_number.ilike(like),
            Shipment.address.ilike(like),
            Shipment.city.ilike(like),
            Shipment.note.ilike(like),
        ]
        key = compact(text)
        if key:  # broj pošiljke bez obzira na razmake i kose crte („688001/123“ = „688 001 123“)
            conditions.append(_sql_digits(Shipment.tracking_number).ilike(f"%{key}%"))
        digits = phone_digits(text)
        if len(digits) >= 3 and digits == key:
            conditions.append(_sql_digits(Shipment.recipient_phone).like(f"%{digits}%"))
        stmt = stmt.where(or_(*conditions))
    return stmt


def list_rows(
    session: Session, flt: ShipmentFilter, sort_key: str = "id", descending: bool = True
) -> list[ShipmentRow]:
    stmt = (
        select(
            Shipment.id,
            Shipment.created_at,
            Shipment.sent_date,
            Company.name,
            Courier.name,
            Shipment.recipient_name,
            Shipment.recipient_phone,
            Shipment.article,
            Shipment.postage_payer,
            Shipment.postage,
            Shipment.cod_amount,
            Shipment.tracking_number,
            Shipment.picked_up,
            Shipment.delivery_status,
            Shipment.recipient_kind,
            Shipment.address,
            Shipment.city,
            Shipment.note,
        )
        .join(Company, Shipment.company_id == Company.id)
        .join(Courier, Shipment.courier_id == Courier.id)
    )
    stmt = _apply_filter(stmt, flt)
    column = SORT_COLUMNS.get(sort_key, Shipment.id)
    stmt = stmt.order_by(column.desc() if descending else column.asc(), Shipment.id.desc())
    return [ShipmentRow(*row) for row in session.execute(stmt)]


def _sum_para(column):
    """Zbir u celim parama (sirov INTEGER iz baze, bez konverzije tipa Money)."""
    return func.coalesce(func.sum(column, type_=Integer), 0, type_=Integer)


def totals(session: Session, flt: ShipmentFilter) -> Totals:
    """Poštarina koju plaća pošiljalac i otkup se vode odvojeno i ne sabiraju se zajedno."""
    base = _apply_filter(select(func.count(Shipment.id)), flt)
    count = session.scalar(base) or 0
    postage_stmt = _apply_filter(
        select(_sum_para(Shipment.postage)), flt
    ).where(Shipment.postage_payer == PostagePayer.SENDER.value)
    cod_stmt = _apply_filter(select(_sum_para(Shipment.cod_amount)), flt)
    return Totals(
        count=count,
        postage_sender=from_para(session.scalar(postage_stmt) or 0),
        cod_total=from_para(session.scalar(cod_stmt) or 0),
    )


def years_with_data(session: Session) -> list[int]:
    stmt = (
        select(extract("year", Shipment.sent_date).label("y"))
        .where(Shipment.is_deleted.is_(False))
        .distinct()
        .order_by("y")
    )
    return [int(y) for y in session.scalars(stmt) if y is not None]
