"""Modeli baze: firme, primaoci, kurirske službe, pošiljke, istorija statusa, finansije, podešavanja."""

from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from dnevnik.db.types import Money
from dnevnik.i18n import tr


class Base(DeclarativeBase):
    pass


class PostagePayer(str, enum.Enum):
    SENDER = "posiljalac"
    RECIPIENT = "primalac"
    COURIER = "kurir"  # kurir kasni ili je pogrešio: poštarina se ne fakturiše (1.2.9, zahtev vlasnika)

    @property
    def label(self) -> str:
        return {"posiljalac": tr("Pošiljalac"), "primalac": tr("Primalac"), "kurir": tr("Kurir")}[self.value]


class DeliveryStatus(str, enum.Enum):
    IN_TRANSIT = "u_transportu"
    DELIVERED = "isporucena"
    RETURNED = "vracena"
    PROBLEM = "problem"

    @property
    def label(self) -> str:
        return {
            "u_transportu": tr("U transportu"),
            "isporucena": tr("Isporučena"),
            "vracena": tr("Vraćena"),
            "problem": tr("Problem sa isporukom"),
        }[self.value]


class PickupStatus(str, enum.Enum):
    """Status preuzimanja; u bazi je logička kolona `shipment.picked_up`."""

    WAITING = "ceka"
    PICKED_UP = "preuzeto"

    @property
    def label(self) -> str:
        return {"ceka": tr("Čeka kurira"), "preuzeto": tr("Kurir preuzeo")}[self.value]

    @classmethod
    def from_bool(cls, picked_up: bool) -> "PickupStatus":
        return cls.PICKED_UP if picked_up else cls.WAITING


class RecipientKind(str, enum.Enum):
    PERSON = "fizicko"
    COMPANY = "pravno"

    @property
    def label(self) -> str:
        return {"fizicko": tr("Fizičko lice"), "pravno": tr("Pravno lice")}[self.value]


class InvoiceStatus(str, enum.Enum):
    """Fakturisanje poštarine koju plaća pošiljalac (kurir fakturiše firmi)."""

    NOT_INVOICED = "nije_fakturisano"
    PARTIAL = "delimicno_fakturisano"
    INVOICED = "fakturisano"

    @property
    def label(self) -> str:
        return {
            "nije_fakturisano": tr("Nije fakturisano"),
            "delimicno_fakturisano": tr("Delimično fakturisano"),
            "fakturisano": tr("Fakturisano"),
        }[self.value]


class CodStatus(str, enum.Enum):
    """Isplata otkupa (kurir isplaćuje firmi naplaćeni otkup)."""

    NOT_PAID = "nije_isplacen"
    PARTIAL = "delimicno_isplacen"
    PAID = "isplacen"

    @property
    def label(self) -> str:
        return {
            "nije_isplacen": tr("Nije isplaćen"),
            "delimicno_isplacen": tr("Delimično isplaćen"),
            "isplacen": tr("Isplaćen"),
        }[self.value]


class ClaimStatus(str, enum.Enum):
    """Odgovor kurira na reklamaciju poštarine, za svaku pošiljku posebno (1.2.11)."""

    WAITING = "ceka"
    APPROVED = "priznata"
    REJECTED = "odbijena"

    @property
    def label(self) -> str:
        return {"ceka": tr("Čeka odgovor"), "priznata": tr("Priznata"), "odbijena": tr("Odbijena")}[self.value]


class StatusKind(str, enum.Enum):
    PICKUP = "preuzimanje"
    DELIVERY = "isporuka"
    INVOICE = "fakturisanje"
    COD = "otkup"
    DELETION = "brisanje"  # brisanje i vraćanje obrisane pošiljke (vrednosti: aktivna / obrisana)

    @property
    def label(self) -> str:
        return {"preuzimanje": tr("Preuzimanje"), "isporuka": tr("Isporuka"),
                "fakturisanje": tr("Fakturisanje"), "otkup": tr("Isplata otkupa"), "brisanje": tr("Brisanje")}[self.value]


DELETION_LABELS = {"aktivna": tr("Aktivna"), "obrisana": tr("Obrisana")}


class Company(Base):
    __tablename__ = "company"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    pib: Mapped[str | None] = mapped_column(String(9))
    registration_number: Mapped[str | None] = mapped_column(String(8))
    address: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(Text)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp())


class Courier(Base):
    __tablename__ = "courier"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Dozvoljeni početci broja pošiljke, razdvojeni zarezom (npr. City Express: 688001,688002,688005).
    tracking_prefixes: Mapped[str | None] = mapped_column(String(200))
    # Oblik broja: „#“ je cifra, ostali znaci se ubacuju automatski (npr. „### ###/########“).
    number_format: Mapped[str | None] = mapped_column(String(50))
    # Za kurire bez oblika: najmanja/najveća dužina broja i da li su dozvoljene samo cifre.
    min_length: Mapped[int | None] = mapped_column(Integer)
    max_length: Mapped[int | None] = mapped_column(Integer)
    digits_only: Mapped[bool] = mapped_column(Boolean, default=False)
    # Primer broja koji se prikazuje kao pomoć pri unosu (npr. „206897445“).
    example: Mapped[str | None] = mapped_column(String(50))
    # Zvanična stranica za praćenje (otvara se u pregledaču; broj pošiljke se kopira u clipboard).
    tracking_url: Mapped[str | None] = mapped_column(String(300))

    @property
    def prefixes(self) -> list[str]:
        return [p.strip() for p in (self.tracking_prefixes or "").split(",") if p.strip()]


class Recipient(Base):
    __tablename__ = "recipient"
    __table_args__ = (Index("ix_recipient_name", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20), default=RecipientKind.PERSON.value)
    pib: Mapped[str | None] = mapped_column(String(9))
    registration_number: Mapped[str | None] = mapped_column(String(8))
    phone: Mapped[str | None] = mapped_column(String(50))
    phone2: Mapped[str | None] = mapped_column(String(50))
    address: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(100))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Shipment(Base):
    __tablename__ = "shipment"
    __table_args__ = (
        Index("ix_shipment_company_sent", "company_id", "sent_date"),
        Index("ix_shipment_sent", "sent_date"),
        Index("ix_shipment_tracking", "tracking_number"),
        Index("ix_shipment_invoice_status", "invoice_status"),
        Index("ix_shipment_cod_status", "cod_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company.id"))
    courier_id: Mapped[int] = mapped_column(ForeignKey("courier.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    # Datum kada je kurir preuzeo pošiljku (prazno dok ne preuzme; od migracije 0008).
    sent_date: Mapped[date | None] = mapped_column(Date)
    recipient_name: Mapped[str] = mapped_column(String(200))
    recipient_phone: Mapped[str | None] = mapped_column(String(50))
    article: Mapped[str | None] = mapped_column(String(200))
    postage_payer: Mapped[str] = mapped_column(String(20), default=PostagePayer.SENDER.value)
    postage: Mapped[Decimal | None] = mapped_column(Money)
    cod_amount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0.00"))
    tracking_number: Mapped[str | None] = mapped_column(String(100))
    picked_up: Mapped[bool] = mapped_column(Boolean, default=False)
    delivery_status: Mapped[str] = mapped_column(String(20), default=DeliveryStatus.IN_TRANSIT.value)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    recipient_id: Mapped[int | None] = mapped_column(ForeignKey("recipient.id"))
    recipient_kind: Mapped[str | None] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(100))
    note: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Izvedeni statusi (računa ih servis finansija iz stavki faktura i isplata); None = ne odnosi se
    # (poštarinu plaća primalac ili nema iznosa / pošiljka nema otkup).
    invoice_status: Mapped[str | None] = mapped_column(String(30))
    cod_status: Mapped[str | None] = mapped_column(String(30))
    # Vrsta pošiljke iz cenovnika kurira („Pojedinačni paket“ ili posebna stavka, npr. „Putnička guma“) i težine
    # paketa u gramima (od migracije 0009; prazno = poštarina upisana ručno). Pošiljka može imati više paketa:
    # package_weights su težine svakog paketa („2500;1200“), weight_g je njihov zbir (ukupna težina).
    package_type: Mapped[str | None] = mapped_column(String(100))
    weight_g: Mapped[int | None] = mapped_column(Integer)
    package_weights: Mapped[str | None] = mapped_column(String(500))
    # Od migracije 0015: broj paketa (komada), i za posebne vrste bez težine (npr. broj guma), i cena i artikli svakog
    # paketa (JSON, vidi `pricing.Package`).
    package_count: Mapped[int | None] = mapped_column(Integer)
    package_details: Mapped[str | None] = mapped_column(Text)
    # Od migracije 0016: šifre artikala iz pošiljke (JSON {naziv: šifra}), za izveštaj o najčešće slanim artiklima.
    article_codes: Mapped[str | None] = mapped_column(Text)
    # Koliko je firmu koštao povrat (od migracije 0012); računa se samo dok je status „Vraćena“, prazno = nije upisano.
    return_cost: Mapped[Decimal | None] = mapped_column(Money)
    # Dan isporuke (od migracije 0013); postoji samo uz status „Isporučena“, prazno = ne zna se.
    delivered_date: Mapped[date | None] = mapped_column(Date)

    company: Mapped[Company] = relationship()
    courier: Mapped[Courier] = relationship()
    recipient: Mapped[Recipient | None] = relationship()


class StatusChange(Base):
    """Istorija statusa: svaka ručna promena preuzimanja ili isporuke."""

    __tablename__ = "status_change"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipment.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    old_value: Mapped[str | None] = mapped_column(String(30))
    new_value: Mapped[str] = mapped_column(String(30))
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    source: Mapped[str] = mapped_column(String(20), default="rucno")


class Invoice(Base):
    """Faktura kurira firmi za poštarinu; jedna faktura pokriva više pošiljaka (i delove iznosa)."""

    __tablename__ = "invoice"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company.id"))
    courier_id: Mapped[int] = mapped_column(ForeignKey("courier.id"))
    number: Mapped[str] = mapped_column(String(50))
    invoice_date: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    company: Mapped[Company] = relationship()
    courier: Mapped[Courier] = relationship()
    items: Mapped[list["InvoiceItem"]] = relationship(back_populates="invoice", cascade="all, delete-orphan")


class InvoiceItem(Base):
    __tablename__ = "invoice_item"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoice.id"), index=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipment.id"), index=True)
    amount: Mapped[Decimal] = mapped_column(Money)

    invoice: Mapped[Invoice] = relationship(back_populates="items")
    shipment: Mapped[Shipment] = relationship()


class CodPayout(Base):
    """Isplata otkupa: kurir jednom uplatom isplaćuje otkupe više pošiljaka (i delove iznosa)."""

    __tablename__ = "cod_payout"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company.id"))
    courier_id: Mapped[int] = mapped_column(ForeignKey("courier.id"))
    payout_date: Mapped[date] = mapped_column(Date)
    reference: Mapped[str | None] = mapped_column(String(100))  # npr. broj izvoda ili naloga
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    company: Mapped[Company] = relationship()
    courier: Mapped[Courier] = relationship()
    items: Mapped[list["CodPayoutItem"]] = relationship(back_populates="payout", cascade="all, delete-orphan")


class CodPayoutItem(Base):
    __tablename__ = "cod_payout_item"

    id: Mapped[int] = mapped_column(primary_key=True)
    payout_id: Mapped[int] = mapped_column(ForeignKey("cod_payout.id"), index=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipment.id"), index=True)
    amount: Mapped[Decimal] = mapped_column(Money)

    payout: Mapped[CodPayout] = relationship(back_populates="items")
    shipment: Mapped[Shipment] = relationship()


class Claim(Base):
    """Reklamacija poštarine: spisak pošiljaka jedne firme poslat jednom kuriru (od migracije 0014)."""

    __tablename__ = "claim"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company.id"))
    courier_id: Mapped[int] = mapped_column(ForeignKey("courier.id"))
    number: Mapped[str] = mapped_column(String(50))
    claim_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    company: Mapped[Company] = relationship()
    courier: Mapped[Courier] = relationship()
    items: Mapped[list["ClaimItem"]] = relationship(back_populates="claim", cascade="all, delete-orphan")


class ClaimItem(Base):
    __tablename__ = "claim_item"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claim.id"), index=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipment.id"), index=True)
    amount: Mapped[Decimal] = mapped_column(Money)  # tražena poštarina; 0 = iznos nije bio upisan
    status: Mapped[str] = mapped_column(String(20), default=ClaimStatus.WAITING.value)
    approved: Mapped[Decimal | None] = mapped_column(Money)  # samo za „Priznata“
    answer_date: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)

    claim: Mapped[Claim] = relationship(back_populates="items")
    shipment: Mapped[Shipment] = relationship()


class FinanceChange(Base):
    """Istorija finansijskih izmena (samo dodavanje): iznosi pošiljke, fakture i isplate."""

    __tablename__ = "finance_change"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int | None] = mapped_column(ForeignKey("shipment.id"), index=True)
    field: Mapped[str] = mapped_column(String(50))
    old_value: Mapped[str | None] = mapped_column(String(200))
    new_value: Mapped[str | None] = mapped_column(String(200))
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class BackupRecord(Base):
    """Evidencija rezervnih kopija i vraćanja baze."""

    __tablename__ = "backup_record"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    kind: Mapped[str] = mapped_column(String(30))  # rucna, automatska, pre_vracanja, vracanje
    path: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    message: Mapped[str | None] = mapped_column(Text)


class Setting(Base):
    """Podešavanja programa (aktivna firma, vidljive kolone...)."""

    __tablename__ = "setting"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text)


class PriceItem(Base):
    """Cenovnik kurira (od migracije 0009): cena pojedinačnog paketa po težini („do X kg“) ili posebna stavka
    sa jedinstvenom cenom (npr. „Putnička guma“). Unosi se u programu ili uvozom Excel šablona programa."""

    __tablename__ = "price_item"

    id: Mapped[int] = mapped_column(primary_key=True)
    courier_id: Mapped[int] = mapped_column(ForeignKey("courier.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # "tezina" ili "posebno"
    name: Mapped[str | None] = mapped_column(String(100))  # naziv posebne stavke
    max_weight_g: Mapped[int | None] = mapped_column(Integer)  # pojedinačni paket: najveća težina u gramima
    price: Mapped[Decimal] = mapped_column(Money)


class Article(Base):
    """Spisak artikala (od migracije 0009): šifra, naziv i težina u gramima (nije obavezna). Pri unosu pošiljke
    artikal se bira po šifri ili nazivu; pošiljka čuva naziv artikla kao tekst (brisanje artikla je ne menja)."""

    __tablename__ = "article"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    weight_g: Mapped[int | None] = mapped_column(Integer)
