"""FAZA 3a: zvanična stranica za praćenje po kurirskoj službi.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-05

Adrese su sa zvaničnih sajtova kurira (provereno 2026-12-05). Nijedan sajt ne objavljuje link koji sadrži broj
pošiljke, pa program otvara stranicu, a broj kopira u clipboard. Upisuje se samo gde je polje prazno.
D Express: zvanična stranica za praćenje navodi primer koda „CE0000172147“; upisuje se kao primer broja samo ako
primer nije zadat (pravilo dužine se ne uvodi).
"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

PAGES = {
    "City Express": "https://www.cityexpress.rs/pracenje-posiljke",
    "BEX": "https://bexexpress.rs/pracenje-posiljke",
    "Post Express": "https://www.posta.rs/lat/alati/pracenje-posiljke.aspx",
    "D Express": "https://www.dexpress.rs/rs/pracenje-posiljaka",
    "AKS": "https://www.aks.rs/pracenje-posiljke/",
}


def upgrade() -> None:
    op.add_column("courier", sa.Column("tracking_url", sa.String(300)))
    conn = op.get_bind()
    for name, url in PAGES.items():
        conn.execute(sa.text("UPDATE courier SET tracking_url = :u WHERE name = :n AND tracking_url IS NULL"),
                     {"u": url, "n": name})
    conn.execute(sa.text(
        "UPDATE courier SET example = 'CE0000172147' WHERE name = 'D Express' AND example IS NULL"
    ))


def downgrade() -> None:
    with op.batch_alter_table("courier") as batch:
        batch.drop_column("tracking_url")
