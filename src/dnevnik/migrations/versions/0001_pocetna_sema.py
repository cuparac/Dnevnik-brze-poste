"""Početna šema: firme, kurirske službe, pošiljke.

Revision ID: 0001
Revises:
Create Date: 2026-12-05
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Početne kurirske službe iz specifikacije projekta (referentni podaci, ne test podaci).
INITIAL_COURIERS = ["City Express", "BEX", "Post Express", "D Express", "AKS", "Ostalo"]


def upgrade() -> None:
    op.create_table(
        "company",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("pib", sa.String(9)),
        sa.Column("registration_number", sa.String(8)),
        sa.Column("address", sa.String(200)),
        sa.Column("city", sa.String(100)),
        sa.Column("phone", sa.String(50)),
        sa.Column("email", sa.String(200)),
        sa.Column("note", sa.Text),
        sa.Column("is_archived", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.current_timestamp()),
    )
    courier = op.create_table(
        "courier",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "shipment",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("company.id"), nullable=False),
        sa.Column("courier_id", sa.Integer, sa.ForeignKey("courier.id"), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("sent_date", sa.Date, nullable=False),
        sa.Column("recipient_name", sa.String(200), nullable=False),
        sa.Column("recipient_phone", sa.String(50)),
        sa.Column("article", sa.String(200)),
        sa.Column("postage_payer", sa.String(20), nullable=False),
        sa.Column("postage", sa.Integer),  # pare
        sa.Column("cod_amount", sa.Integer, nullable=False, server_default="0"),  # pare
        sa.Column("tracking_number", sa.String(100)),
        sa.Column("picked_up", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("delivery_status", sa.String(20), nullable=False),
        sa.Column("is_deleted", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_shipment_company_sent", "shipment", ["company_id", "sent_date"])
    op.create_index("ix_shipment_sent", "shipment", ["sent_date"])
    op.create_index("ix_shipment_tracking", "shipment", ["tracking_number"])
    op.bulk_insert(courier, [{"name": n, "is_active": True} for n in INITIAL_COURIERS])


def downgrade() -> None:
    op.drop_table("shipment")
    op.drop_table("courier")
    op.drop_table("company")
