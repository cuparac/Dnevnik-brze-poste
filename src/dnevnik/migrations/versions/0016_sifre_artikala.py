"""Šifre artikala uz pošiljku (1.2.13, zahtev vlasnika 2026-12-26).

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-26

shipment.article_codes: JSON {naziv artikla u pošiljci: šifra}; prazno = artikli bez šifre. Ranije pošiljke se u
izveštaju vezuju po nazivu.
"""
import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("shipment", sa.Column("article_codes", sa.Text))


def downgrade() -> None:
    with op.batch_alter_table("shipment") as batch:
        batch.drop_column("article_codes")
