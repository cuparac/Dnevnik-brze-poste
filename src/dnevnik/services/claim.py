"""Reklamacija kuriru (1.2.9, zahtev vlasnika): spisak pošiljaka čiju poštarinu snosi kurir, jer kasni ili je pogrešio.
PDF pravi `exports.export_claim_pdf`.

Od 1.2.11 se reklamacija pamti, a za svaku pošiljku se upisuje odgovor kurira (čeka, priznata, odbijena)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from dnevnik.db.models import (Claim, ClaimItem, ClaimStatus, Company, Courier, DeliveryStatus, PostagePayer,
                               Shipment)
from dnevnik.db.session import id_in
from dnevnik.dates import format_date
from dnevnik.i18n import tr
from dnevnik.money import ZERO, MoneyError, parse_amount
from dnevnik.services import ValidationError
from dnevnik.services.finance import company_details, log_change, money_text
from dnevnik.services.shipments import claim_limit, claim_waiting_late


@dataclass(frozen=True)
class ClaimLine:
    tracking_number: str
    recipient_name: str
    sent_date: date | None
    status: str
    delivered: date | None  # None = nije isporučena ili se datum ne zna
    days: int | None  # od slanja do isporuke, a za neisporučene do danas; None = ne zna se
    postage: Decimal | None


@dataclass
class ClaimDetail:
    company_name: str
    company_details: list[str]
    courier_name: str
    day: date
    number: str = ""
    lines: list[ClaimLine] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return sum((line.postage or ZERO for line in self.lines), ZERO)

    @property
    def title(self) -> str:
        return tr("Reklamacija poštarine br. {0}", self.number)


def _line(shipment: Shipment, postage: Decimal | None, day: date) -> ClaimLine:
    status = DeliveryStatus(shipment.delivery_status)
    delivered = shipment.delivered_date
    waiting = status in (DeliveryStatus.IN_TRANSIT, DeliveryStatus.PROBLEM)
    end = day if waiting else delivered
    sent = shipment.sent_date
    days = (end - sent).days if sent is not None and end is not None and end >= sent else None
    return ClaimLine(shipment.tracking_number or "", shipment.recipient_name, sent, status.label, delivered, days,
                     postage)


def claim_detail(session: Session, shipment_ids: list[int]) -> ClaimDetail:
    """Podaci za reklamaciju: sve pošiljke iste firme i kurira, a poštarinu snosi kurir."""
    shipments = session.scalars(select(Shipment).where(
        id_in(Shipment.id, shipment_ids), Shipment.is_deleted.is_(False)).order_by(Shipment.sent_date, Shipment.id)).all()
    if not shipments:
        raise ValidationError([tr("Označite bar jednu pošiljku.")])
    if len({(s.company_id, s.courier_id) for s in shipments}) != 1:
        raise ValidationError([tr("Pošiljke moraju biti iste firme i istog kurira.")])
    others = [s.recipient_name for s in shipments if s.postage_payer != PostagePayer.COURIER.value]
    if others:
        names = ", ".join(others[:5]) + ("…" if len(others) > 5 else "")
        raise ValidationError([tr("Reklamacija je samo za pošiljke čiju poštarinu snosi kurir. Prvo izaberite "
                                  "Pošiljke → Poštarinu snosi kurir… za: {0}", names)])
    company = session.get(Company, shipments[0].company_id)
    courier = session.get(Courier, shipments[0].courier_id)
    today = date.today()
    return ClaimDetail(company.name, company_details(company), courier.name, today, next_number(session, company.id, today),
                       [_line(s, s.postage, today) for s in shipments])


# --- evidencija (1.2.11) ------------------------------------------------------------------
def next_number(session: Session, company_id: int, day: date) -> str:
    """Sledeći broj reklamacije firme u toj godini: „3/2026“."""
    numbers = session.scalars(select(Claim.number).where(Claim.company_id == company_id,
                                                         Claim.number.like(f"%/{day.year}")))
    used = [int(n.partition("/")[0]) for n in numbers if n.partition("/")[0].isdigit()]
    return f"{max(used, default=0) + 1}/{day.year}"


def _label(claim: Claim) -> str:
    return tr("br. {0} od {1}", claim.number, format_date(claim.claim_date))


def already_claimed(session: Session, shipment_ids: list[int]) -> list[str]:
    """Pošiljke koje su već u nekoj reklamaciji: „Primalac: br. 1/2026 od … (Priznata)“."""
    items = session.scalars(select(ClaimItem).where(id_in(ClaimItem.shipment_id, shipment_ids)).order_by(ClaimItem.id))
    return [f"{i.shipment.recipient_name}: {_label(i.claim)} ({ClaimStatus(i.status).label})" for i in items]


def create_claim(session: Session, shipment_ids: list[int], detail: ClaimDetail) -> Claim:
    """Pamti reklamaciju; sve pošiljke čekaju odgovor kurira."""
    shipments = session.scalars(select(Shipment).where(id_in(Shipment.id, shipment_ids)).order_by(
        Shipment.sent_date, Shipment.id)).all()
    claim = Claim(company_id=shipments[0].company_id, courier_id=shipments[0].courier_id, number=detail.number,
                  claim_date=detail.day, created_at=datetime.now(),
                  items=[ClaimItem(shipment_id=s.id, amount=s.postage or ZERO, status=ClaimStatus.WAITING.value)
                         for s in shipments])
    session.add(claim)
    session.flush()
    for item in claim.items:
        log_change(session, item.shipment_id, "claim", None, _item_text(item))
    session.commit()
    return claim


def _item_text(item: ClaimItem) -> str:
    status = ClaimStatus(item.status)
    amount = item.approved if status == ClaimStatus.APPROVED else item.amount
    return f"{_label(item.claim)}: {status.label}, {money_text(amount)}"


def _get(session: Session, claim_id: int) -> Claim:
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise ValidationError([tr("Reklamacija ne postoji.")])
    return claim


def saved_detail(session: Session, claim_id: int) -> ClaimDetail:
    """Za ponovni PDF: broj, datum i iznosi iz reklamacije, a isporuka po sadašnjem stanju."""
    claim = _get(session, claim_id)
    return ClaimDetail(claim.company.name, company_details(claim.company), claim.courier.name, claim.claim_date,
                       claim.number, [_line(i.shipment, i.amount or None, claim.claim_date) for i in claim.items])


@dataclass
class ClaimRow:
    id: int
    day: date
    number: str
    company_name: str
    courier_name: str
    count: int
    claimed: Decimal
    approved: Decimal
    rejected: Decimal  # odbijene pošiljke i nepriznati deo priznatih
    waiting: Decimal
    waiting_count: int


def _summary(claim: Claim) -> ClaimRow:
    def total(status: ClaimStatus) -> Decimal:
        return sum((i.amount for i in claim.items if i.status == status.value), ZERO)

    approved = sum((i.approved or ZERO for i in claim.items), ZERO)
    unpaid = sum((max(i.amount - (i.approved or ZERO), ZERO) for i in claim.items
                  if i.status == ClaimStatus.APPROVED.value), ZERO)
    return ClaimRow(claim.id, claim.claim_date, claim.number, claim.company.name, claim.courier.name, len(claim.items),
                    sum((i.amount for i in claim.items), ZERO), approved, total(ClaimStatus.REJECTED) + unpaid,
                    total(ClaimStatus.WAITING), sum(i.status == ClaimStatus.WAITING.value for i in claim.items))


def list_claims(session: Session, company_id: int | None = None, year: int | None = None) -> list[ClaimRow]:
    stmt = select(Claim).options(selectinload(Claim.items), joinedload(Claim.company), joinedload(Claim.courier)).order_by(
        Claim.claim_date.desc(), Claim.id.desc())
    if company_id is not None:
        stmt = stmt.where(Claim.company_id == company_id)
    if year is not None:
        stmt = stmt.where(Claim.claim_date >= date(year, 1, 1), Claim.claim_date <= date(year, 12, 31))
    return [_summary(c) for c in session.scalars(stmt)]


@dataclass
class AnswerRow:
    shipment_id: int
    tracking_number: str
    recipient_name: str
    amount: Decimal
    status: ClaimStatus
    approved: Decimal | None
    answer_date: date | None
    note: str


def claim_answers(session: Session, claim_id: int) -> list[AnswerRow]:
    return [AnswerRow(i.shipment_id, i.shipment.tracking_number or "", i.shipment.recipient_name, i.amount,
                      ClaimStatus(i.status), i.approved, i.answer_date, i.note or "") for i in _get(session, claim_id).items]


def save_answer(session: Session, claim_id: int, shipment_ids: Iterable[int], status: ClaimStatus, approved: str = "",
                day: date | None = None, note: str = "") -> int:
    """Odgovor kurira za izabrane pošiljke; vraća broj promenjenih. Prazan priznati iznos = ceo traženi, prazan datum =
    danas (već upisan datum istog odgovora se ne menja). „Čeka odgovor“ briše raniji odgovor."""
    claim, chosen = _get(session, claim_id), set(shipment_ids)
    items = [i for i in claim.items if i.shipment_id in chosen]
    if not items:
        raise ValidationError([tr("Označite bar jednu pošiljku.")])
    if status == ClaimStatus.WAITING:
        day = None
    elif day is not None and day > date.today():
        raise ValidationError([tr("Datum odgovora ne može biti u budućnosti.")])
    elif day is not None and day < claim.claim_date:
        raise ValidationError([tr("Datum odgovora je pre datuma reklamacije ({0}).", format_date(claim.claim_date))])
    amount = None
    if status == ClaimStatus.APPROVED and approved.strip():
        try:
            amount = parse_amount(approved)
        except MoneyError:
            raise ValidationError([tr("{0}: neispravan iznos.", tr("Priznati iznos"))]) from None
        if amount <= ZERO:
            raise ValidationError([tr("Priznati iznos mora biti veći od nule. Ako kurir ništa ne priznaje, izaberite "
                                      "„Odbijena“.")])
    for i in items:
        if status != ClaimStatus.APPROVED:
            continue
        if amount is None and not i.amount:
            raise ValidationError([tr("{0}: poštarina nije bila upisana, pa upišite priznati iznos.",
                                      i.shipment.recipient_name)])
        if amount is not None and i.amount and amount > i.amount:
            raise ValidationError([tr("{0}: priznati iznos je veći od traženog ({1}).", i.shipment.recipient_name,
                                      money_text(i.amount))])
    count = 0
    for i in items:
        before, old = (i.status, i.approved, i.answer_date, i.note), _item_text(i)
        same = i.status == status.value
        i.status, i.note = status.value, note.strip() or None
        i.approved = (amount if amount is not None else i.amount) if status == ClaimStatus.APPROVED else None
        i.answer_date = None if status == ClaimStatus.WAITING else day or (i.answer_date if same else date.today())
        log_change(session, i.shipment_id, "claim", old, _item_text(i))
        count += before != (i.status, i.approved, i.answer_date, i.note)
    session.commit()
    return count


def courier_paid(session: Session, shipment_ids: list[int]) -> list[int]:
    """Od datih pošiljaka one čiju poštarinu i dalje snosi kurir (i nisu obrisane)."""
    return list(session.scalars(select(Shipment.id).where(
        id_in(Shipment.id, shipment_ids), Shipment.is_deleted.is_(False),
        Shipment.postage_payer == PostagePayer.COURIER.value)))


def delete_claim(session: Session, claim_id: int) -> None:
    claim = _get(session, claim_id)
    for i in claim.items:
        log_change(session, i.shipment_id, "claim", _item_text(i), tr("obrisano"))
    session.delete(claim)
    session.commit()


def late_claims(session: Session, company_id: int | None) -> int:
    """Koliko reklamacija firme (None = svih) čeka odgovor duže od roka."""
    stmt = select(func.count(func.distinct(ClaimItem.claim_id))).where(claim_waiting_late(claim_limit(session)))
    if company_id is not None:
        stmt = stmt.where(ClaimItem.claim.has(Claim.company_id == company_id))
    return session.scalar(stmt) or 0
