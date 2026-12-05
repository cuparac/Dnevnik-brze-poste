"""FAZA 2d: evidencija rezervnih kopija i vraćanja baze.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-05
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "backup_record",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("path", sa.Text, nullable=False),
        sa.Column("size_bytes", sa.Integer),
        sa.Column("ok", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("message", sa.Text),
    )


def downgrade() -> None:
    op.drop_table("backup_record")
