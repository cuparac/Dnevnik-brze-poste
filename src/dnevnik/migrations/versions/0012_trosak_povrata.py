"""Trošak povrata vraćene pošiljke (1.2.3, zahtev vlasnika 2026-12-19).

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-19

shipment.return_cost: koliko je firmu koštao povrat (pare); prazno = nije upisano.
"""
import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("shipment", sa.Column("return_cost", sa.Integer))


def downgrade() -> None:
    with op.batch_alter_table("shipment") as batch:
        batch.drop_column("return_cost")
