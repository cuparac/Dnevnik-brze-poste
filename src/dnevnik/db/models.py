"""Modeli baze (FAZA 0: firme, kurirske službe, pošiljke)."""

from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from dnevnik.db.types import Money


class Base(DeclarativeBase):
    pass


class PostagePayer(str, enum.Enum):
    SENDER = "posiljalac"
    RECIPIENT = "primalac"

    @property
    def label(self) -> str:
        return {"posiljalac": "Pošiljalac", "primalac": "Primalac"}[self.value]


class DeliveryStatus(str, enum.Enum):
    IN_TRANSIT = "u_transportu"
    DELIVERED = "isporucena"
    RETURNED = "vracena"
    PROBLEM = "problem"

    @property
    def label(self) -> str:
        return {
            "u_transportu": "U transportu",
            "isporucena": "Isporučena",
            "vracena": "Vraćena",
            "problem": "Problem sa isporukom",
        }[self.value]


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

    @property
    def prefixes(self) -> list[str]:
        return [p.strip() for p in (self.tracking_prefixes or "").split(",") if p.strip()]


class Shipment(Base):
    __tablename__ = "shipment"
    __table_args__ = (
        Index("ix_shipment_company_sent", "company_id", "sent_date"),
        Index("ix_shipment_sent", "sent_date"),
        Index("ix_shipment_tracking", "tracking_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("company.id"))
    courier_id: Mapped[int] = mapped_column(ForeignKey("courier.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    sent_date: Mapped[date] = mapped_column(Date)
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

    company: Mapped[Company] = relationship()
    courier: Mapped[Courier] = relationship()
