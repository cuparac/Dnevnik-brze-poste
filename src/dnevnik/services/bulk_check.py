"""Zbirna provera statusa kod kurira (1.2.8, zahtev vlasnika): više pošiljaka odjednom, uz predlog za svaku.

Kurir se pita samo na zahtev korisnika (pravilo 16), pošiljku po pošiljku. Ništa se ne upisuje bez potvrde.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from dnevnik.db.models import DeliveryStatus, Shipment
from dnevnik.i18n import tr
from dnevnik.services.courier_api import CourierApiError
from dnevnik.services.status_check import CheckItem

FINISHED = {DeliveryStatus.DELIVERED.value, DeliveryStatus.RETURNED.value}


def unfinished_ids(session: Session, company_id: int | None) -> list[int]:
    """Sve pošiljke koje nisu ni isporučene ni vraćene (najnovije prvo); None = sve firme."""
    stmt = select(Shipment.id).where(Shipment.is_deleted.is_(False), Shipment.delivery_status.not_in(FINISHED))
    if company_id is not None:
        stmt = stmt.where(Shipment.company_id == company_id)
    return list(session.scalars(stmt.order_by(Shipment.id.desc())))


@dataclass(frozen=True)
class Job:
    index: int
    item: CheckItem
    access: object


def skip_reason(item: CheckItem, supported: bool, access) -> str | None:
    """Zašto se za ovu pošiljku kurir ne pita (None = pita se)."""
    if item.delivery_status in FINISHED:
        return tr("Ne proverava se: već je završena.")
    if not supported:
        return tr("Za ovog kurira nema provere u programu.")
    if not item.tracking_number:
        return tr("Pošiljka nema broj pošiljke.")
    if access is None:
        return tr("Pristup kuriru nije upisan (Podešavanja, kartica API).")
    return None


def proposal(item: CheckItem, result) -> tuple[bool, DeliveryStatus] | None:
    """(kurir preuzeo, isporuka) ako se razlikuje od programa; „preuzeto“ se ne skida ako je već upisano."""
    if not result.events:
        return None
    new = (item.picked_up or result.picked_up, result.delivery)
    return None if (new[0], new[1].value) == (item.picked_up, item.delivery_status) else new


def ask_all(jobs: list[Job], ask: Callable[[Job], object], stopped: Callable[[], bool],
            emit: Callable[[Job, object, str | None], None]) -> None:
    """Pita redom i javlja (pošiljka, odgovor, greška). Kad pristup ili veza ne rade, sa istim pristupom se više ne
    pokušava: ne čeka se uzalud za svaku pošiljku i kuriru se ne šalje više puta pogrešna lozinka."""
    repeated: dict[tuple, tuple[str, int]] = {}
    blocked: dict[tuple, str] = {}
    for job in jobs:
        if stopped():
            return
        group = (job.item.courier_name, job.access)
        if group in blocked:
            emit(job, None, blocked[group])
            continue
        try:
            result = ask(job)
        except CourierApiError as err:
            text = str(err)
            last, count = repeated.get(group, ("", 0))
            count = count + 1 if text == last else 1
            repeated[group] = (text, count)
            if err.stop_after and count >= err.stop_after:
                blocked[group] = text
            emit(job, None, text)
        except Exception as err:  # noqa: BLE001 - jedna neočekivana greška ne prekida proveru ostalih
            emit(job, None, tr("Neočekivana greška ({0}).", err.__class__.__name__))
        else:
            repeated.pop(group, None)
            emit(job, result, None)
