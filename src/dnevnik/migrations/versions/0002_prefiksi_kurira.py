"""Dozvoljeni početci broja pošiljke po kurirskoj službi (City Express: 688001, 688002, 688005).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-05
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Referentni podaci koje je dao vlasnik projekta (2026-12-05), ne test podaci.
CITY_EXPRESS_PREFIXES = "688001,688002,688005"


def upgrade() -> None:
    with op.batch_alter_table("courier") as batch:
        batch.add_column(sa.Column("tracking_prefixes", sa.String(200), nullable=True))
    courier = sa.table("courier", sa.column("name", sa.String), sa.column("tracking_prefixes", sa.String))
    op.execute(
        courier.update().where(courier.c.name == "City Express").values(tracking_prefixes=CITY_EXPRESS_PREFIXES)
    )


def downgrade() -> None:
    with op.batch_alter_table("courier") as batch:
        batch.drop_column("tracking_prefixes")
