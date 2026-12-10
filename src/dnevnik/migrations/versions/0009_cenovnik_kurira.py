"""Cenovnik kurira, vrsta/težina pošiljke i spisak artikala (zahtevi vlasnika 2026-12-10).

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-10

- price_item: cene pojedinačnog paketa po težini („do X kg“) i posebne stavke sa jedinstvenom cenom.
- shipment.package_type, shipment.weight_g, shipment.package_weights: izabrana vrsta pošiljke, ukupna težina i
  težine pojedinih paketa (prazno za ranije pošiljke).
- article: spisak artikala (šifra, naziv, težina) za brži unos pošiljke.
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "price_item",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("courier_id", sa.Integer, sa.ForeignKey("courier.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("name", sa.String(100)),
        sa.Column("max_weight_g", sa.Integer),
        sa.Column("price", sa.Integer, nullable=False),
    )
    op.create_index("ix_price_item_courier_id", "price_item", ["courier_id"])
    op.add_column("shipment", sa.Column("package_type", sa.String(100)))
    op.add_column("shipment", sa.Column("weight_g", sa.Integer))
    op.add_column("shipment", sa.Column("package_weights", sa.String(500)))
    op.create_table(
        "article",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("weight_g", sa.Integer),
    )


def downgrade() -> None:
    op.drop_table("article")
    with op.batch_alter_table("shipment") as batch:
        batch.drop_column("package_weights")
        batch.drop_column("weight_g")
        batch.drop_column("package_type")
    op.drop_index("ix_price_item_courier_id", "price_item")
    op.drop_table("price_item")
