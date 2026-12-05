"""Pošiljke: unos, pregled sa filterima, zbirovi."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Integer, Select, extract, func, or_, select
from sqlalchemy.orm import Session

from dnevnik.db.models import Company, Courier, DeliveryStatus, PostagePayer, Shipment
from dnevnik.money import ZERO, MoneyError, from_para, parse_amount
from dnevnik.services import ValidationError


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


@dataclass
class ShipmentFilter:
    """company_id=None znači „Sve firme“; year=None znači „Sve godine“."""

    company_id: int | None = None
    year: int | None = None
    search: str = ""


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


@dataclass
class Totals:
    count: int = 0
    postage_sender: Decimal = field(default_factory=lambda: ZERO)
    cod_total: Decimal = field(default_factory=lambda: ZERO)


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
    "delivery_status": Shipment.delivery_status,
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


def normalize_tracking(text: str | None) -> str:
    """Broj pošiljke bez razmaka (npr. „688 001 123“ → „688001123“)."""
    return "".join((text or "").split())


def _or_list(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " ili " + items[-1]


def create_shipment(session: Session, data: ShipmentInput) -> Shipment:
    errors: list[str] = []
    company = session.get(Company, data.company_id) if data.company_id else None
    if company is None:
        errors.append("Firma pošiljalac je obavezna.")
    elif company.is_archived:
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
    tracking = normalize_tracking(data.tracking_number)
    if tracking and courier is not None and courier.prefixes and not tracking.startswith(tuple(courier.prefixes)):
        errors.append(
            f"Broj pošiljke za {courier.name} mora počinjati sa {_or_list(courier.prefixes)}."
        )
    if errors:
        raise ValidationError(errors)

    shipment = Shipment(
        company_id=company.id,
        courier_id=courier.id,
        created_at=datetime.now(),
        sent_date=data.sent_date,
        recipient_name=data.recipient_name.strip(),
        recipient_phone=(data.recipient_phone or "").strip() or None,
        article=(data.article or "").strip() or None,
        postage_payer=data.postage_payer.value,
        postage=postage,
        cod_amount=cod if cod is not None else ZERO,
        tracking_number=tracking or None,
        picked_up=False,
        delivery_status=DeliveryStatus.IN_TRANSIT.value,
    )
    session.add(shipment)
    session.commit()
    return shipment


def _apply_filter(stmt: Select, flt: ShipmentFilter) -> Select:
    stmt = stmt.where(Shipment.is_deleted.is_(False))
    if flt.company_id is not None:
        stmt = stmt.where(Shipment.company_id == flt.company_id)
    if flt.year is not None:
        stmt = stmt.where(
            Shipment.sent_date >= date(flt.year, 1, 1), Shipment.sent_date <= date(flt.year, 12, 31)
        )
    text = (flt.search or "").strip()
    if text:
        like = f"%{text}%"
        stmt = stmt.where(
            or_(
                Shipment.recipient_name.ilike(like),
                Shipment.recipient_phone.ilike(like),
                Shipment.article.ilike(like),
                Shipment.tracking_number.ilike(like),
                Shipment.tracking_number.ilike(f"%{normalize_tracking(text)}%"),
            )
        )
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
