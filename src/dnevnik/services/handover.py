"""Predaja kuriru (1.2.2, zahtev vlasnika): pošiljke koje čekaju kurira, zbirno „Kurir preuzeo“ i podaci za
spisak sa mestom za potpis (PDF pravi `exports.export_handover_pdf`)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dnevnik.db.models import Company, Courier, Shipment
from dnevnik.i18n import tr
from dnevnik.money import ZERO
from dnevnik.services import ValidationError, pricing
from dnevnik.services.finance import company_details
from dnevnik.services.shipments import SOURCE_HANDOVER, set_picked_up


@dataclass(frozen=True)
class HandoverLine:
    id: int
    recipient_name: str
    address: str
    city: str
    tracking_number: str
    packages: int | None  # None = težine paketa nisu upisane, pa se broj paketa ne zna
    weight_g: int | None
    cod_amount: Decimal


@dataclass
class HandoverDetail:
    company_name: str
    company_details: list[str]
    courier_name: str
    day: date
    lines: list[HandoverLine] = field(default_factory=list)

    @property
    def cod_total(self) -> Decimal:
        return sum((line.cod_amount for line in self.lines), ZERO)

    @property
    def weight_g(self) -> int:
        return sum(line.weight_g or 0 for line in self.lines)

    @property
    def weight_count(self) -> int:
        return sum(1 for line in self.lines if line.weight_g)

    @property
    def title(self) -> str:
        return tr("Spisak pošiljaka predatih kuriru")


def _waiting():
    return (Shipment.is_deleted.is_(False), Shipment.picked_up.is_(False))


def waiting_counts(session: Session) -> dict[tuple[int, int], int]:
    """Koliko pošiljaka čeka kurira: (firma, kurir) → broj."""
    stmt = (select(Shipment.company_id, Shipment.courier_id, func.count(Shipment.id)).where(*_waiting())
            .group_by(Shipment.company_id, Shipment.courier_id))
    return {(company, courier): count for company, courier, count in session.execute(stmt)}


def _line(s: Shipment) -> HandoverLine:
    return HandoverLine(s.id, s.recipient_name, s.address or "", s.city or "", s.tracking_number or "",
                        len(pricing.split_weights(s.package_weights, s.weight_g)) or None, s.weight_g,
                        s.cod_amount or ZERO)


def waiting_lines(session: Session, company_id: int, courier_id: int) -> list[HandoverLine]:
    """Pošiljke firme koje čekaju tog kurira, redom kojim su unete."""
    stmt = (select(Shipment).where(*_waiting(), Shipment.company_id == company_id,
                                   Shipment.courier_id == courier_id).order_by(Shipment.id))
    return [_line(s) for s in session.scalars(stmt)]


def handover_detail(session: Session, shipment_ids: list[int]) -> HandoverDetail:
    """Podaci za spisak: sve pošiljke moraju biti iste firme i istog kurira."""
    shipments = [s for s in (session.get(Shipment, i) for i in shipment_ids) if s is not None and not s.is_deleted]
    if not shipments:
        raise ValidationError([tr("Označite bar jednu pošiljku.")])
    if len({(s.company_id, s.courier_id) for s in shipments}) != 1:
        raise ValidationError([tr("Pošiljke moraju biti iste firme i istog kurira.")])
    company = session.get(Company, shipments[0].company_id)
    courier = session.get(Courier, shipments[0].courier_id)
    return HandoverDetail(company.name, company_details(company), courier.name, date.today(),
                          [_line(s) for s in shipments])


def hand_over(session: Session, shipment_ids: list[int]) -> int:
    """Označava „Kurir preuzeo“ (datum slanja = danas), uz upis u istoriju; vraća broj promenjenih."""
    return set_picked_up(session, shipment_ids, True, SOURCE_HANDOVER)
