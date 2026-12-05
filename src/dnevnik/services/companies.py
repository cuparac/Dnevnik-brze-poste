"""Firme."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from dnevnik.db.models import Company
from dnevnik.services import ValidationError


@dataclass
class CompanyInput:
    name: str
    pib: str = ""
    registration_number: str = ""
    address: str = ""
    city: str = ""
    phone: str = ""
    email: str = ""
    note: str = ""


def _clean(value: str) -> str | None:
    value = (value or "").strip()
    return value or None


def validate_company(data: CompanyInput) -> list[str]:
    errors = []
    if not (data.name or "").strip():
        errors.append("Naziv firme je obavezan.")
    pib = (data.pib or "").strip()
    if pib and not (pib.isdigit() and len(pib) == 9):
        errors.append("PIB mora imati tačno 9 cifara.")
    mb = (data.registration_number or "").strip()
    if mb and not (mb.isdigit() and len(mb) == 8):
        errors.append("Matični broj mora imati tačno 8 cifara.")
    email = (data.email or "").strip()
    if email and ("@" not in email or email.startswith("@") or email.endswith("@")):
        errors.append("E-mail adresa nije ispravna.")
    return errors


def create_company(session: Session, data: CompanyInput) -> Company:
    errors = validate_company(data)
    if errors:
        raise ValidationError(errors)
    company = Company(
        name=data.name.strip(),
        pib=_clean(data.pib),
        registration_number=_clean(data.registration_number),
        address=_clean(data.address),
        city=_clean(data.city),
        phone=_clean(data.phone),
        email=_clean(data.email),
        note=_clean(data.note),
        is_archived=False,
    )
    session.add(company)
    session.commit()
    return company


def list_companies(session: Session, include_archived: bool = False) -> list[Company]:
    stmt = select(Company).order_by(Company.name)
    if not include_archived:
        stmt = stmt.where(Company.is_archived.is_(False))
    return list(session.scalars(stmt))
