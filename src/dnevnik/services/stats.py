"""Statistika: zbirni pregled i raspodela po firmi, godini, mesecu, kurirskoj službi i statusu.

Svaki red i svaka zbirna vrednost nosi filter (`ShipmentFilter` polja) kojim glavni prozor prikazuje
baš te pošiljke. Poštarina i otkup se vode odvojeno i ne sabiraju se.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal

from sqlalchemy import Integer, and_, case, func, or_, select
from sqlalchemy.orm import Session

from dnevnik.db.models import (
    CodPayoutItem,
    CodStatus,
    Company,
    Courier,
    DeliveryStatus,
    InvoiceItem,
    InvoiceStatus,
    PickupStatus,
    PostagePayer,
    Shipment,
)
from dnevnik.i18n import tr
from dnevnik.money import ZERO, from_para
from dnevnik.services.shipments import (NOT_DELIVERED, NOT_INVOICED_ANY, NOT_PAID_ANY, SENT_OR_CREATED, ShipmentFilter,
                                        _apply_filter, _delivered_late, _late)

MONTHS = [tr("januar"), tr("februar"), tr("mart"), tr("april"), tr("maj"), tr("jun"), tr("jul"), tr("avgust"), tr("septembar"), tr("oktobar"),
          tr("novembar"), tr("decembar")]

# Raspodele: ključ → naziv za prikaz.
GROUPINGS: list[tuple[str, str]] = [
    ("courier", tr("Kurirska služba")),
    ("company", tr("Firma")),
    ("year", tr("Godina")),
    ("month", tr("Mesec")),
    ("delivery", tr("Status isporuke")),
    ("pickup", tr("Status preuzimanja")),
    ("invoice", tr("Status fakturisanja")),
    ("cod", tr("Status isplate otkupa")),
]


@dataclass
class Figures:
    count: int = 0
    delivered: int = 0
    waiting_pickup: int = 0
    postage_sender: Decimal = field(default_factory=lambda: ZERO)
    postage_invoiced: Decimal = field(default_factory=lambda: ZERO)
    cod_total: Decimal = field(default_factory=lambda: ZERO)
    cod_paid: Decimal = field(default_factory=lambda: ZERO)
    returned: int = 0
    return_cost: Decimal = field(default_factory=lambda: ZERO)  # samo vraćene pošiljke sa upisanim troškom
    return_cost_count: int = 0
    packages: int = 0  # pošiljka bez upisanog broja paketa računa se kao jedan paket

    @property
    def not_delivered(self) -> int:
        return self.count - self.delivered

    @property
    def postage_not_invoiced(self) -> Decimal:
        return self.postage_sender - self.postage_invoiced

    @property
    def cod_unpaid(self) -> Decimal:
        return self.cod_total - self.cod_paid


@dataclass
class StatRow:
    label: str
    figures: Figures
    filter: dict | None  # izmene ShipmentFilter-a koje prikazuju ove pošiljke; None = ne može se filtrirati


@dataclass
class Tile:
    """Zbirna vrednost na vrhu statistike; klik otvara filtriranu listu."""

    key: str
    label: str
    value: str
    filter: dict


def _sum(expr):
    return func.coalesce(func.sum(expr, type_=Integer), 0, type_=Integer)


def _per_shipment(item_model):
    return (select(item_model.shipment_id.label("sid"), _sum(item_model.amount).label("amount"))
            .group_by(item_model.shipment_id).subquery())


def _measures():
    inv = _per_shipment(InvoiceItem)
    paid = _per_shipment(CodPayoutItem)
    sender = Shipment.postage_payer == PostagePayer.SENDER.value
    returned = Shipment.delivery_status == DeliveryStatus.RETURNED.value
    cols = [
        func.count(Shipment.id),
        _sum(case((Shipment.delivery_status == DeliveryStatus.DELIVERED.value, 1), else_=0)),
        _sum(case((Shipment.picked_up.is_(False), 1), else_=0)),
        _sum(case((sender, func.coalesce(Shipment.postage, 0)), else_=0)),
        _sum(case((sender, func.coalesce(inv.c.amount, 0)), else_=0)),
        _sum(Shipment.cod_amount),
        _sum(func.coalesce(paid.c.amount, 0)),
        _sum(case((returned, 1), else_=0)),
        _sum(case((returned, func.coalesce(Shipment.return_cost, 0)), else_=0)),
        func.count(case((returned, Shipment.return_cost))),
        _sum(func.coalesce(Shipment.package_count, 1)),
    ]
    return cols, inv, paid


def _figures(row) -> Figures:
    return Figures(int(row[0] or 0), int(row[1] or 0), int(row[2] or 0), from_para(row[3] or 0),
                   from_para(row[4] or 0), from_para(row[5] or 0), from_para(row[6] or 0),
                   int(row[7] or 0), from_para(row[8] or 0), int(row[9] or 0), int(row[10] or 0))


def _query(flt: ShipmentFilter, extra: list):
    cols, inv, paid = _measures()
    stmt = (select(*extra, *cols)
            .outerjoin(inv, inv.c.sid == Shipment.id)
            .outerjoin(paid, paid.c.sid == Shipment.id))
    return _apply_filter(stmt, flt)


def summary(session: Session, flt: ShipmentFilter) -> Figures:
    return _figures(session.execute(_query(flt, [])).one())


def tiles(fig: Figures) -> list[Tile]:
    from dnevnik.money import format_amount

    def money(v):
        return f"{format_amount(v)} RSD"

    return [
        Tile("count", tr("Ukupno pošiljaka"), str(fig.count), {}),
        Tile("delivered", tr("Isporučeno"), str(fig.delivered), {"delivery": DeliveryStatus.DELIVERED.value}),
        Tile("not_delivered", tr("Neisporučeno"), str(fig.not_delivered), {"delivery": NOT_DELIVERED}),
        Tile("returned", tr("Vraćeno"), str(fig.returned), {"delivery": DeliveryStatus.RETURNED.value}),
        Tile("waiting", tr("Čeka preuzimanje"), str(fig.waiting_pickup), {"picked_up": False}),
        Tile("postage", tr("Poštarina (plaća pošiljalac)"), money(fig.postage_sender),
             {"postage_payer": PostagePayer.SENDER.value}),
        Tile("not_invoiced", tr("Nefakturisana poštarina"), money(fig.postage_not_invoiced), {"invoice": NOT_INVOICED_ANY}),
        Tile("return_cost", tr("Trošak povrata"), money(fig.return_cost),
             {"delivery": DeliveryStatus.RETURNED.value}),
        Tile("cod", tr("Ukupan otkup"), money(fig.cod_total), {"with_cod": True}),
        Tile("cod_paid", tr("Isplaćeni otkupi"), money(fig.cod_paid), {"cod_paid": CodStatus.PAID.value}),
        Tile("cod_unpaid", tr("Neisplaćeni otkupi"), money(fig.cod_unpaid), {"cod_paid": NOT_PAID_ANY}),
    ]


def _month_range(year: int, month: int) -> tuple[date, date]:
    end = date(year + (month == 12), month % 12 + 1, 1)
    return date(year, month, 1), date.fromordinal(end.toordinal() - 1)


def breakdown(session: Session, flt: ShipmentFilter, grouping: str) -> list[StatRow]:
    """Raspodela pošiljaka; redovi su poređani prirodno (nazivi abecedno, vreme hronološki, statusi redom)."""
    rows: list[StatRow] = []
    if grouping == "courier":
        stmt = _query(flt, [Courier.id, Courier.name]).join(Courier, Shipment.courier_id == Courier.id) \
            .group_by(Courier.id).order_by(Courier.name)
        for r in session.execute(stmt):
            rows.append(StatRow(r[1], _figures(r[2:]), {"courier_id": r[0]}))
    elif grouping == "company":
        stmt = _query(flt, [Company.id, Company.name]).join(Company, Shipment.company_id == Company.id) \
            .group_by(Company.id).order_by(Company.name)
        for r in session.execute(stmt):
            rows.append(StatRow(r[1], _figures(r[2:]), {"company_id": r[0]}))
    elif grouping in ("year", "month"):
        fmt = "%Y" if grouping == "year" else "%Y-%m"
        key = func.strftime(fmt, SENT_OR_CREATED)  # datum slanja, a dok ga nema — datum unosa
        stmt = _query(flt, [key]).group_by(key).order_by(key)
        for r in session.execute(stmt):
            if grouping == "year":
                rows.append(StatRow(r[0], _figures(r[1:]), {"year": int(r[0])}))
            else:
                y, m = (int(x) for x in r[0].split("-"))
                start, end = _month_range(y, m)
                rows.append(StatRow(f"{MONTHS[m - 1]} {y}.", _figures(r[1:]),
                                    {"year": y, "date_from": start, "date_to": end}))
    else:
        column, enum_cls, fkey = {
            "delivery": (Shipment.delivery_status, DeliveryStatus, "delivery"),
            "pickup": (Shipment.picked_up, None, "picked_up"),
            "invoice": (Shipment.invoice_status, InvoiceStatus, "invoice"),
            "cod": (Shipment.cod_status, CodStatus, "cod_paid"),
        }[grouping]
        found = {r[0]: _figures(r[1:]) for r in session.execute(_query(flt, [column]).group_by(column))}
        if grouping == "pickup":
            for value in (False, True):
                if value in found:
                    rows.append(StatRow(PickupStatus.from_bool(value).label, found[value], {"picked_up": value}))
        else:
            for status in enum_cls:
                if status.value in found:
                    rows.append(StatRow(status.label, found[status.value], {fkey: status.value}))
            if None in found:
                label = tr("Ne odnosi se (plaća primalac / bez iznosa)") if grouping == "invoice" else tr("Bez otkupa")
                rows.append(StatRow(label, found[None], None))
    return rows


MAX_CHART_MONTHS = 12


@dataclass(frozen=True)
class MonthFigures:
    year: int
    month: int
    figures: Figures

    @property
    def label(self) -> str:
        return f"{MONTHS[self.month - 1]} {self.year}."


def monthly_series(session: Session, flt: ShipmentFilter) -> list[MonthFigures]:
    """Meseci redom, i oni bez pošiljaka, do poslednjeg sa pošiljkama (najviše `MAX_CHART_MONTHS`)."""
    found = {(r.filter["date_from"].year, r.filter["date_from"].month): r.figures
             for r in breakdown(session, flt, "month")}
    if not found:
        return []
    first, last = (y * 12 + m - 1 for y, m in (min(found), max(found)))
    keys = [(n // 12, n % 12 + 1) for n in range(max(first, last - MAX_CHART_MONTHS + 1), last + 1)]
    return [MonthFigures(y, m, found.get((y, m)) or Figures()) for y, m in keys]


@dataclass(frozen=True)
class CourierFigures:
    name: str
    count: int
    priced: int  # pošiljke sa upisanom poštarinom, bez obzira na to ko je plaća
    postage: Decimal
    measured: int  # pošiljke za koje se zna da li su kasnile
    late: int

    @property
    def average_postage(self) -> Decimal:
        return (self.postage / self.priced).quantize(Decimal("0.01")) if self.priced else ZERO

    @property
    def late_share(self) -> float:
        return self.late / self.measured if self.measured else 0.0


def courier_comparison(session: Session, flt: ShipmentFilter, late_days: int) -> list[CourierFigures]:
    """Kuriri po broju pošiljaka. Kašnjenje: isporučene sa poznatim datumom isporuke i one koje još kasne (pošiljke u
    transportu kojima rok nije istekao se ne računaju, jer se ishod ne zna)."""
    late, delivered_late = _late(late_days), _delivered_late(late_days)
    known = and_(Shipment.picked_up.is_(True), Shipment.sent_date.is_not(None),
                 Shipment.delivery_status == DeliveryStatus.DELIVERED.value, Shipment.delivered_date.is_not(None))
    count = func.count(Shipment.id)
    stmt = (select(Courier.name, count, _sum(case((Shipment.postage > ZERO, 1), else_=0)),
                   _sum(func.coalesce(Shipment.postage, 0)), _sum(case((or_(late, known), 1), else_=0)),
                   _sum(case((or_(late, delivered_late), 1), else_=0)))
            .join(Courier, Shipment.courier_id == Courier.id).group_by(Courier.id).order_by(count.desc(), Courier.name))
    return [CourierFigures(r[0], r[1], r[2], from_para(r[3]), r[4], r[5])
            for r in session.execute(_apply_filter(stmt, flt))]


def apply(flt: ShipmentFilter, changes: dict | None) -> ShipmentFilter:
    """Novi filter: postojeći opseg (firma, godina...) + izmene iz reda ili zbirne vrednosti."""
    return replace(flt, **(changes or {}))
