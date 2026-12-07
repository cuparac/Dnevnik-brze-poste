"""Datum slanja = datum kada je kurir preuzeo pošiljku; pri unosu može biti prazan.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-07

Odluka vlasnika (2026-12-07): datum slanja se upisuje kada se označi „Kurir preuzeo“ (može se i ručno izmeniti);
nova pošiljka ga nema, jer postoji datum unosa. Postojeći datumi ostaju kako jesu.
"""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("shipment") as batch:
        batch.alter_column("sent_date", existing_type=sa.Date(), nullable=True)


def downgrade() -> None:
    op.execute("UPDATE shipment SET sent_date = date(created_at) WHERE sent_date IS NULL")
    with op.batch_alter_table("shipment") as batch:
        batch.alter_column("sent_date", existing_type=sa.Date(), nullable=False)
