"""FAZA 1: primaoci, istorija statusa, podešavanja, oblik broja pošiljke, dodatna polja pošiljke.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05
"""
import re

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# City Express oblik broja iz specifikacije projekta (primeri „688 001/12345678“).
CITY_EXPRESS_FORMAT = "### ###/########"


def upgrade() -> None:
    op.create_table(
        "recipient",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False, server_default="fizicko"),
        sa.Column("pib", sa.String(9)),
        sa.Column("registration_number", sa.String(8)),
        sa.Column("phone", sa.String(50)),
        sa.Column("phone2", sa.String(50)),
        sa.Column("address", sa.String(200)),
        sa.Column("city", sa.String(100)),
        sa.Column("note", sa.Text),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.current_timestamp()),
    )
    op.create_index("ix_recipient_name", "recipient", ["name"])
    op.create_table(
        "status_change",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("shipment_id", sa.Integer, sa.ForeignKey("shipment.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("old_value", sa.String(30)),
        sa.Column("new_value", sa.String(30), nullable=False),
        sa.Column("changed_at", sa.DateTime, nullable=False),
        sa.Column("source", sa.String(20), nullable=False, server_default="rucno"),
    )
    op.create_index("ix_status_change_shipment_id", "status_change", ["shipment_id"])
    op.create_table(
        "setting",
        sa.Column("key", sa.String(50), primary_key=True),
        sa.Column("value", sa.Text),
    )
    # Obično ALTER TABLE ADD COLUMN (SQLite to podržava bez ponovnog pravljenja tabele i bez gubitka podataka).
    op.add_column("courier", sa.Column("number_format", sa.String(50)))
    op.add_column("courier", sa.Column("min_length", sa.Integer))
    op.add_column("courier", sa.Column("max_length", sa.Integer))
    op.add_column("courier", sa.Column("digits_only", sa.Boolean, nullable=False, server_default=sa.false()))
    # SQLite dozvoljava strani ključ u ADD COLUMN (vrednost NULL); Alembic to ne pravi sam, pa ide direktan SQL.
    op.execute("ALTER TABLE shipment ADD COLUMN recipient_id INTEGER REFERENCES recipient (id)")
    op.add_column("shipment", sa.Column("recipient_kind", sa.String(20)))
    op.add_column("shipment", sa.Column("address", sa.String(200)))
    op.add_column("shipment", sa.Column("city", sa.String(100)))
    op.add_column("shipment", sa.Column("note", sa.Text))
    op.add_column("shipment", sa.Column("updated_at", sa.DateTime))
    op.create_index("ix_shipment_recipient_id", "shipment", ["recipient_id"])

    conn = op.get_bind()
    conn.execute(sa.text("UPDATE courier SET number_format = :f WHERE name = 'City Express'"), {"f": CITY_EXPRESS_FORMAT})

    # Postojeći City Express brojevi sa tačno 14 cifara dobijaju oblik „688 001/12345678“.
    rows = conn.execute(sa.text(
        "SELECT s.id, s.tracking_number FROM shipment s JOIN courier c ON c.id = s.courier_id "
        "WHERE c.name = 'City Express' AND s.tracking_number IS NOT NULL"
    )).fetchall()
    for sid, number in rows:
        digits = re.sub(r"\D", "", number)
        if len(digits) == 14:
            formatted = f"{digits[:3]} {digits[3:6]}/{digits[6:]}"
            conn.execute(sa.text("UPDATE shipment SET tracking_number = :t WHERE id = :i"), {"t": formatted, "i": sid})

    # Primaoci iz ranijih pošiljaka: jedan zapis po paru ime + telefon (isto ime sa drugim telefonom = drugi primalac).
    conn.execute(sa.text(
        "INSERT INTO recipient (name, kind, phone, created_at) "
        "SELECT recipient_name, 'fizicko', recipient_phone, MIN(created_at) FROM shipment "
        "GROUP BY recipient_name, COALESCE(recipient_phone, '')"
    ))
    conn.execute(sa.text(
        "UPDATE shipment SET recipient_kind = 'fizicko', recipient_id = ("
        " SELECT r.id FROM recipient r WHERE r.name = shipment.recipient_name"
        " AND COALESCE(r.phone, '') = COALESCE(shipment.recipient_phone, ''))"
    ))


def downgrade() -> None:
    op.drop_index("ix_shipment_recipient_id", "shipment")
    with op.batch_alter_table("shipment") as batch:
        for col in ("updated_at", "note", "city", "address", "recipient_kind", "recipient_id"):
            batch.drop_column(col)
    with op.batch_alter_table("courier") as batch:
        for col in ("digits_only", "max_length", "min_length", "number_format"):
            batch.drop_column(col)
    op.drop_table("setting")
    op.drop_table("status_change")
    op.drop_table("recipient")
