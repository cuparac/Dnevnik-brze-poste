"""Novi kuriri u spisku: Speedy Express i Pakster (zahtev vlasnika 2026-12-19).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-19

Izvori (zvanični sajtovi i registar RATEL, provereno 2026-12-19):
- Speedy Express (Speedy Express BG doo, Branka Momirova 1/4): polje „Prati svoju pošiljku“ je na početnoj strani
  https://speedy-kurir.rs/ — izgled broja nije naveden. Adresa speedyexpress.rs NIJE njihova: to je nezavisan blog.
- Pakster (Pakster doo Beograd, Dalmatinska 72): https://app.pakster.rs/pracenje — stranica kao primer broja
  navodi „KS-A7F93KD1“; pravilo o broju nije objavljeno, pa se ne proverava.

Kao i u 0010, kurir se ne dodaje ako ga korisnik već ima pod istim ili dužim/kraćim nazivom (npr. „Speedy“).
"""
import re

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

NEW_COURIERS = [
    {"name": "Speedy Express", "example": None, "tracking_url": "https://speedy-kurir.rs/"},
    {"name": "Pakster", "example": "KS-A7F93KD1", "tracking_url": "https://app.pakster.rs/pracenje"},
]


def name_key(name: str) -> str:
    return re.sub(r"[^0-9a-z]", "", name.casefold())


def same_courier(new: str, old: str) -> bool:
    """Isti naziv, ili jedan počinje drugim (najmanje 3 znaka): „speedyexpress“ ~ „speedy“."""
    if not new or not old:
        return False
    short, long = sorted((new, old), key=len)
    return len(short) >= 3 and long.startswith(short)


def upgrade() -> None:
    conn = op.get_bind()
    existing = [name_key(n) for (n,) in conn.execute(sa.text("SELECT name FROM courier"))]
    for courier in NEW_COURIERS:
        if any(same_courier(name_key(courier["name"]), key) for key in existing):
            continue
        conn.execute(
            sa.text("INSERT INTO courier (name, is_active, digits_only, example, tracking_url) "
                    "VALUES (:name, 1, 0, :example, :tracking_url)"),
            courier,
        )


def downgrade() -> None:
    pass  # kuriri ostaju: na njih mogu da se odnose unete pošiljke
