"""Pošiljke: unos, izmena, kopiranje, brisanje, ručni statusi sa istorijom, pregled sa filterima, zbirovi."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Date, Integer, Select, and_, case, extract, func, or_, select, type_coerce
from sqlalchemy.orm import Session

from dnevnik.db.models import (
    Claim,
    ClaimItem,
    ClaimStatus,
    CodPayoutItem,
    DELETION_LABELS,
    CodStatus,
    Company,
    Courier,
    DeliveryStatus,
    FinanceChange,
    InvoiceItem,
    InvoiceStatus,
    PickupStatus,
    PostagePayer,
    RecipientKind,
    Shipment,
    StatusChange,
    StatusKind,
)
from dnevnik.dates import format_date
from dnevnik.money import ZERO, MoneyError, format_amount, from_para, parse_amount
from dnevnik.db.session import fold_text, id_in, sql_fold
from dnevnik.i18n import tr
from dnevnik.services import ValidationError, clean_text
from dnevnik.services import finance, pricing
from dnevnik.services.settings import get_setting, set_setting
from dnevnik.services.recipients import _sql_digits, phone_digits, resolve_recipient
from dnevnik.services.tracking import compact, normalize_tracking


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
    recipient_id: int | None = None
    recipient_kind: RecipientKind = RecipientKind.PERSON
    address: str = ""
    city: str = ""
    note: str = ""
    picked_up: bool = False
    recipient_pib: str = ""  # samo za pravno lice; čuva se kod primaoca (zahtev vlasnika 2026-12-10)
    package_type: str = ""  # vrsta iz cenovnika kurira („Pojedinačni paket“ ili posebna stavka); prazno = ručno
    weights: list[str] = field(default_factory=list)  # težine paketa u kg (tekst iz forme), za „Pojedinačni paket“
    package_prices: list[str] = field(default_factory=list)  # cena upisana za paket (isti redosled kao `weights`)
    package_articles: list[list[str]] = field(default_factory=list)  # artikli u svakom paketu
    article_codes: dict[str, str] = field(default_factory=dict)  # naziv → šifra, za artikle izabrane sa spiska
    package_count: int | None = None  # broj komada za ostale vrste (npr. guma); za pakete se računa
    created_date: date | None = None  # datum unosa; None = ne menja se
    delivery_status: DeliveryStatus = DeliveryStatus.IN_TRANSIT
    delivered_date: date | None = None  # samo za „Isporučena“; prazno = ne zna se
    return_cost: str = ""  # trošak povrata (samo za „Vraćena“); prazno = nije upisan


# Datum slanja je datum kada je kurir preuzeo pošiljku (prazan dok ne preuzme). Filteri po datumu i godini,
# statistika i redosled koriste datum slanja, a dok ga nema — datum unosa (odluka vlasnika 2026-12-07).
SENT_OR_CREATED = type_coerce(func.coalesce(Shipment.sent_date, func.date(Shipment.created_at)), Date)
# Odgovor kurira iz poslednje reklamacije u kojoj je pošiljka; NULL = nije reklamirana.
CLAIM_STATUS = (select(ClaimItem.status).where(ClaimItem.shipment_id == Shipment.id).order_by(ClaimItem.id.desc())
                .limit(1).correlate(Shipment).scalar_subquery())

# Posebne vrednosti filtera (pored pojedinačnih statusa).
NOT_DELIVERED = "neisporucene"
NOT_INVOICED_ANY = "nefakturisane"  # nije fakturisano ili delimično
NOT_PAID_ANY = "neisplaceni"  # otkup nije isplaćen ili je delimično
LATE = "kasne"  # kurir je preuzeo, a nije isporučeno više od `late_days` dana
DELIVERED_LATE = "isporucene_kasno"  # isporučeno više od `late_days` dana posle slanja
RETURNED_NO_COST = "vracene_bez_troska"  # vraćena, a trošak povrata nije upisan
COD_LATE = "otkup_kasni"  # isporučeno pre više od `cod_late_days` dana, a otkup nije (ceo) isplaćen

# Rokovi posle kojih pošiljka / otkup „kasni“ (Podešavanja → Rokovi; 1.2.2, zahtev vlasnika).
LATE_DAYS_SETTING, COD_LATE_DAYS_SETTING = "rok.isporuka_dana", "rok.otkup_dana"
DEFAULT_LATE_DAYS, DEFAULT_COD_LATE_DAYS = 5, 14
MAX_LATE_DAYS = 365
# Reklamacije (1.2.11): posebne vrednosti filtera i rok za odgovor kurira.
NOT_CLAIMED = "nereklamirane"  # poštarinu snosi kurir, a pošiljka nije ni u jednoj reklamaciji
CLAIM_LATE = "bez_odgovora"  # reklamacija čeka odgovor duže od `claim_days` dana
CLAIM_DAYS_SETTING, DEFAULT_CLAIM_DAYS = "rok.reklamacija_dana", 15
SOURCE_IMPORT = "uvoz"  # izvor u istoriji: uvoz iz Excel-a
SOURCE_HANDOVER = "predaja"  # izvor u istoriji: prozor „Predaja kuriru“


@dataclass
class ShipmentFilter:
    """None znači „bez ograničenja“ (npr. company_id=None je „Sve firme“)."""

    company_id: int | None = None
    year: int | None = None
    search: str = ""
    date_from: date | None = None
    date_to: date | None = None
    courier_id: int | None = None
    picked_up: bool | None = None
    delivery: str | None = None  # vrednost DeliveryStatus, NOT_DELIVERED, LATE, DELIVERED_LATE ili RETURNED_NO_COST
    postage_payer: str | None = None
    with_cod: bool | None = None
    recipient_id: int | None = None
    invoice: str | None = None  # vrednost InvoiceStatus ili NOT_INVOICED_ANY
    cod_paid: str | None = None  # vrednost CodStatus, NOT_PAID_ANY ili COD_LATE
    late_days: int = DEFAULT_LATE_DAYS
    cod_late_days: int = DEFAULT_COD_LATE_DAYS
    claim: str | None = None  # vrednost ClaimStatus, NOT_CLAIMED ili CLAIM_LATE
    claim_days: int = DEFAULT_CLAIM_DAYS


# Unapred definisani pregledi.
PRESET_VIEWS: list[tuple[str, dict]] = [
    (tr("Sve pošiljke"), {}),
    (tr("Čekaju preuzimanje"), {"picked_up": False}),
    (tr("U transportu"), {"delivery": DeliveryStatus.IN_TRANSIT.value}),
    (tr("Nisu isporučene"), {"delivery": NOT_DELIVERED}),
    (tr("Nisu fakturisane"), {"invoice": NOT_INVOICED_ANY}),
    (tr("Otkupi nisu isplaćeni"), {"cod_paid": NOT_PAID_ANY}),
    (tr("Kasne sa isporukom"), {"delivery": LATE}),
    (tr("Isporučene sa zakašnjenjem"), {"delivery": DELIVERED_LATE}),
    (tr("Otkup kasni"), {"cod_paid": COD_LATE}),
    (tr("Vraćene bez troška"), {"delivery": RETURNED_NO_COST}),
    (tr("Za reklamaciju"), {"claim": NOT_CLAIMED}),
    (tr("Reklamacije bez odgovora"), {"claim": CLAIM_LATE}),
]


@dataclass(slots=True)
class ShipmentRow:
    id: int
    created_at: datetime
    sent_date: date | None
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
    recipient_kind: str | None
    address: str | None
    city: str | None
    note: str | None
    invoice_status: str | None = None
    cod_status: str | None = None
    package_type: str | None = None  # samo za izvoz (u tabeli se ne prikazuje)
    weight_g: int | None = None
    return_cost: Decimal | None = None  # samo dok je status „Vraćena“
    delivered_date: date | None = None
    claim_status: str | None = None
    package_count: int | None = None
    number: int = 0  # redni broj po unosu (entry_numbers): u izabranoj firmi ili kroz sve firme


@dataclass
class Totals:
    """Poštarina i otkup su odvojene kategorije."""

    count: int = 0
    postage_sender: Decimal = field(default_factory=lambda: ZERO)
    cod_total: Decimal = field(default_factory=lambda: ZERO)
    postage_invoiced: Decimal = field(default_factory=lambda: ZERO)
    cod_paid: Decimal = field(default_factory=lambda: ZERO)
    postage_recipient: Decimal = field(default_factory=lambda: ZERO)  # kada je iznos poznat
    postage_courier: Decimal = field(default_factory=lambda: ZERO)  # snosi kurir: ne fakturiše se
    weight_g: int = 0  # ukupna težina pošiljaka sa upisanom težinom (grami)
    weight_count: int = 0  # koliko pošiljaka ima upisanu težinu
    returned: int = 0
    return_cost: Decimal = field(default_factory=lambda: ZERO)  # zbir upisanih troškova povrata vraćenih pošiljaka
    return_cost_count: int = 0  # za koliko vraćenih je trošak upisan

    @property
    def postage_not_invoiced(self) -> Decimal:
        return self.postage_sender - self.postage_invoiced

    @property
    def cod_unpaid(self) -> Decimal:
        return self.cod_total - self.cod_paid


@dataclass
class HistoryEntry:
    changed_at: datetime
    kind: str
    old_label: str
    new_label: str
    source: str


SORT_COLUMNS = {
    "id": Shipment.id,
    "created_at": Shipment.created_at,
    "sent_date": SENT_OR_CREATED,
    "company_name": Company.name,
    "courier_name": Courier.name,
    "recipient_name": Shipment.recipient_name,
    "recipient_phone": Shipment.recipient_phone,
    "article": Shipment.article,
    "postage_payer": Shipment.postage_payer,
    "postage": Shipment.postage,
    "cod_amount": Shipment.cod_amount,
    "tracking_number": Shipment.tracking_number,
    "picked_up": Shipment.picked_up,
    "delivery_status": Shipment.delivery_status,
    "delivered_date": Shipment.delivered_date,
    "recipient_kind": Shipment.recipient_kind,
    "address": Shipment.address,
    "city": Shipment.city,
    "note": Shipment.note,
    "invoice_status": Shipment.invoice_status,
    "cod_status": Shipment.cod_status,
    "claim_status": CLAIM_STATUS,
}


def _optional_amount(text: str, label: str, errors: list[str]) -> Decimal | None:
    if not (text or "").strip():
        return None
    try:
        amount = parse_amount(text)
    except MoneyError:
        errors.append(tr("{0}: neispravan iznos.", label))
        return None
    if amount < 0:
        errors.append(tr("{0}: iznos ne može biti negativan.", label))
        return None
    return amount


def _validate(session: Session, data: ShipmentInput, existing: Shipment | None) -> dict:
    errors: list[str] = []
    company = session.get(Company, data.company_id) if data.company_id else None
    if company is None:
        errors.append(tr("Firma pošiljalac je obavezna."))
    elif company.is_archived and (existing is None or existing.company_id != company.id):
        errors.append(tr("Izabrana firma je arhivirana i ne može se koristiti za nove pošiljke."))
    courier = session.get(Courier, data.courier_id) if data.courier_id else None
    if courier is None:
        errors.append(tr("Kurirska služba je obavezna."))
    if not (data.recipient_name or "").strip():
        errors.append(tr("Primalac je obavezan."))
    pib = _recipient_pib(data)
    if pib and not (pib.isdigit() and len(pib) == 9):
        errors.append(tr("PIB primaoca mora imati tačno 9 cifara."))
    package_type = (data.package_type or "").strip() or None
    packages: list[pricing.Package] = []
    count = data.package_count if package_type else None
    if package_type == pricing.PACKAGE:
        try:
            packages = pricing.parse_packages(data.weights, data.package_prices, data.package_articles)
            count = len(packages)
            if not packages:
                errors.append(tr("Težina paketa: upišite težinu bar jednog paketa."))
        except ValueError as err:
            errors.append(tr("Težina paketa: {0}", err))
    elif count is not None and not 1 <= count <= pricing.MAX_COUNT:
        errors.append(tr("Broj paketa mora biti od 1 do {0}.", pricing.MAX_COUNT))
    if data.created_date is not None and data.created_date > date.today():
        errors.append(tr("Datum unosa ne može biti u budućnosti."))
    postage = _optional_amount(data.postage, tr("Poštarina"), errors)
    cod = _optional_amount(data.cod_amount, tr("Otkup"), errors)
    if data.postage_payer == PostagePayer.SENDER and postage is None and not errors:
        errors.append(tr("Poštarina je obavezna kada je plaća pošiljalac."))
    return_cost = _optional_amount(data.return_cost, tr("Trošak povrata"), errors)
    tracking, tracking_errors = normalize_tracking(courier, data.tracking_number)
    errors += tracking_errors
    delivered = _input_delivered(data)
    sent = data.sent_date or (sent_on_pickup(delivered) if data.picked_up else None)
    # Ranije sačuvani datumi se ne proveravaju ponovo, da ne bi smetali izmeni ostalih podataka.
    if existing is None or (sent, delivered) != (existing.sent_date, existing.delivered_date):
        if sent is not None and sent > date.today():
            errors.append(tr("Datum slanja ne može biti u budućnosti."))
        errors += _delivered_errors(sent, delivered)
    if existing is not None and not errors:
        errors += finance.check_shipment_amounts(
            session, existing, PostagePayer(data.postage_payer).value, postage, cod if cod is not None else ZERO,
            company.id, courier.id)
    if errors:
        raise ValidationError(errors)
    from dnevnik.services.article_stats import codes_for, package_articles

    article = clean_text(data.article)
    if (existing is not None and len(packages) == 1 and packages[0].articles and article != existing.article
            and pricing.join_details(packages) == existing.package_details):
        # Promenjeno je samo polje Artikal: isti artikli idu i u paket, jer izveštaj o artiklima broji po paketima.
        packages = [replace(packages[0], articles=package_articles(article, packages[0].articles))]

    return dict(
        article_codes=codes_for(session, data.article, packages, data.article_codes),
        company_id=company.id,
        courier_id=courier.id,
        sent_date=sent,
        recipient_name=data.recipient_name.strip(),
        recipient_phone=clean_text(data.recipient_phone),
        recipient_kind=RecipientKind(data.recipient_kind).value,
        package_type=package_type,
        weight_g=sum(p.weight_g for p in packages) or None,
        package_weights=pricing.join_weights([p.weight_g for p in packages]),
        package_details=pricing.join_details(packages),
        package_count=count,
        address=clean_text(data.address),
        city=clean_text(data.city),
        article=article,
        postage_payer=PostagePayer(data.postage_payer).value,
        postage=postage,
        cod_amount=cod if cod is not None else ZERO,
        return_cost=return_cost,
        tracking_number=tracking,
        note=clean_text(data.note),
    )


def _input_delivered(data: ShipmentInput) -> date | None:
    return data.delivered_date if DeliveryStatus(data.delivery_status) == DeliveryStatus.DELIVERED else None


def sent_on_pickup(delivered: date | None, day: date | None = None) -> date:
    """Datum slanja uz „Kurir preuzeo“: izabrani ili današnji dan, a najviše dan isporuke (kad se označi naknadno)."""
    return min(filter(None, (day or date.today(), delivered)))


def _delivered_errors(sent: date | None, delivered: date | None) -> list[str]:
    if delivered is None:
        return []
    if delivered > date.today():
        return [tr("Datum isporuke ne može biti u budućnosti.")]
    if sent is not None and delivered < sent:
        return [tr("Datum isporuke ({0}) je pre datuma slanja ({1}).", format_date(delivered), format_date(sent))]
    return []


def _recipient_pib(data: ShipmentInput) -> str:
    """PIB važi samo za pravno lice (za fizičko lice se ne upisuje)."""
    if RecipientKind(data.recipient_kind) != RecipientKind.COMPANY:
        return ""
    return (data.recipient_pib or "").strip()


def _link_recipient(session: Session, data: ShipmentInput, values: dict) -> int:
    recipient = resolve_recipient(
        session, data.recipient_id, values["recipient_name"], values["recipient_phone"] or "",
        RecipientKind(data.recipient_kind), values["address"] or "", values["city"] or "", _recipient_pib(data),
    )
    session.flush()
    return recipient.id


def create_shipment(session: Session, data: ShipmentInput, commit: bool = True) -> Shipment:
    """Čuva novu pošiljku odmah u bazu; novi primalac se automatski dodaje u bazu primalaca.

    `commit=False` koristi uvoz iz Excel-a: svi redovi se upisuju u jednoj transakciji.
    """
    values = _validate(session, data, None)
    values["recipient_id"] = _link_recipient(session, data, values)
    shipment = Shipment(
        **values,
        created_at=_created_at(data, datetime.now()),
        picked_up=bool(data.picked_up),
        delivery_status=DeliveryStatus(data.delivery_status).value,
        delivered_date=_input_delivered(data),
        is_deleted=False,
    )
    session.add(shipment)
    finance.recompute_statuses(session, shipment, None)
    if commit:
        session.commit()
    else:
        session.flush()
    return shipment


def _created_at(data: ShipmentInput, current: datetime) -> datetime:
    """Izabrani datum unosa uz postojeće vreme (redosled pošiljaka istog dana ostaje)."""
    return datetime.combine(data.created_date, current.time()) if data.created_date else current


def _get_active(session: Session, shipment_id: int) -> Shipment:
    shipment = session.get(Shipment, shipment_id)
    if shipment is None or shipment.is_deleted:
        raise ValidationError([tr("Pošiljka ne postoji ili je obrisana.")])
    return shipment


def update_shipment(session: Session, shipment_id: int, data: ShipmentInput, commit: bool = True,
                    source: str = "rucno") -> Shipment:
    """Izmena pošiljke; promene statusa preuzimanja i isporuke se upisuju u istoriju (izvor: ručno ili uvoz)."""
    shipment = _get_active(session, shipment_id)
    values = _validate(session, data, shipment)
    values["recipient_id"] = _link_recipient(session, data, values)
    finance.log_change(session, shipment.id, "postage_payer", finance.payer_text(shipment.postage_payer),
                       finance.payer_text(values["postage_payer"]))
    finance.log_change(session, shipment.id, "postage", finance.money_text(shipment.postage),
                       finance.money_text(values["postage"]))
    finance.log_change(session, shipment.id, "cod_amount", finance.money_text(shipment.cod_amount),
                       finance.money_text(values["cod_amount"]))
    finance.log_change(session, shipment.id, "return_cost", finance.money_text(shipment.return_cost),
                       finance.money_text(values["return_cost"]))
    created = _created_at(data, shipment.created_at)
    finance.log_change(session, shipment.id, "created_at", format_date(shipment.created_at.date()),
                       format_date(created.date()))
    shipment.created_at = created
    for key, value in values.items():
        setattr(shipment, key, value)
    shipment.updated_at = datetime.now()
    finance.recompute_statuses(session, shipment, finance.SOURCE_SHIPMENT)
    _change_pickup(session, shipment, bool(data.picked_up), source, set_date=False)  # datum je iz unosa
    _change_delivery(session, shipment, DeliveryStatus(data.delivery_status), source, data.delivered_date, exact=True)
    if commit:
        session.commit()
    else:
        session.flush()
    return shipment


def shipment_to_input(session: Session, shipment_id: int) -> ShipmentInput:
    from dnevnik.services.article_stats import split_codes

    s = _get_active(session, shipment_id)
    packages = pricing.split_packages(s.package_weights, s.weight_g, s.package_details)
    return ShipmentInput(
        company_id=s.company_id, courier_id=s.courier_id, sent_date=s.sent_date,
        recipient_name=s.recipient_name, recipient_phone=s.recipient_phone or "", article=s.article or "",
        postage_payer=PostagePayer(s.postage_payer),
        postage="" if s.postage is None else format_amount(s.postage),
        cod_amount="" if not s.cod_amount else format_amount(s.cod_amount),
        tracking_number=s.tracking_number or "", recipient_id=s.recipient_id,
        recipient_kind=RecipientKind(s.recipient_kind or RecipientKind.PERSON.value),
        address=s.address or "", city=s.city or "", note=s.note or "",
        picked_up=bool(s.picked_up), delivery_status=DeliveryStatus(s.delivery_status),
        delivered_date=s.delivered_date,
        recipient_pib=(s.recipient.pib or "") if s.recipient is not None else "",
        package_type=s.package_type or "",
        weights=[pricing.format_weight(p.weight_g) for p in packages],
        package_prices=["" if p.price is None else format_amount(p.price) for p in packages],
        package_articles=[list(p.articles) for p in packages],
        package_count=s.package_count,
        article_codes=split_codes(s.article_codes),
        created_date=s.created_at.date(),
        return_cost="" if s.return_cost is None else format_amount(s.return_cost),
    )


def copy_input(session: Session, shipment_id: int) -> ShipmentInput:
    """Podaci za novu pošiljku napravljenu kopiranjem: bez datuma slanja i broja pošiljke, početni statusi."""
    data = shipment_to_input(session, shipment_id)
    data.sent_date = data.created_date = None
    data.tracking_number = ""
    data.picked_up = False
    data.delivery_status = DeliveryStatus.IN_TRANSIT
    data.delivered_date = None
    data.return_cost = ""
    if data.postage_payer == PostagePayer.COURIER:  # važilo je samo za tu pošiljku
        data.postage_payer = PostagePayer.SENDER
    return data


def delete_shipments(session: Session, shipment_ids: list[int]) -> int:
    """Brisanje (posle potvrde u prozoru). Zapis ostaje u bazi označen kao obrisan, radi zaštite od greške.

    Pošiljka koja je na fakturi ili isplati otkupa se ne briše (prvo se ukloni sa dokumenta).
    """
    blocked = []
    for sid in shipment_ids:
        shipment = session.get(Shipment, sid)
        if shipment is not None and not shipment.is_deleted and finance.has_finance_items(session, sid):
            when = shipment.sent_date or shipment.created_at.date()
            blocked.append(f"{shipment.recipient_name} ({format_date(when)})")
    if blocked:
        raise ValidationError(
            [tr("Ove pošiljke su na fakturi ili isplati otkupa i ne mogu se obrisati: ") + ", ".join(blocked) + ".",
             tr("Prvo ih uklonite sa fakture / isplate (Finansije).")])
    claimed = [s.recipient_name for s in session.scalars(select(Shipment).where(
        id_in(Shipment.id, shipment_ids), Shipment.is_deleted.is_(False), CLAIM_STATUS.is_not(None)))]
    if claimed:
        raise ValidationError([tr("Ove pošiljke su u reklamaciji i ne mogu se obrisati: ") + ", ".join(claimed) + ".",
                               tr("Prvo obrišite reklamaciju (Finansije → Reklamacije…).")])
    count = 0
    for sid in shipment_ids:
        shipment = session.get(Shipment, sid)
        if shipment is not None and not shipment.is_deleted:
            shipment.is_deleted = True
            shipment.updated_at = datetime.now()  # obrisana pošiljka se ne menja, pa je ovo vreme brisanja
            _record(session, shipment, StatusKind.DELETION, "aktivna", "obrisana")
            count += 1
    session.commit()
    return count


@dataclass
class DeletedRow:
    id: int
    deleted_at: datetime | None  # None za pošiljke obrisane u verziji pre 0.2.0
    sent_date: date | None
    company_name: str
    courier_name: str
    recipient_name: str
    tracking_number: str | None
    postage: Decimal | None
    cod_amount: Decimal


def list_deleted(session: Session, company_id: int | None = None) -> list[DeletedRow]:
    """Obrisane pošiljke (najnovije obrisane prve), za prozor „Obrisane pošiljke“."""
    stmt = (
        select(Shipment.id, Shipment.updated_at, Shipment.sent_date, Company.name, Courier.name,
               Shipment.recipient_name, Shipment.tracking_number, Shipment.postage, Shipment.cod_amount)
        .join(Company, Shipment.company_id == Company.id)
        .join(Courier, Shipment.courier_id == Courier.id)
        .where(Shipment.is_deleted.is_(True))
        .order_by(Shipment.updated_at.desc().nulls_last(), Shipment.id.desc())
    )
    if company_id is not None:
        stmt = stmt.where(Shipment.company_id == company_id)
    return [DeletedRow(*row) for row in session.execute(stmt)]


def restore_shipments(session: Session, shipment_ids: list[int]) -> int:
    """Vraća obrisane pošiljke u evidenciju; vraćanje se upisuje u istoriju pošiljke."""
    count = 0
    for sid in shipment_ids:
        shipment = session.get(Shipment, sid)
        if shipment is not None and shipment.is_deleted:
            shipment.is_deleted = False
            shipment.updated_at = datetime.now()
            _record(session, shipment, StatusKind.DELETION, "obrisana", "aktivna")
            count += 1
    session.commit()
    return count


def _record(session: Session, shipment: Shipment, kind: StatusKind, old: str, new: str,
            source: str = "rucno") -> None:
    session.add(StatusChange(
        shipment_id=shipment.id, kind=kind.value, old_value=old, new_value=new,
        changed_at=datetime.now(), source=source,
    ))


def _change_pickup(session: Session, shipment: Shipment, picked_up: bool, source: str = "rucno",
                   set_date: bool = True, day: date | None = None) -> bool:
    """Promena preuzimanja sa istorijom. `set_date`: „Kurir preuzeo“ upisuje datum slanja (`day` ili današnji), a
    poništavanje ga briše (pri izmeni pošiljke datum dolazi iz prozora, pa se ne dira)."""
    if bool(shipment.picked_up) == picked_up:
        return False
    old = PickupStatus.from_bool(bool(shipment.picked_up)).value
    shipment.picked_up = picked_up
    if set_date:
        shipment.sent_date = sent_on_pickup(shipment.delivered_date, day) if picked_up else None
    _record(session, shipment, StatusKind.PICKUP, old, PickupStatus.from_bool(picked_up).value, source)
    return True


def _change_delivery(session: Session, shipment: Shipment, status: DeliveryStatus, source: str = "rucno",
                     day: date | None = None, exact: bool = False) -> bool:
    """Promena isporuke i datuma isporuke, sa istorijom. Bez `day` se uz novi status „Isporučena“ upisuje današnji dan
    (pri uvozu ostaje prazno, jer se ne zna), a već isporučenoj se datum ne menja. `exact`: datum je iz prozora
    pošiljke, pa i prazno polje važi."""
    today = date.today()
    changed, old_day = shipment.delivery_status != status.value, shipment.delivered_date
    if status != DeliveryStatus.DELIVERED:
        new_day = None
    elif day is not None or (exact and not changed):
        new_day = day
    elif not changed:
        new_day = old_day
    else:
        known = source != SOURCE_IMPORT and (shipment.sent_date is None or shipment.sent_date <= today)
        new_day = today if known else None
    if changed:
        _record(session, shipment, StatusKind.DELIVERY, shipment.delivery_status, status.value, source)
        shipment.delivery_status = status.value
    if new_day != old_day:
        shipment.delivered_date = new_day
        if not (changed and new_day == today):  # današnji dan se već vidi iz same promene statusa
            finance.log_change(session, shipment.id, "delivered_date", format_date(old_day), format_date(new_day))
    return changed or new_day != old_day


def check_delivered_day(session: Session, shipment_ids: list[int], day: date | None) -> None:
    """Datum isporuke mora da odgovara svim pošiljkama (sve ili ništa)."""
    errors = []
    for sid in shipment_ids:
        shipment = _get_active(session, sid)
        found = _delivered_errors(shipment.sent_date, day)
        if found and day is not None and day > date.today():
            raise ValidationError(found)
        errors += [f"{shipment.recipient_name}: {text}" for text in found]
    if errors:
        raise ValidationError(errors[:5] + ([tr("… i još {0}.", len(errors) - 5)] if len(errors) > 5 else []))


def set_picked_up(session: Session, shipment_ids: list[int], picked_up: bool, source: str = "rucno",
                  day: date | None = None) -> int:
    """Ručna promena statusa preuzimanja (jedna ili više pošiljaka); vraća broj promenjenih. `day`: datum slanja
    ako nije današnji."""
    changed = sum(_change_pickup(session, _get_active(session, sid), picked_up, source, day=day)
                  for sid in shipment_ids)
    session.commit()
    return changed


def set_delivery_status(session: Session, shipment_ids: list[int], status: DeliveryStatus,
                        source: str = "rucno", day: date | None = None) -> int:
    """Ručna promena statusa isporuke (jedna ili više pošiljaka); vraća broj promenjenih. `day` je datum isporuke, za
    „Isporučena“; bez njega važi današnji, a već isporučenima se datum ne menja."""
    if status != DeliveryStatus.DELIVERED:
        day = None
    check_delivered_day(session, shipment_ids, day)
    changed = sum(_change_delivery(session, _get_active(session, sid), status, source, day) for sid in shipment_ids)
    session.commit()
    return changed


def set_return_cost(session: Session, shipment_ids: list[int], amount_text: str) -> int:
    """Upisuje trošak povrata svakoj od vraćenih pošiljaka (ostale se preskaču); prazan tekst ne menja ništa."""
    errors: list[str] = []
    amount = _optional_amount(amount_text, tr("Trošak povrata"), errors)
    if errors:
        raise ValidationError(errors)
    if amount is None:
        return 0
    changed = 0
    for sid in shipment_ids:
        shipment = _get_active(session, sid)
        if shipment.delivery_status != DeliveryStatus.RETURNED.value or shipment.return_cost == amount:
            continue
        finance.log_change(session, sid, "return_cost", finance.money_text(shipment.return_cost),
                           finance.money_text(amount))
        shipment.return_cost = amount
        shipment.updated_at = datetime.now()
        changed += 1
    session.commit()
    return changed


def set_courier_pays(session: Session, shipment_ids: list[int]) -> int:
    """Poštarinu snosi kurir (kasni ili je pogrešio): iznos ostaje upisan, ali se ne fakturiše i ne ulazi u trošak.

    Ako je neka od pošiljaka već na fakturi, ne menja se nijedna. Vraća broj promenjenih.
    """
    chosen = [s for s in (_get_active(session, sid) for sid in shipment_ids)
              if s.postage_payer != PostagePayer.COURIER.value]
    invoiced = [f"{s.recipient_name} ({format_date(s.sent_date or s.created_at.date())})" for s in chosen
                if finance.invoiced_amount(session, s.id) > ZERO]
    if invoiced:
        raise ValidationError([
            tr("Poštarina ovih pošiljaka je već na fakturi: ") + ", ".join(invoiced) + ".",
            tr("Prvo ih uklonite sa fakture (Finansije). Nijedna pošiljka nije promenjena.")])
    for s in chosen:
        finance.log_change(session, s.id, "postage_payer", finance.payer_text(s.postage_payer),
                           PostagePayer.COURIER.label)
        s.postage_payer = PostagePayer.COURIER.value
        s.updated_at = datetime.now()
        finance.recompute_statuses(session, s, finance.SOURCE_SHIPMENT)
    session.commit()
    return len(chosen)


def previous_payer(session: Session, shipment_id: int) -> PostagePayer:
    """Ko je plaćao poštarinu pre nego što je prebačena na kurira (istorija); ako se ne zna — pošiljalac."""
    from dnevnik.lang_en import EN

    old = session.scalar(select(FinanceChange.old_value).where(
        FinanceChange.shipment_id == shipment_id, FinanceChange.field == "postage_payer")
        .order_by(FinanceChange.id.desc()).limit(1))
    # Istorija čuva naziv na jeziku na kom je program tada radio.
    return PostagePayer.RECIPIENT if old in ("Primalac", EN["Primalac"]) else PostagePayer.SENDER


def return_postage(session: Session, shipment_ids: list[int]) -> tuple[int, list[str]]:
    """Kurir je odbio reklamaciju: poštarinu ponovo plaća onaj ko ju je plaćao pre. Vraća broj promenjenih i primaoce
    pošiljaka koje su ostale na „Kurir“, jer poštarina nije upisana, a za pošiljaoca je obavezna."""
    changed, skipped = 0, []
    for s in (_get_active(session, sid) for sid in shipment_ids):
        if s.postage_payer != PostagePayer.COURIER.value:
            continue
        payer = previous_payer(session, s.id)
        if payer == PostagePayer.SENDER and s.postage is None:
            skipped.append(s.recipient_name)
            continue
        finance.log_change(session, s.id, "postage_payer", PostagePayer.COURIER.label, payer.label)
        s.postage_payer = payer.value
        s.updated_at = datetime.now()
        finance.recompute_statuses(session, s, finance.SOURCE_SHIPMENT)
        changed += 1
    session.commit()
    return changed, skipped


SOURCE_LABELS = {
    "rucno": tr("Ručno"),
    SOURCE_IMPORT: tr("Uvoz iz Excel-a"),
    "provera": tr("Provera statusa kod kurira"),
    SOURCE_HANDOVER: tr("Predaja kuriru"),
    finance.SOURCE_INVOICE: tr("Faktura"),
    finance.SOURCE_PAYOUT: tr("Isplata otkupa"),
    finance.SOURCE_SHIPMENT: tr("Izmena pošiljke"),
}


def _status_label(kind: str, value: str | None) -> str:
    if not value:
        return "—" if kind in (StatusKind.INVOICE.value, StatusKind.COD.value) else ""
    if kind == StatusKind.PICKUP.value:
        return PickupStatus(value).label
    if kind == StatusKind.INVOICE.value:
        return InvoiceStatus(value).label
    if kind == StatusKind.COD.value:
        return CodStatus(value).label
    if kind == StatusKind.DELETION.value:
        return DELETION_LABELS.get(value, value)
    return DeliveryStatus(value).label


def status_history(session: Session, shipment_id: int) -> list[HistoryEntry]:
    stmt = (
        select(StatusChange)
        .where(StatusChange.shipment_id == shipment_id)
        .order_by(StatusChange.changed_at.desc(), StatusChange.id.desc())
    )
    return [
        HistoryEntry(
            changed_at=c.changed_at, kind=StatusKind(c.kind).label,
            old_label=_status_label(c.kind, c.old_value), new_label=_status_label(c.kind, c.new_value),
            source=SOURCE_LABELS.get(c.source, c.source),
        )
        for c in session.scalars(stmt)
    ]


def late_limits(session: Session) -> tuple[int, int]:
    """(dana za isporuku, dana za isplatu otkupa) iz podešavanja; neispravan zapis = podrazumevano."""
    def days(key: str, default: int) -> int:
        value = get_setting(session, key, "") or ""
        return int(value) if value.isdigit() and 1 <= int(value) <= MAX_LATE_DAYS else default

    return days(LATE_DAYS_SETTING, DEFAULT_LATE_DAYS), days(COD_LATE_DAYS_SETTING, DEFAULT_COD_LATE_DAYS)


def save_late_limits(session: Session, late_days: int, cod_late_days: int) -> None:
    set_setting(session, LATE_DAYS_SETTING, str(late_days))
    set_setting(session, COD_LATE_DAYS_SETTING, str(cod_late_days))


def claim_limit(session: Session) -> int:
    """Posle koliko dana bez odgovora kurira reklamacija traži pažnju (Podešavanja → Rokovi)."""
    value = get_setting(session, CLAIM_DAYS_SETTING, "") or ""
    return int(value) if value.isdigit() and 1 <= int(value) <= MAX_LATE_DAYS else DEFAULT_CLAIM_DAYS


def save_claim_limit(session: Session, days: int) -> None:
    set_setting(session, CLAIM_DAYS_SETTING, str(days))


def claim_waiting_late(days: int):
    """Stavka reklamacije na koju kurir nije odgovorio duže od `days` dana."""
    return and_(ClaimItem.status == ClaimStatus.WAITING.value, ClaimItem.claim.has(
        Claim.claim_date < date.today() - timedelta(days=days)))


def _late(days: int):
    """Kurir je preuzeo pre više od `days` dana, a pošiljka je još u transportu ili ima problem (vraćena ne kasni)."""
    return and_(Shipment.picked_up.is_(True), Shipment.sent_date < date.today() - timedelta(days=days),
                Shipment.delivery_status.in_([DeliveryStatus.IN_TRANSIT.value, DeliveryStatus.PROBLEM.value]))


def _delivered_late(days: int):
    """Isporučeno više od `days` dana posle slanja; bez datuma isporuke se ne zna, pa se ne prikazuje."""
    return and_(Shipment.picked_up.is_(True), Shipment.delivery_status == DeliveryStatus.DELIVERED.value,
                func.julianday(Shipment.delivered_date) - func.julianday(Shipment.sent_date) > days)


def _cod_late(days: int):
    """Isporučeno pre više od `days` dana, a otkup nije isplaćen u celosti. Ako datum
    isporuke nije poznat (npr. uvoz iz Excel-a) — računa se od datuma slanja, odnosno unosa."""
    day = type_coerce(func.coalesce(Shipment.delivered_date, SENT_OR_CREATED), Date)
    return and_(Shipment.delivery_status == DeliveryStatus.DELIVERED.value,
                Shipment.cod_status.in_([CodStatus.NOT_PAID.value, CodStatus.PARTIAL.value]),
                day < date.today() - timedelta(days=days))


def late_counts(session: Session, company_id: int | None) -> tuple[int, int]:
    """Koliko pošiljaka firme (None = svih) kasni sa isporukom i koliko otkupa kasni."""
    late_days, cod_days = late_limits(session)
    counts = []
    for condition in (_late(late_days), _cod_late(cod_days)):
        stmt = select(func.count(Shipment.id)).where(Shipment.is_deleted.is_(False), condition)
        if company_id is not None:
            stmt = stmt.where(Shipment.company_id == company_id)
        counts.append(session.scalar(stmt) or 0)
    return counts[0], counts[1]


def _apply_filter(stmt: Select, flt: ShipmentFilter) -> Select:
    stmt = stmt.where(Shipment.is_deleted.is_(False))
    if flt.company_id is not None:
        stmt = stmt.where(Shipment.company_id == flt.company_id)
    if flt.year is not None:
        stmt = stmt.where(SENT_OR_CREATED >= date(flt.year, 1, 1), SENT_OR_CREATED <= date(flt.year, 12, 31))
    if flt.date_from is not None:
        stmt = stmt.where(SENT_OR_CREATED >= flt.date_from)
    if flt.date_to is not None:
        stmt = stmt.where(SENT_OR_CREATED <= flt.date_to)
    if flt.courier_id is not None:
        stmt = stmt.where(Shipment.courier_id == flt.courier_id)
    if flt.picked_up is not None:
        stmt = stmt.where(Shipment.picked_up.is_(flt.picked_up))
    if flt.delivery == NOT_DELIVERED:
        stmt = stmt.where(Shipment.delivery_status != DeliveryStatus.DELIVERED.value)
    elif flt.delivery == LATE:
        stmt = stmt.where(_late(flt.late_days))
    elif flt.delivery == DELIVERED_LATE:
        stmt = stmt.where(_delivered_late(flt.late_days))
    elif flt.delivery == RETURNED_NO_COST:
        stmt = stmt.where(Shipment.delivery_status == DeliveryStatus.RETURNED.value, Shipment.return_cost.is_(None))
    elif flt.delivery is not None:
        stmt = stmt.where(Shipment.delivery_status == flt.delivery)
    if flt.postage_payer is not None:
        stmt = stmt.where(Shipment.postage_payer == flt.postage_payer)
    if flt.with_cod is True:
        stmt = stmt.where(Shipment.cod_amount > ZERO)
    elif flt.with_cod is False:
        stmt = stmt.where(Shipment.cod_amount == ZERO)
    if flt.recipient_id is not None:
        stmt = stmt.where(Shipment.recipient_id == flt.recipient_id)
    if flt.invoice == NOT_INVOICED_ANY:
        stmt = stmt.where(Shipment.invoice_status.in_(
            [InvoiceStatus.NOT_INVOICED.value, InvoiceStatus.PARTIAL.value]))
    elif flt.invoice is not None:
        stmt = stmt.where(Shipment.invoice_status == flt.invoice)
    if flt.cod_paid == NOT_PAID_ANY:
        stmt = stmt.where(Shipment.cod_status.in_([CodStatus.NOT_PAID.value, CodStatus.PARTIAL.value]))
    elif flt.cod_paid == COD_LATE:
        stmt = stmt.where(_cod_late(flt.cod_late_days))
    elif flt.cod_paid is not None:
        stmt = stmt.where(Shipment.cod_status == flt.cod_paid)
    if flt.claim == NOT_CLAIMED:
        stmt = stmt.where(Shipment.postage_payer == PostagePayer.COURIER.value, CLAIM_STATUS.is_(None))
    elif flt.claim == CLAIM_LATE:
        stmt = stmt.where(Shipment.id.in_(select(ClaimItem.shipment_id).where(claim_waiting_late(flt.claim_days))))
    elif flt.claim is not None:
        stmt = stmt.where(CLAIM_STATUS == flt.claim)
    text = (flt.search or "").strip()
    if text:
        folded = fold_text(text)  # bez obzira na velika slova i kvačice: „sabac“ nalazi „Šabac“
        conditions = [
            sql_fold(column).contains(folded, autoescape=True)  # „%“ i „_“ su običan tekst
            for column in (Shipment.recipient_name, Shipment.recipient_phone, Shipment.article,
                           Shipment.tracking_number, Shipment.address, Shipment.city, Shipment.note)
        ]
        key = compact(text)
        if key:  # broj pošiljke bez obzira na razmake i kose crte („688001/123“ = „688 001 123“)
            conditions.append(_sql_digits(Shipment.tracking_number).icontains(key, autoescape=True))
        digits = phone_digits(text)
        if len(digits) >= 3 and digits == key:
            conditions.append(_sql_digits(Shipment.recipient_phone).like(f"%{digits}%"))
        stmt = stmt.where(or_(*conditions))
    return stmt


def entry_numbers(session: Session, company_id: int | None = None) -> dict[int, int]:
    """Redni broj svake pošiljke po redu unosa, od 1: u izabranoj firmi, a za sve firme (None) kroz ceo program.

    Obrisane se ne broje, pa se posle brisanja brojevi kasnije unetih pomere za jedan naniže, a vraćena pošiljka dobija
    svoje mesto. Ne čuva se u bazi."""
    stmt = select(Shipment.id).where(Shipment.is_deleted.is_(False)).order_by(Shipment.id)
    if company_id is not None:
        stmt = stmt.where(Shipment.company_id == company_id)
    return {shipment_id: number for number, shipment_id in enumerate(session.scalars(stmt), start=1)}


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
            Shipment.recipient_kind,
            Shipment.address,
            Shipment.city,
            Shipment.note,
            Shipment.invoice_status,
            Shipment.cod_status,
            Shipment.package_type,
            Shipment.weight_g,
            case((Shipment.delivery_status == DeliveryStatus.RETURNED.value, Shipment.return_cost)),
            Shipment.delivered_date,
            CLAIM_STATUS,
            Shipment.package_count,
        )
        .join(Company, Shipment.company_id == Company.id)
        .join(Courier, Shipment.courier_id == Courier.id)
    )
    stmt = _apply_filter(stmt, flt)
    column = SORT_COLUMNS.get(sort_key, Shipment.id)
    stmt = stmt.order_by(column.desc() if descending else column.asc(), Shipment.id.desc())
    numbers = entry_numbers(session, flt.company_id)
    return [ShipmentRow(*row, number=numbers[row[0]]) for row in session.execute(stmt)]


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
    recipient_stmt = _apply_filter(
        select(_sum_para(Shipment.postage)), flt
    ).where(Shipment.postage_payer == PostagePayer.RECIPIENT.value)
    courier_stmt = _apply_filter(
        select(_sum_para(Shipment.postage)), flt
    ).where(Shipment.postage_payer == PostagePayer.COURIER.value)
    invoiced_stmt = _apply_filter(
        select(_sum_para(InvoiceItem.amount)).join(Shipment, InvoiceItem.shipment_id == Shipment.id), flt)
    paid_stmt = _apply_filter(
        select(_sum_para(CodPayoutItem.amount)).join(Shipment, CodPayoutItem.shipment_id == Shipment.id), flt)
    weight_g, weight_count = session.execute(_apply_filter(
        select(func.coalesce(func.sum(Shipment.weight_g), 0), func.count(Shipment.weight_g)), flt)).one()
    returned = Shipment.delivery_status == DeliveryStatus.RETURNED.value
    returned_count, return_cost, return_cost_count = session.execute(_apply_filter(
        select(func.count(Shipment.id), _sum_para(Shipment.return_cost), func.count(Shipment.return_cost)), flt)
        .where(returned)).one()
    return Totals(
        count=count,
        postage_sender=from_para(session.scalar(postage_stmt) or 0),
        cod_total=from_para(session.scalar(cod_stmt) or 0),
        postage_invoiced=from_para(session.scalar(invoiced_stmt) or 0),
        cod_paid=from_para(session.scalar(paid_stmt) or 0),
        postage_recipient=from_para(session.scalar(recipient_stmt) or 0),
        postage_courier=from_para(session.scalar(courier_stmt) or 0),
        weight_g=int(weight_g or 0),
        weight_count=int(weight_count or 0),
        returned=returned_count,
        return_cost=from_para(return_cost or 0),
        return_cost_count=return_cost_count,
    )


def years_with_data(session: Session) -> list[int]:
    stmt = (
        select(extract("year", SENT_OR_CREATED).label("y"))
        .where(Shipment.is_deleted.is_(False))
        .distinct()
        .order_by("y")
    )
    return [int(y) for y in session.scalars(stmt) if y is not None]
