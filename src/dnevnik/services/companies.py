"""Firme."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from dnevnik.db.models import Company
from dnevnik.i18n import tr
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
        errors.append(tr("Naziv firme je obavezan."))
    pib = (data.pib or "").strip()
    if pib and not (pib.isdigit() and len(pib) == 9):
        errors.append(tr("PIB mora imati tačno 9 cifara."))
    mb = (data.registration_number or "").strip()
    if mb and not (mb.isdigit() and len(mb) == 8):
        errors.append(tr("Matični broj mora imati tačno 8 cifara."))
    email = (data.email or "").strip()
    if email and ("@" not in email or email.startswith("@") or email.endswith("@")):
        errors.append(tr("E-mail adresa nije ispravna."))
    return errors


def _fields(data: CompanyInput) -> dict:
    errors = validate_company(data)
    if errors:
        raise ValidationError(errors)
    return dict(
        name=data.name.strip(),
        pib=_clean(data.pib),
        registration_number=_clean(data.registration_number),
        address=_clean(data.address),
        city=_clean(data.city),
        phone=_clean(data.phone),
        email=_clean(data.email),
        note=_clean(data.note),
    )


def create_company(session: Session, data: CompanyInput) -> Company:
    company = Company(**_fields(data), is_archived=False)
    session.add(company)
    session.commit()
    return company


def update_company(session: Session, company_id: int, data: CompanyInput) -> Company:
    company = session.get(Company, company_id)
    if company is None:
        raise ValidationError([tr("Firma ne postoji.")])
    for key, value in _fields(data).items():
        setattr(company, key, value)
    session.commit()
    return company


def set_company_archived(session: Session, company_id: int, archived: bool) -> Company:
    """Arhivirana firma se ne nudi za nove pošiljke; njene pošiljke ostaju u evidenciji."""
    company = session.get(Company, company_id)
    if company is None:
        raise ValidationError([tr("Firma ne postoji.")])
    company.is_archived = archived
    session.commit()
    return company


def company_to_input(c: Company) -> CompanyInput:
    return CompanyInput(
        name=c.name, pib=c.pib or "", registration_number=c.registration_number or "", address=c.address or "",
        city=c.city or "", phone=c.phone or "", email=c.email or "", note=c.note or "",
    )


def list_companies(session: Session, include_archived: bool = False) -> list[Company]:
    stmt = select(Company).order_by(Company.is_archived, Company.name)
    if not include_archived:
        stmt = stmt.where(Company.is_archived.is_(False))
    return list(session.scalars(stmt))
