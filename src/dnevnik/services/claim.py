"""Reklamacija kuriru (1.2.9, zahtev vlasnika): spisak pošiljaka čiju poštarinu snosi kurir, jer kasni ili je pogrešio.
PDF pravi `exports.export_claim_pdf`."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from dnevnik.db.models import Company, Courier, DeliveryStatus, PostagePayer, Shipment
from dnevnik.i18n import tr
from dnevnik.money import ZERO
from dnevnik.services import ValidationError
from dnevnik.services.finance import company_details
from dnevnik.services.shipments import delivered_day


@dataclass(frozen=True)
class ClaimLine:
    tracking_number: str
    recipient_name: str
    sent_date: date | None
    status: str
    delivered: date | None  # dan kada je status „Isporučena“ upisan; None = nije isporučena ili dan nije zapisan
    days: int | None  # od slanja do isporuke, a za neisporučene do danas; None = ne zna se
    postage: Decimal | None


@dataclass
class ClaimDetail:
    company_name: str
    company_details: list[str]
    courier_name: str
    day: date
    lines: list[ClaimLine] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return sum((line.postage or ZERO for line in self.lines), ZERO)

    @property
    def title(self) -> str:
        return tr("Reklamacija poštarine")


def _line(shipment: Shipment, delivered: date | None) -> ClaimLine:
    status = DeliveryStatus(shipment.delivery_status)
    if status is not DeliveryStatus.DELIVERED:
        delivered = None
    waiting = status in (DeliveryStatus.IN_TRANSIT, DeliveryStatus.PROBLEM)
    end = date.today() if waiting else delivered
    sent = shipment.sent_date
    days = (end - sent).days if sent is not None and end is not None and end >= sent else None
    return ClaimLine(shipment.tracking_number or "", shipment.recipient_name, sent, status.label, delivered, days,
                     shipment.postage)


def claim_detail(session: Session, shipment_ids: list[int]) -> ClaimDetail:
    """Podaci za reklamaciju: sve pošiljke iste firme i kurira, a poštarinu snosi kurir."""
    rows = session.execute(select(Shipment, delivered_day()).where(
        Shipment.id.in_(shipment_ids), Shipment.is_deleted.is_(False)).order_by(Shipment.sent_date, Shipment.id)).all()
    if not rows:
        raise ValidationError([tr("Označite bar jednu pošiljku.")])
    shipments = [s for s, _day in rows]
    if len({(s.company_id, s.courier_id) for s in shipments}) != 1:
        raise ValidationError([tr("Pošiljke moraju biti iste firme i istog kurira.")])
    others = [s.recipient_name for s in shipments if s.postage_payer != PostagePayer.COURIER.value]
    if others:
        names = ", ".join(others[:5]) + ("…" if len(others) > 5 else "")
        raise ValidationError([tr("Reklamacija je samo za pošiljke čiju poštarinu snosi kurir. Prvo izaberite "
                                  "Pošiljke → Poštarinu snosi kurir… za: {0}", names)])
    company = session.get(Company, shipments[0].company_id)
    courier = session.get(Courier, shipments[0].courier_id)
    return ClaimDetail(company.name, company_details(company), courier.name, date.today(),
                       [_line(s, day) for s, day in rows])
