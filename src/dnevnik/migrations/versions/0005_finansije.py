"""FAZA 2: fakture, isplate otkupa, istorija finansijskih izmena, statusi fakturisanja i isplate otkupa.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-05

Postojeće pošiljke dobijaju početne statuse: „Nije fakturisano“ ako poštarinu plaća pošiljalac i iznos
je veći od nule, „Nije isplaćen“ ako postoji otkup. Ostale ostaju bez statusa (ne odnosi se).
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "invoice",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("company.id"), nullable=False),
        sa.Column("courier_id", sa.Integer, sa.ForeignKey("courier.id"), nullable=False),
        sa.Column("number", sa.String(50), nullable=False),
        sa.Column("invoice_date", sa.Date, nullable=False),
        sa.Column("note", sa.Text),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.current_timestamp()),
    )
    op.create_table(
        "invoice_item",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("invoice_id", sa.Integer, sa.ForeignKey("invoice.id"), nullable=False),
        sa.Column("shipment_id", sa.Integer, sa.ForeignKey("shipment.id"), nullable=False),
        sa.Column("amount", sa.Integer, nullable=False),
    )
    op.create_index("ix_invoice_item_invoice_id", "invoice_item", ["invoice_id"])
    op.create_index("ix_invoice_item_shipment_id", "invoice_item", ["shipment_id"])
    op.create_table(
        "cod_payout",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("company.id"), nullable=False),
        sa.Column("courier_id", sa.Integer, sa.ForeignKey("courier.id"), nullable=False),
        sa.Column("payout_date", sa.Date, nullable=False),
        sa.Column("reference", sa.String(100)),
        sa.Column("note", sa.Text),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.current_timestamp()),
    )
    op.create_table(
        "cod_payout_item",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("payout_id", sa.Integer, sa.ForeignKey("cod_payout.id"), nullable=False),
        sa.Column("shipment_id", sa.Integer, sa.ForeignKey("shipment.id"), nullable=False),
        sa.Column("amount", sa.Integer, nullable=False),
    )
    op.create_index("ix_cod_payout_item_payout_id", "cod_payout_item", ["payout_id"])
    op.create_index("ix_cod_payout_item_shipment_id", "cod_payout_item", ["shipment_id"])
    op.create_table(
        "finance_change",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("shipment_id", sa.Integer, sa.ForeignKey("shipment.id")),
        sa.Column("field", sa.String(50), nullable=False),
        sa.Column("old_value", sa.String(200)),
        sa.Column("new_value", sa.String(200)),
        sa.Column("changed_at", sa.DateTime, nullable=False, server_default=sa.func.current_timestamp()),
    )
    op.create_index("ix_finance_change_shipment_id", "finance_change", ["shipment_id"])
    op.add_column("shipment", sa.Column("invoice_status", sa.String(30)))
    op.add_column("shipment", sa.Column("cod_status", sa.String(30)))
    conn = op.get_bind()
    conn.execute(sa.text(
        "UPDATE shipment SET invoice_status = 'nije_fakturisano' "
        "WHERE postage_payer = 'posiljalac' AND postage > 0"
    ))
    conn.execute(sa.text("UPDATE shipment SET cod_status = 'nije_isplacen' WHERE cod_amount > 0"))
    op.create_index("ix_shipment_invoice_status", "shipment", ["invoice_status"])
    op.create_index("ix_shipment_cod_status", "shipment", ["cod_status"])


def downgrade() -> None:
    op.drop_index("ix_shipment_cod_status", "shipment")
    op.drop_index("ix_shipment_invoice_status", "shipment")
    with op.batch_alter_table("shipment") as batch:
        batch.drop_column("cod_status")
        batch.drop_column("invoice_status")
    for table in ("finance_change", "cod_payout_item", "cod_payout", "invoice_item", "invoice"):
        op.drop_table(table)
