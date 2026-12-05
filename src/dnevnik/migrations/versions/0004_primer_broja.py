"""Primer broja pošiljke po kurirskoj službi i provereni oblici iz zvaničnih stranica za praćenje.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-05

Izvori (provereno 2026-12-05):
- City Express (cityexpress.rs/pracenje-posiljke): početci 688 001, 688 002, 688 005; oblik iz specifikacije projekta.
- BEX (bexexpress.rs/pracenje-posiljke): primer „206897445“; pravilo o dužini nije objavljeno, pa se ne proverava.
- Post Express (posta.rs, Praćenje pošiljke): Post-ekspres pošiljke počinju sa „PE“. Primer „PE123456789RS“
  prati međunarodni UPU S10 oblik (2 slova, 9 cifara, RS); dužina nije objavljena na posta.rs, pa se ne proverava.
- D Express i AKS: zvanične stranice ne navode izgled broja — bez pravila i bez primera.
Postojeća podešavanja koja je korisnik već menjao se ne prepisuju (menja se samo prazno polje).
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

EXAMPLES = {
    "City Express": "688 001/12345678",
    "BEX": "206897445",
    "Post Express": "PE123456789RS",
}


def upgrade() -> None:
    op.add_column("courier", sa.Column("example", sa.String(50)))
    conn = op.get_bind()
    for name, example in EXAMPLES.items():
        conn.execute(
            sa.text("UPDATE courier SET example = :e WHERE name = :n AND example IS NULL"), {"e": example, "n": name}
        )
    conn.execute(sa.text(
        "UPDATE courier SET tracking_prefixes = 'PE' WHERE name = 'Post Express' AND tracking_prefixes IS NULL"
    ))


def downgrade() -> None:
    with op.batch_alter_table("courier") as batch:
        batch.drop_column("example")
