"""Novi kuriri u spisku: X Express, GLS, M-ONE, DHL Express (zahtev vlasnika 2026-12-17).

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-17

Izvori (zvanični sajtovi, provereno 2026-12-17):
- X Express: x-express.rs (xexpress.rs preusmerava tamo), „Praćenje pošiljke“ —
  https://www.x-express.rs/korisnicki-panel/pracenje-posiljke. Stranica kao primer broja navodi „26-0001234567“
  (unosi se u celosti, bez razmaka); pravilo o dužini nije objavljeno, pa se ne proverava.
- GLS Srbija: https://gls-group.com/RS/sr/pracenje-paketa/ — izgled broja nije naveden.
- M-ONE (kurirska služba, Milšped): polje za praćenje je na početnoj strani https://www.m-one.rs/ — izgled broja nije
  naveden.
- DHL Express Srbija (pre svega međunarodne pošiljke): https://www.dhl.com/rs-sr/home/pracenje.html — izgled broja
  nije naveden na stranici.
- Daily Express nije dodat: sajt dailyexpress.rs ima istekao sertifikat, pa se nije mogao proveriti.

Kurir se ne dodaje ako korisnik već ima tog kurira pod istim ili dužim/kraćim nazivom (bez obzira na velika/mala
slova, razmake i crtice: „Xexpress“, „X-Express“, „GLS Srbija“, „DHL“) — postojeći ostaje kakav jeste.
"""
import re

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

NEW_COURIERS = [
    {"name": "X Express", "example": "26-0001234567",
     "tracking_url": "https://www.x-express.rs/korisnicki-panel/pracenje-posiljke"},
    {"name": "GLS", "example": None, "tracking_url": "https://gls-group.com/RS/sr/pracenje-paketa/"},
    {"name": "M-ONE", "example": None, "tracking_url": "https://www.m-one.rs/"},
    {"name": "DHL Express", "example": None, "tracking_url": "https://www.dhl.com/rs-sr/home/pracenje.html"},
]


def name_key(name: str) -> str:
    """„X-Express“, „x express“, „XExpress“ → „xexpress“ (isti kurir)."""
    return re.sub(r"[^0-9a-z]", "", name.casefold())


def same_courier(new: str, old: str) -> bool:
    """Isti naziv, ili jedan počinje drugim (najmanje 3 znaka): „gls“ ~ „glssrbija“, „dhlexpress“ ~ „dhl“."""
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
