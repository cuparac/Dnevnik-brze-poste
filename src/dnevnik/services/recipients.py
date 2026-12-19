"""Baza primalaca: automatsko čuvanje pri unosu pošiljke, predlozi dok se kuca, izmena."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from dnevnik.db.models import DeliveryStatus, Recipient, RecipientKind, Shipment
from dnevnik.db.session import fold_text, sql_fold
from dnevnik.i18n import tr
from dnevnik.services import ValidationError


@dataclass
class RecipientInput:
    name: str
    kind: RecipientKind = RecipientKind.PERSON
    pib: str = ""
    registration_number: str = ""
    phone: str = ""
    phone2: str = ""
    address: str = ""
    city: str = ""
    note: str = ""


def _clean(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def phone_digits(text: str | None) -> str:
    return "".join(ch for ch in (text or "") if ch.isdigit())


def _sql_digits(column):
    """Telefon bez razmaka, crtica, kosih crta i zagrada (za poređenje i pretragu)."""
    expr = column
    for ch in (" ", "-", "/", "(", ")", "+", "."):
        expr = func.replace(expr, ch, "")
    return expr


def _fields(data: RecipientInput) -> dict:
    errors = []
    if not (data.name or "").strip():
        errors.append(tr("Ime i prezime / naziv primaoca je obavezno."))
    pib = (data.pib or "").strip()
    if pib and not (pib.isdigit() and len(pib) == 9):
        errors.append(tr("PIB primaoca mora imati tačno 9 cifara."))
    mb = (data.registration_number or "").strip()
    if mb and not (mb.isdigit() and len(mb) == 8):
        errors.append(tr("Matični broj primaoca mora imati tačno 8 cifara."))
    if errors:
        raise ValidationError(errors)
    return dict(
        name=data.name.strip(), kind=RecipientKind(data.kind).value, pib=_clean(pib),
        registration_number=_clean(mb), phone=_clean(data.phone), phone2=_clean(data.phone2),
        address=_clean(data.address), city=_clean(data.city), note=_clean(data.note),
    )


def create_recipient(session: Session, data: RecipientInput, commit: bool = True) -> Recipient:
    recipient = Recipient(**_fields(data))
    session.add(recipient)
    if commit:
        session.commit()
    else:
        session.flush()
    return recipient


def update_recipient(session: Session, recipient_id: int, data: RecipientInput) -> Recipient:
    recipient = session.get(Recipient, recipient_id)
    if recipient is None:
        raise ValidationError([tr("Primalac ne postoji.")])
    for key, value in _fields(data).items():
        setattr(recipient, key, value)
    session.commit()
    return recipient


def recipient_to_input(r: Recipient) -> RecipientInput:
    return RecipientInput(
        name=r.name, kind=RecipientKind(r.kind), pib=r.pib or "", registration_number=r.registration_number or "",
        phone=r.phone or "", phone2=r.phone2 or "", address=r.address or "", city=r.city or "", note=r.note or "",
    )


def search_recipients(session: Session, text: str = "", limit: int | None = 20) -> list[Recipient]:
    """Pretraga po imenu/nazivu, telefonu (oba broja, bez obzira na razmake) i PIB-u."""
    stmt = select(Recipient)
    text = (text or "").strip()
    if text:
        folded = fold_text(text)  # „sabac“ nalazi i „Šabac“, „djordje“ i „Đorđe“
        conditions = [sql_fold(Recipient.name).like(f"%{folded}%"), Recipient.pib.ilike(f"%{text}%")]
        digits = phone_digits(text)
        if len(digits) >= 3:
            conditions += [
                _sql_digits(Recipient.phone).like(f"%{digits}%"),
                _sql_digits(Recipient.phone2).like(f"%{digits}%"),
            ]
        stmt = stmt.where(or_(*conditions))
        # Prvo oni čije ime počinje ukucanim tekstom.
        stmt = stmt.order_by(sql_fold(Recipient.name).like(f"{folded}%").desc(), Recipient.name, Recipient.id)
    else:
        stmt = stmt.order_by(Recipient.name, Recipient.id)
    if limit:
        stmt = stmt.limit(limit)
    return list(session.scalars(stmt))


def recipient_label(r: Recipient) -> str:
    """Tekst predloga: ime, telefon, mesto."""
    extra = [x for x in (r.phone, r.city) if x]
    return r.name + (f" — {', '.join(extra)}" if extra else "")


def recipient_addresses(session: Session, recipient_id: int) -> list[tuple[str, str]]:
    """Sve poznate adrese primaoca: glavna adresa i adrese iz ranijih pošiljaka (najnovije prvo)."""
    result: list[tuple[str, str]] = []
    recipient = session.get(Recipient, recipient_id)
    if recipient is not None and recipient.address:
        result.append((recipient.address, recipient.city or ""))
    stmt = (
        select(Shipment.address, Shipment.city, func.max(Shipment.id).label("last"))
        .where(Shipment.recipient_id == recipient_id, Shipment.address.is_not(None), Shipment.is_deleted.is_(False))
        .group_by(Shipment.address, Shipment.city)
        .order_by(func.max(Shipment.id).desc())
    )
    for address, city, _last in session.execute(stmt):
        pair = (address, city or "")
        if pair not in result:
            result.append(pair)
    return result


def find_recipient(session: Session, recipient_id: int | None, name: str, phone: str, pib: str = "") -> Recipient | None:
    """Postojeći primalac za upisane podatke (pravila su u `resolve_recipient`); ništa ne menja."""
    key, pib, digits = name.strip().lower(), (pib or "").strip(), phone_digits(phone)
    recipient = session.get(Recipient, recipient_id) if recipient_id else None
    if recipient is not None and recipient.name.strip().lower() != key:
        recipient = None  # korisnik je posle izbora promenio ime: to je drugi primalac
    if recipient is None and pib:
        recipient = session.scalars(
            select(Recipient).where(func.lower(Recipient.name) == key, Recipient.pib == pib).order_by(Recipient.id)
        ).first()
    if recipient is None and digits:
        recipient = session.scalars(
            select(Recipient).where(
                func.lower(Recipient.name) == key,
                or_(_sql_digits(Recipient.phone) == digits, _sql_digits(Recipient.phone2) == digits),
            ).order_by(Recipient.id)
        ).first()
    return recipient


def returned_counts(session: Session, recipient_id: int, exclude_id: int | None = None) -> tuple[int, int]:
    """(vraćenih, ukupno) pošiljaka primaoca kod svih firmi, bez obrisanih i bez pošiljke `exclude_id`."""
    stmt = select(
        func.count(case((Shipment.delivery_status == DeliveryStatus.RETURNED.value, 1))), func.count(Shipment.id)
    ).where(Shipment.recipient_id == recipient_id, Shipment.is_deleted.is_(False))
    if exclude_id is not None:
        stmt = stmt.where(Shipment.id != exclude_id)
    returned, total = session.execute(stmt).one()
    return returned, total


def resolve_recipient(
    session: Session, recipient_id: int | None, name: str, phone: str, kind: RecipientKind, address: str, city: str,
    pib: str = "",
) -> Recipient:
    """Primalac za pošiljku.

    - Izabran iz predloga (recipient_id): koristi se taj; prazna polja primaoca se dopune iz pošiljke.
    - Nije izabran: traži se primalac sa istim imenom I istim telefonom (pravno lice: ili sa istim imenom i
      PIB-om); ako ga nema, pravi se novi. Isto ime sa drugim (ili bez) telefona se NE spaja automatski.
    - Upisan PIB (pravno lice) se čuva kod primaoca.
    """
    pib = (pib or "").strip()
    digits = phone_digits(phone)
    recipient = find_recipient(session, recipient_id, name, phone, pib)
    if recipient is None:
        return create_recipient(
            session,
            RecipientInput(name=name, kind=kind, pib=pib, phone=phone, address=address, city=city),
            commit=False,
        )
    if pib:
        recipient.pib = pib
    if not recipient.phone and phone.strip():
        recipient.phone = phone.strip()
    elif phone.strip() and digits not in (phone_digits(recipient.phone), phone_digits(recipient.phone2)):
        if not recipient.phone2:
            recipient.phone2 = phone.strip()
    if not recipient.address and address.strip():
        recipient.address = address.strip()
        recipient.city = city.strip() or recipient.city
    return recipient
