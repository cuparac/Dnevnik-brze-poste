"""Praćenje reklamacija (1.2.11, odobrio vlasnik 2026-12-24).

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-24

claim: reklamacija poštarine jednom kuriru; claim_item: pošiljka na njoj, traženi iznos i odgovor kurira.
"""
import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "claim",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("company.id"), nullable=False),
        sa.Column("courier_id", sa.Integer, sa.ForeignKey("courier.id"), nullable=False),
        sa.Column("number", sa.String(50), nullable=False),
        sa.Column("claim_date", sa.Date, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "claim_item",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("claim_id", sa.Integer, sa.ForeignKey("claim.id"), nullable=False),
        sa.Column("shipment_id", sa.Integer, sa.ForeignKey("shipment.id"), nullable=False),
        sa.Column("amount", sa.Integer, nullable=False),  # pare
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("approved", sa.Integer),  # pare
        sa.Column("answer_date", sa.Date),
        sa.Column("note", sa.Text),
    )
    op.create_index("ix_claim_item_claim_id", "claim_item", ["claim_id"])
    op.create_index("ix_claim_item_shipment_id", "claim_item", ["shipment_id"])


def downgrade() -> None:
    op.drop_table("claim_item")
    op.drop_table("claim")
