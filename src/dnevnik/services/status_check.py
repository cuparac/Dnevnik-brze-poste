"""FAZA 3a/3b: zvanična stranica za praćenje i provera statusa na zahtev korisnika.

Program ne čita stranice kurira: otvara zvaničnu stranicu u pregledaču, a broj pošiljke
kopira u clipboard. Status koji korisnik vidi na stranici upisuje on sam; promena ide u istoriju sa izvorom
„Provera statusa kod kurira“. Zvanični API-ji su u `cityexpress_api` i `postexpress_api`, a zbirna provera u
`bulk_check`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from dnevnik.db.models import Courier, DeliveryStatus, Shipment
from dnevnik.i18n import tr
from dnevnik.services.shipments import set_delivery_status, set_picked_up
from dnevnik.services.tracking import compact

SOURCE_CHECK = "provera"
# Kuriri čija stranica za praćenje početak broja (npr. 688001) bira iz padajućeg menija, pa se kopira samo
# ostatak broja (zahtev vlasnika 2026-12-06). Post Express („PE…“) i ostali primaju ceo broj.
PREFIX_FROM_MENU = {"City Express"}


@dataclass
class CheckItem:
    id: int
    sent_date: date | None
    recipient_name: str
    courier_name: str
    tracking_number: str | None
    tracking_url: str | None
    picked_up: bool
    delivery_status: str
    prefixes: tuple[str, ...] = ()
    company_id: int | None = None

    @property
    def page_number(self) -> str:
        """Broj za polje na stranici kurira: bez razmaka i kosih crta; za City Express bez početka
        (688001/002/005), jer se on na stranici bira iz padajućeg menija."""
        number = compact(self.tracking_number)
        return number[len(self.page_prefix):]

    @property
    def page_prefix(self) -> str:
        """Početak broja koji se bira na stranici kurira ("" = kopira se ceo broj)."""
        number = compact(self.tracking_number)
        if self.courier_name in PREFIX_FROM_MENU:
            for prefix in sorted(self.prefixes, key=len, reverse=True):
                if number.startswith(prefix) and len(number) > len(prefix):
                    return prefix
        return ""

    def page_problem(self) -> str | None:
        """Zašto stranica ne može da se otvori za ovu pošiljku (None = može)."""
        if not self.tracking_url:
            return (tr("Za kurira {0} nije upisana stranica za praćenje (Šifarnici → Kurirske službe "
                       "→ Izmeni).", self.courier_name))
        if not self.tracking_number:
            return tr("Pošiljka nema broj pošiljke.")
        return None


def check_items(session: Session, shipment_ids: list[int]) -> list[CheckItem]:
    """Pošiljke za proveru, istim redom kao `shipment_ids` (obrisane se preskaču)."""
    if not shipment_ids:
        return []
    rows = session.execute(
        select(Shipment, Courier)
        .join(Courier, Shipment.courier_id == Courier.id)
        .where(Shipment.id.in_(shipment_ids), Shipment.is_deleted.is_(False))
    ).all()
    by_id = {
        s.id: CheckItem(s.id, s.sent_date, s.recipient_name, c.name, s.tracking_number, c.tracking_url,
                        bool(s.picked_up), s.delivery_status, tuple(compact(p) for p in c.prefixes),
                        s.company_id)
        for s, c in rows
    }
    return [by_id[i] for i in shipment_ids if i in by_id]


def apply_check(session: Session, shipment_id: int, picked_up: bool, delivery: DeliveryStatus) -> int:
    """Upisuje status utvrđen na stranici kurira; vraća broj promena (0 ako je sve isto)."""
    changed = set_picked_up(session, [shipment_id], picked_up, SOURCE_CHECK)
    changed += set_delivery_status(session, [shipment_id], delivery, SOURCE_CHECK)
    return changed
