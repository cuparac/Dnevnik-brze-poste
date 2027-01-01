"""Finansije: fakture kurira za poštarinu, isplate otkupa, izvedeni statusi i istorija finansijskih izmena.

Poštarina i otkup su odvojene kategorije i nikad se ne sabiraju zajedno:
- **faktura** pokriva poštarinu koju plaća pošiljalac (kurir fakturiše firmi);
- **isplata otkupa** pokriva otkup koji je kurir naplatio od primaoca i isplatio firmi.

Jedna faktura / isplata ima više stavki (pošiljaka), a jedna pošiljka može biti na više faktura / isplata
(delimično fakturisanje i delimične isplate). Statusi pošiljke se računaju iz zbira stavki.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Integer, func, or_, select
from sqlalchemy.orm import Session

from dnevnik.dates import format_date
from dnevnik.db.models import (
    Claim,
    ClaimItem,
    CodPayout,
    CodPayoutItem,
    CodStatus,
    Company,
    Courier,
    FinanceChange,
    Invoice,
    InvoiceItem,
    InvoiceStatus,
    PostagePayer,
    Shipment,
    StatusChange,
    StatusKind,
)
from dnevnik.i18n import tr
from dnevnik.money import ZERO, MoneyError, format_amount, from_para, parse_amount
from dnevnik.services import ValidationError

# Izvor promene statusa u istoriji.
SOURCE_INVOICE = "faktura"
SOURCE_PAYOUT = "isplata"
SOURCE_SHIPMENT = "izmena_posiljke"


# --- izvedeni statusi -----------------------------------------------------------------
def _sum(session: Session, column, shipment_id: int) -> Decimal:
    model = column.class_
    total = session.scalar(
        select(func.coalesce(func.sum(column, type_=Integer), 0, type_=Integer)).where(model.shipment_id == shipment_id)
    )
    return from_para(total or 0)


def invoiced_amount(session: Session, shipment_id: int) -> Decimal:
    return _sum(session, InvoiceItem.amount, shipment_id)


def paid_amount(session: Session, shipment_id: int) -> Decimal:
    return _sum(session, CodPayoutItem.amount, shipment_id)


def invoice_status_for(payer: str, postage: Decimal | None, invoiced: Decimal) -> str | None:
    """None = ne odnosi se (poštarinu plaća primalac ili je snosi kurir, ili nema iznosa)."""
    if payer != PostagePayer.SENDER.value or not postage or postage <= ZERO:
        return None
    if invoiced <= ZERO:
        return InvoiceStatus.NOT_INVOICED.value
    return InvoiceStatus.INVOICED.value if invoiced >= postage else InvoiceStatus.PARTIAL.value


def cod_status_for(cod: Decimal | None, paid: Decimal) -> str | None:
    """None = pošiljka nema otkup."""
    if not cod or cod <= ZERO:
        return None
    if paid <= ZERO:
        return CodStatus.NOT_PAID.value
    return CodStatus.PAID.value if paid >= cod else CodStatus.PARTIAL.value


def _record_status(session: Session, shipment: Shipment, kind: StatusKind, old: str | None, new: str | None,
                   source: str) -> None:
    session.add(StatusChange(
        shipment_id=shipment.id, kind=kind.value, old_value=old, new_value=new or "",
        changed_at=datetime.now(), source=source,
    ))


def recompute_statuses(session: Session, shipment: Shipment, source: str | None) -> None:
    """Ponovo računa status fakturisanja i isplate otkupa; promene upisuje u istoriju (ako je dat izvor)."""
    session.flush()
    new_inv = invoice_status_for(shipment.postage_payer, shipment.postage, invoiced_amount(session, shipment.id))
    new_cod = cod_status_for(shipment.cod_amount, paid_amount(session, shipment.id))
    if new_inv != shipment.invoice_status:
        if source:
            _record_status(session, shipment, StatusKind.INVOICE, shipment.invoice_status, new_inv, source)
        shipment.invoice_status = new_inv
    if new_cod != shipment.cod_status:
        if source:
            _record_status(session, shipment, StatusKind.COD, shipment.cod_status, new_cod, source)
        shipment.cod_status = new_cod


# --- istorija finansijskih izmena -------------------------------------------------------
FIELD_LABELS = {
    "postage": tr("Poštarina"),
    "cod_amount": tr("Otkup"),
    "postage_payer": tr("Plaća poštarinu"),
    "return_cost": tr("Trošak povrata"),
    "delivered_date": tr("Datum isporuke"),
    "invoice": tr("Faktura"),
    "payout": tr("Isplata otkupa"),
    "claim": tr("Reklamacija"),
    "created_at": tr("Datum unosa"),
}


def log_change(session: Session, shipment_id: int | None, field_name: str, old: str | None, new: str | None) -> None:
    if (old or "") == (new or ""):
        return
    session.add(FinanceChange(shipment_id=shipment_id, field=field_name, old_value=old, new_value=new,
                              changed_at=datetime.now()))


def money_text(amount: Decimal | None) -> str:
    return "" if amount is None else f"{format_amount(amount)} RSD"


def payer_text(value: str | None) -> str:
    return PostagePayer(value).label if value else ""


@dataclass
class FinanceEntry:
    changed_at: datetime
    field: str
    old_value: str
    new_value: str


def finance_history(session: Session, shipment_id: int) -> list[FinanceEntry]:
    stmt = (select(FinanceChange).where(FinanceChange.shipment_id == shipment_id)
            .order_by(FinanceChange.changed_at.desc(), FinanceChange.id.desc()))
    return [FinanceEntry(c.changed_at, FIELD_LABELS.get(c.field, c.field), c.old_value or "", c.new_value or "")
            for c in session.scalars(stmt)]


def check_shipment_amounts(session: Session, shipment: Shipment, payer: str, postage: Decimal | None,
                           cod: Decimal, company_id: int, courier_id: int) -> list[str]:
    """Izmena pošiljke ne sme da ostavi fakturisano/isplaćeno veće od iznosa pošiljke, ni da je odvoji od firme i kurira
    dokumenta na kome je. Povratak na firmu i kurira dokumenta je dozvoljen (pošiljke izmenjene pre 1.2.16)."""
    errors = []
    if (company_id, courier_id) != (shipment.company_id, shipment.courier_id):
        for doc, item, name in ((Invoice, InvoiceItem, tr("Faktura")), (CodPayout, CodPayoutItem, tr("Isplata otkupa")),
                                (Claim, ClaimItem, tr("Reklamacija"))):
            if session.scalar(select(doc.id).join(item).where(
                    item.shipment_id == shipment.id,
                    or_(doc.company_id != company_id, doc.courier_id != courier_id)).limit(1)) is not None:
                errors.append(tr("Firma i kurir se ne mogu promeniti dok je pošiljka na dokumentu: {0}. Prvo je uklonite "
                                 "sa njega.", name))
    invoiced = invoiced_amount(session, shipment.id)
    if invoiced > ZERO:
        if payer != PostagePayer.SENDER.value:
            errors.append(tr("Poštarina je već fakturisana ({0}); platilac se ne može promeniti dok se "
                             "pošiljka ne ukloni sa fakture.", money_text(invoiced)))
        elif postage is None or postage < invoiced:
            errors.append(tr("Poštarina ne može biti manja od već fakturisanog iznosa ({0}).", money_text(invoiced)))
    paid = paid_amount(session, shipment.id)
    if paid > ZERO and cod < paid:
        errors.append(tr("Otkup ne može biti manji od već isplaćenog iznosa ({0}).", money_text(paid)))
    return errors


def has_finance_items(session: Session, shipment_id: int) -> bool:
    return invoiced_amount(session, shipment_id) > ZERO or paid_amount(session, shipment_id) > ZERO


# --- fakture i isplate: zajednička logika ----------------------------------------------
@dataclass
class OpenItem:
    """Pošiljka ponuđena za fakturu ili isplatu: ukupan iznos, ranije pokriveno, preostalo."""

    shipment_id: int
    sent_date: date | None
    recipient_name: str
    tracking_number: str | None
    total: Decimal
    covered: Decimal  # na drugim fakturama / isplatama
    amount: Decimal  # na ovoj fakturi / isplati (predlog: preostali iznos)

    @property
    def remaining(self) -> Decimal:
        return self.total - self.covered


@dataclass
class DocumentInput:
    """Faktura (number = broj fakture) ili isplata otkupa (number = broj izvoda/naloga, nije obavezan)."""

    company_id: int | None
    courier_id: int | None
    number: str
    doc_date: date | None
    note: str = ""
    items: list[tuple[int, str]] = field(default_factory=list)  # (id pošiljke, iznos kao tekst)


class _Kind:
    def __init__(self, invoice: bool):
        self.invoice = invoice
        self.doc = Invoice if invoice else CodPayout
        self.item = InvoiceItem if invoice else CodPayoutItem
        self.fk = InvoiceItem.invoice_id if invoice else CodPayoutItem.payout_id
        self.source = SOURCE_INVOICE if invoice else SOURCE_PAYOUT
        self.field = "invoice" if invoice else "payout"
        self.what = tr("poštarina") if invoice else tr("otkup")

    def total(self, s: Shipment) -> Decimal:
        return (s.postage or ZERO) if self.invoice else (s.cod_amount or ZERO)

    def eligible(self, s: Shipment) -> str | None:
        """Razlog zašto pošiljka ne može na dokument, ili None."""
        if s.is_deleted:
            return tr("obrisana je")
        if self.invoice and s.postage_payer != PostagePayer.SENDER.value:
            return (tr("poštarinu snosi kurir") if s.postage_payer == PostagePayer.COURIER.value
                    else tr("poštarinu plaća primalac"))
        if self.total(s) <= ZERO:
            return tr("nema poštarine") if self.invoice else tr("nema otkupa")
        return None

    def label(self, doc) -> str:
        if self.invoice:
            return tr("faktura {0} od {1}", doc.number, format_date(doc.invoice_date))
        ref = f" ({doc.reference})" if doc.reference else ""
        return tr("isplata od {0}{1}", format_date(doc.payout_date), ref)


INVOICE = _Kind(True)
PAYOUT = _Kind(False)


def _covered(session: Session, kind: _Kind, shipment_id: int, exclude_doc_id: int | None) -> Decimal:
    stmt = select(func.coalesce(func.sum(kind.item.amount, type_=Integer), 0, type_=Integer)).where(
        kind.item.shipment_id == shipment_id)
    if exclude_doc_id is not None:
        stmt = stmt.where(kind.fk != exclude_doc_id)
    return from_para(session.scalar(stmt) or 0)


def _open_items(session: Session, kind: _Kind, shipment_ids: list[int],
                doc_id: int | None = None) -> tuple[list[OpenItem], int | None, int | None]:
    """Proverava pošiljke (ista firma i kurir, ima šta da se pokrije) i predlaže iznose."""
    errors: list[str] = []
    items: list[OpenItem] = []
    companies, couriers = set(), set()
    current = {}
    if doc_id is not None:
        current = {i.shipment_id: i.amount for i in session.scalars(select(kind.item).where(kind.fk == doc_id))}
    for sid in shipment_ids:
        s = session.get(Shipment, sid)
        if s is None:
            continue
        reason = kind.eligible(s)
        name = f"{s.recipient_name} ({format_date(s.sent_date or s.created_at.date())})"
        if reason:
            errors.append(f"{name}: {reason}.")
            continue
        covered = _covered(session, kind, sid, doc_id)
        total = kind.total(s)
        if sid in current:
            amount = current[sid]
        else:
            amount = total - covered
            if amount <= ZERO:
                errors.append(tr("{0}: {1} je već u potpunosti ", name, kind.what)
                              + (tr("fakturisana.") if kind.invoice else tr("isplaćen.")))
                continue
        companies.add(s.company_id)
        couriers.add(s.courier_id)
        items.append(OpenItem(sid, s.sent_date, s.recipient_name, s.tracking_number, total, covered, amount))
    if len(companies) > 1:
        errors.append(tr("Označene pošiljke su iz različitih firmi; ") + (tr("faktura") if kind.invoice else tr("isplata"))
                      + tr(" se pravi za jednu firmu."))
    if len(couriers) > 1:
        errors.append(tr("Označene pošiljke su kod različitih kurirskih službi; ")
                      + (tr("faktura") if kind.invoice else tr("isplata")) + tr(" se pravi za jednog kurira."))
    if errors:
        raise ValidationError(errors)
    if not items:
        raise ValidationError([tr("Nema pošiljaka za ") + (tr("fakturu.") if kind.invoice else tr("isplatu otkupa."))])
    return items, next(iter(companies)), next(iter(couriers))


def _validate_document(session: Session, kind: _Kind, data: DocumentInput, doc_id: int | None) -> tuple[dict, dict]:
    errors: list[str] = []
    number = (data.number or "").strip()
    if kind.invoice and not number:
        errors.append(tr("Broj fakture je obavezan."))
    if data.doc_date is None:
        errors.append(tr("Datum ") + (tr("fakture") if kind.invoice else tr("isplate")) + tr(" je obavezan."))
    company = session.get(Company, data.company_id) if data.company_id else None
    courier = session.get(Courier, data.courier_id) if data.courier_id else None
    if company is None:
        errors.append(tr("Firma je obavezna."))
    if courier is None:
        errors.append(tr("Kurirska služba je obavezna."))
    if kind.invoice and number and company and courier:
        stmt = select(Invoice.id).where(Invoice.company_id == company.id, Invoice.courier_id == courier.id,
                                        func.lower(Invoice.number) == number.lower())
        if doc_id is not None:
            stmt = stmt.where(Invoice.id != doc_id)
        if session.scalar(stmt) is not None:
            errors.append(tr("Faktura broj „{0}“ za {1} već postoji.", number, courier.name))
    if not data.items:
        errors.append(tr("Dodajte bar jednu pošiljku."))
    amounts: dict[int, Decimal] = {}
    for sid, text in data.items:
        s = session.get(Shipment, sid)
        if s is None:
            errors.append(tr("Pošiljka ne postoji."))
            continue
        name = f"{s.recipient_name} ({format_date(s.sent_date or s.created_at.date())})"
        reason = kind.eligible(s)
        if reason:
            errors.append(f"{name}: {reason}.")
            continue
        if company and s.company_id != company.id or courier and s.courier_id != courier.id:
            errors.append(tr("{0}: pošiljka nije iste firme i kurira kao dokument.", name))
            continue
        try:
            amount = parse_amount(text)
        except MoneyError:
            errors.append(tr("{0}: neispravan iznos.", name))
            continue
        if amount <= ZERO:
            errors.append(tr("{0}: iznos mora biti veći od nule.", name))
            continue
        remaining = kind.total(s) - _covered(session, kind, sid, doc_id)
        if amount > remaining:
            errors.append(tr("{0}: iznos {1} je veći od preostalog ({2}).", name, money_text(amount), money_text(remaining)))
            continue
        amounts[sid] = amount
    if errors:
        raise ValidationError(errors)
    values = dict(company_id=company.id, courier_id=courier.id, note=(data.note or "").strip() or None)
    if kind.invoice:
        values.update(number=number, invoice_date=data.doc_date)
    else:
        values.update(reference=number or None, payout_date=data.doc_date)
    return values, amounts


def _save(session: Session, kind: _Kind, data: DocumentInput, doc_id: int | None):
    values, amounts = _validate_document(session, kind, data, doc_id)
    if doc_id is None:
        doc = kind.doc(**values, created_at=datetime.now())
        session.add(doc)
        session.flush()
        old_items: dict[int, Decimal] = {}
    else:
        doc = session.get(kind.doc, doc_id)
        old_items = {i.shipment_id: i.amount for i in doc.items}
        for key, value in values.items():
            setattr(doc, key, value)
        for item in list(doc.items):
            if item.shipment_id not in amounts:
                doc.items.remove(item)
            else:
                item.amount = amounts[item.shipment_id]
    for sid, amount in amounts.items():
        if sid not in old_items:
            doc.items.append(kind.item(shipment_id=sid, amount=amount))
    session.flush()
    label = kind.label(doc)
    for sid in set(old_items) | set(amounts):
        old = f"{label}: {money_text(old_items[sid])}" if sid in old_items else None
        new = f"{label}: {money_text(amounts[sid])}" if sid in amounts else None
        log_change(session, sid, kind.field, old, new)
        recompute_statuses(session, session.get(Shipment, sid), kind.source)
    session.commit()
    return doc


def _delete(session: Session, kind: _Kind, doc_id: int) -> None:
    doc = session.get(kind.doc, doc_id)
    if doc is None:
        raise ValidationError([tr("Dokument ne postoji.")])
    label = kind.label(doc)
    items = [(i.shipment_id, i.amount) for i in doc.items]
    session.delete(doc)
    session.flush()
    for sid, amount in items:
        log_change(session, sid, kind.field, f"{label}: {money_text(amount)}", tr("obrisano"))
        recompute_statuses(session, session.get(Shipment, sid), kind.source)
    session.commit()


# --- javne funkcije: fakture ------------------------------------------------------------
def invoice_candidates(session: Session, shipment_ids: list[int]) -> tuple[list[OpenItem], int, int]:
    """Za označene pošiljke: stavke nove fakture (preostala poštarina), firma i kurir."""
    return _open_items(session, INVOICE, shipment_ids)


def invoice_items(session: Session, invoice_id: int) -> list[OpenItem]:
    ids = list(session.scalars(select(InvoiceItem.shipment_id).where(InvoiceItem.invoice_id == invoice_id)))
    return _open_items(session, INVOICE, ids, invoice_id)[0] if ids else []


def create_invoice(session: Session, data: DocumentInput) -> Invoice:
    return _save(session, INVOICE, data, None)


def update_invoice(session: Session, invoice_id: int, data: DocumentInput) -> Invoice:
    return _save(session, INVOICE, data, invoice_id)


def delete_invoice(session: Session, invoice_id: int) -> None:
    _delete(session, INVOICE, invoice_id)


# --- javne funkcije: isplate otkupa -----------------------------------------------------
def payout_candidates(session: Session, shipment_ids: list[int]) -> tuple[list[OpenItem], int, int]:
    return _open_items(session, PAYOUT, shipment_ids)


def payout_items(session: Session, payout_id: int) -> list[OpenItem]:
    ids = list(session.scalars(select(CodPayoutItem.shipment_id).where(CodPayoutItem.payout_id == payout_id)))
    return _open_items(session, PAYOUT, ids, payout_id)[0] if ids else []


def create_payout(session: Session, data: DocumentInput) -> CodPayout:
    return _save(session, PAYOUT, data, None)


def update_payout(session: Session, payout_id: int, data: DocumentInput) -> CodPayout:
    return _save(session, PAYOUT, data, payout_id)


def delete_payout(session: Session, payout_id: int) -> None:
    _delete(session, PAYOUT, payout_id)


# --- spiskovi ---------------------------------------------------------------------------
@dataclass
class DocumentRow:
    id: int
    doc_date: date
    number: str
    company_name: str
    courier_name: str
    count: int
    total: Decimal
    note: str


def _list(session: Session, kind: _Kind, company_id: int | None, year: int | None) -> list[DocumentRow]:
    doc = kind.doc
    date_col = Invoice.invoice_date if kind.invoice else CodPayout.payout_date
    number_col = Invoice.number if kind.invoice else CodPayout.reference
    stmt = (
        select(doc.id, date_col, number_col, Company.name, Courier.name, func.count(kind.item.id),
               func.coalesce(func.sum(kind.item.amount, type_=Integer), 0, type_=Integer), doc.note)
        .join(Company, doc.company_id == Company.id)
        .join(Courier, doc.courier_id == Courier.id)
        .outerjoin(kind.item, kind.fk == doc.id)
        .group_by(doc.id)
        .order_by(date_col.desc(), doc.id.desc())
    )
    if company_id is not None:
        stmt = stmt.where(doc.company_id == company_id)
    if year is not None:
        stmt = stmt.where(date_col >= date(year, 1, 1), date_col <= date(year, 12, 31))
    return [DocumentRow(r[0], r[1], r[2] or "", r[3], r[4], r[5], from_para(r[6]), r[7] or "")
            for r in session.execute(stmt)]


def list_invoices(session: Session, company_id: int | None = None, year: int | None = None) -> list[DocumentRow]:
    return _list(session, INVOICE, company_id, year)


def list_payouts(session: Session, company_id: int | None = None, year: int | None = None) -> list[DocumentRow]:
    return _list(session, PAYOUT, company_id, year)


def invoice_to_input(session: Session, invoice_id: int) -> DocumentInput:
    inv = session.get(Invoice, invoice_id)
    return DocumentInput(inv.company_id, inv.courier_id, inv.number, inv.invoice_date, inv.note or "",
                         [(i.shipment_id, format_amount(i.amount)) for i in inv.items])


def payout_to_input(session: Session, payout_id: int) -> DocumentInput:
    p = session.get(CodPayout, payout_id)
    return DocumentInput(p.company_id, p.courier_id, p.reference or "", p.payout_date, p.note or "",
                         [(i.shipment_id, format_amount(i.amount)) for i in p.items])


@dataclass
class ShipmentDocument:
    kind: str  # „Faktura“ ili „Isplata otkupa“
    label: str
    amount: Decimal


def shipment_documents(session: Session, shipment_id: int) -> list[ShipmentDocument]:
    """Fakture i isplate na kojima je pošiljka (za prikaz u istoriji)."""
    out = []
    for item in session.scalars(select(InvoiceItem).where(InvoiceItem.shipment_id == shipment_id)):
        out.append(ShipmentDocument(tr("Faktura"), INVOICE.label(item.invoice), item.amount))
    for item in session.scalars(select(CodPayoutItem).where(CodPayoutItem.shipment_id == shipment_id)):
        out.append(ShipmentDocument(tr("Isplata otkupa"), PAYOUT.label(item.payout), item.amount))
    return out


# --- dokument za štampu (PDF) -----------------------------------------------------------
@dataclass
class DocumentLine:
    sent_date: date | None
    recipient_name: str
    city: str
    tracking_number: str
    total: Decimal  # cela poštarina / ceo otkup pošiljke
    amount: Decimal  # deo na ovom dokumentu


@dataclass
class DocumentDetail:
    invoice: bool
    number: str  # broj fakture / broj izvoda ili naloga (može biti prazan kod isplate)
    doc_date: date
    company_name: str
    company_details: list[str]  # PIB, matični broj, adresa (samo ono što je upisano)
    courier_name: str
    note: str
    lines: list[DocumentLine]

    @property
    def total(self) -> Decimal:
        return sum((line.amount for line in self.lines), ZERO)

    @property
    def title(self) -> str:
        if self.invoice:
            return tr("Faktura kurira broj {0}", self.number)
        return tr("Isplata otkupa") + (f" — {self.number}" if self.number else "")


def company_details(c: Company) -> list[str]:
    """Podaci firme za zaglavlje dokumenta: PIB, matični broj, adresa (samo ono što je upisano)."""
    details = []
    if c.pib:
        details.append(f"PIB: {c.pib}")
    if c.registration_number:
        details.append(tr("Matični broj: {0}", c.registration_number))
    address = ", ".join(x for x in (c.address, c.city) if x)
    if address:
        details.append(tr("Adresa: {0}", address))
    return details


def document_detail(session: Session, invoice: bool, doc_id: int) -> DocumentDetail:
    """Podaci fakture ili isplate otkupa za štampu: zaglavlje i stavke (pošiljke po datumu slanja)."""
    kind = INVOICE if invoice else PAYOUT
    doc = session.get(kind.doc, doc_id)
    if doc is None:
        raise ValidationError([tr("Dokument ne postoji.")])
    c = doc.company
    lines = [
        DocumentLine(i.shipment.sent_date, i.shipment.recipient_name, i.shipment.city or "",
                     i.shipment.tracking_number or "", kind.total(i.shipment), i.amount)
        for i in doc.items
    ]
    lines.sort(key=lambda line: (line.sent_date or date.max, line.recipient_name.lower()))
    return DocumentDetail(
        invoice=invoice,
        number=(doc.number if invoice else doc.reference) or "",
        doc_date=doc.invoice_date if invoice else doc.payout_date,
        company_name=c.name, company_details=company_details(c), courier_name=doc.courier.name,
        note=doc.note or "", lines=lines,
    )
