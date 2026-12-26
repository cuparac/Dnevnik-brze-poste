"""Broj paketa i podaci po paketu (1.2.12, zahtev vlasnika 2026-12-26).

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-26

shipment.package_count: koliko paketa (komada) ima pošiljka; prazno = nije upisano.
shipment.package_details: JSON spisak, za svaki paket [cena u parama ili null, [artikli]]; prazno = nema tih podataka.
Postojećim pošiljkama sa upisanim težinama broj paketa se računa iz spiska težina.
"""
import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("shipment", sa.Column("package_count", sa.Integer))
    op.add_column("shipment", sa.Column("package_details", sa.Text))
    op.execute("UPDATE shipment SET package_count = LENGTH(package_weights) - LENGTH(REPLACE(package_weights, ';', '')) + 1 "
               "WHERE package_weights IS NOT NULL AND package_weights <> ''")
    op.execute("UPDATE shipment SET package_count = 1 WHERE package_count IS NULL AND weight_g IS NOT NULL")


def downgrade() -> None:
    with op.batch_alter_table("shipment") as batch:
        batch.drop_column("package_details")
        batch.drop_column("package_count")
