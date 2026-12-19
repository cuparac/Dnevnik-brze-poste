"""Mesečni izveštaj (1.2.3, zahtev vlasnika): jedan mesec, jedna firma ili sve, zbirno po kuriru.

Brojevi su isti kao u Statistici za taj mesec: pošiljka pripada mesecu po datumu slanja (dok ga nema — po datumu
unosa), a fakturisano i isplaćeno je stanje na dan pravljenja izveštaja.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from dnevnik.db.models import Company
from dnevnik.i18n import tr
from dnevnik.services import ValidationError
from dnevnik.services.finance import company_details
from dnevnik.services.shipments import ShipmentFilter
from dnevnik.services.stats import MONTHS, Figures, _month_range, breakdown, summary


@dataclass
class MonthlyReport:
    company_name: str
    company_details: list[str]
    period: str  # „novembar 2026.“
    couriers: list[tuple[str, Figures]]
    total: Figures


def month_filter(company_id: int | None, year: int, month: int) -> ShipmentFilter:
    start, end = _month_range(year, month)
    return ShipmentFilter(company_id=company_id, date_from=start, date_to=end)


def monthly_report(session: Session, company_id: int | None, year: int, month: int) -> MonthlyReport:
    flt = month_filter(company_id, year, month)
    company = session.get(Company, company_id) if company_id is not None else None
    if company_id is not None and company is None:
        raise ValidationError([tr("Firma ne postoji.")])
    return MonthlyReport(
        company_name=company.name if company else tr("Sve firme"),
        company_details=list(company_details(company)) if company else [],
        period=f"{MONTHS[month - 1]} {year}.",
        couriers=[(row.label, row.figures) for row in breakdown(session, flt, "courier")],
        total=summary(session, flt),
    )
