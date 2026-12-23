"""Datum isporuke (1.2.10, zahtev vlasnika 2026-12-23).

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-23

shipment.delivered_date: dan kada je pošiljka isporučena; prazno = nije isporučena ili se ne zna. Za ranije isporučene
se prenosi dan kada je status „Isporučena“ upisan (istorija), osim ako je pre datuma slanja.
"""
import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("shipment", sa.Column("delivered_date", sa.Date))
    op.execute("""
        UPDATE shipment SET delivered_date = d.day
        FROM (SELECT shipment_id, date(max(changed_at)) AS day FROM status_change
              WHERE kind = 'isporuka' AND new_value = 'isporucena' GROUP BY shipment_id) AS d
        WHERE d.shipment_id = shipment.id AND shipment.delivery_status = 'isporucena'
          AND (shipment.sent_date IS NULL OR d.day >= shipment.sent_date)
    """)


def downgrade() -> None:
    with op.batch_alter_table("shipment") as batch:
        batch.drop_column("delivered_date")
