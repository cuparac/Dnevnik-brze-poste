"""FAZA 3a/3b: zvanična stranica za praćenje i provera statusa na zahtev korisnika.

Program ne čita stranice kurira i ne šalje im zahteve: otvara zvaničnu stranicu u pregledaču, a broj pošiljke
kopira u clipboard. Status koji korisnik vidi na stranici upisuje on sam; promena ide u istoriju sa izvorom
„Provera statusa kod kurira“. Zvanične API integracije (Pošta, BEX…) zahtevaju nalog kod kurira — vidi
`docs/09-faza-3.md`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from dnevnik.db.models import Courier, DeliveryStatus, Shipment
from dnevnik.services.shipments import set_delivery_status, set_picked_up
from dnevnik.services.tracking import compact

SOURCE_CHECK = "provera"


@dataclass
class CheckItem:
    id: int
    sent_date: date
    recipient_name: str
    courier_name: str
    tracking_number: str | None
    tracking_url: str | None
    picked_up: bool
    delivery_status: str

    @property
    def page_number(self) -> str:
        """Broj za polje na stranici kurira: bez razmaka i kosih crta (City Express prima samo cifre i crtice)."""
        return compact(self.tracking_number)

    def page_problem(self) -> str | None:
        """Zašto stranica ne može da se otvori za ovu pošiljku (None = može)."""
        if not self.tracking_url:
            return (f"Za kurira {self.courier_name} nije upisana stranica za praćenje "
                    "(Šifarnici → Kurirske službe → Izmeni).")
        if not self.tracking_number:
            return "Pošiljka nema broj pošiljke."
        return None


def check_items(session: Session, shipment_ids: list[int]) -> list[CheckItem]:
    """Pošiljke za proveru, istim redom kao `shipment_ids` (obrisane se preskaču)."""
    if not shipment_ids:
        return []
    rows = session.execute(
        select(Shipment, Courier.name, Courier.tracking_url)
        .join(Courier, Shipment.courier_id == Courier.id)
        .where(Shipment.id.in_(shipment_ids), Shipment.is_deleted.is_(False))
    ).all()
    by_id = {
        s.id: CheckItem(s.id, s.sent_date, s.recipient_name, name, s.tracking_number, url, bool(s.picked_up),
                        s.delivery_status)
        for s, name, url in rows
    }
    return [by_id[i] for i in shipment_ids if i in by_id]


def apply_check(session: Session, shipment_id: int, picked_up: bool, delivery: DeliveryStatus) -> int:
    """Upisuje status utvrđen na stranici kurira; vraća broj promena (0 ako je sve isto)."""
    changed = set_picked_up(session, [shipment_id], picked_up, SOURCE_CHECK)
    changed += set_delivery_status(session, [shipment_id], delivery, SOURCE_CHECK)
    return changed
