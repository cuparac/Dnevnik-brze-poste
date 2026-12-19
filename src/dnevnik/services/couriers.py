"""Kurirske službe i pravila za broj pošiljke."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dnevnik.db.models import Courier
from dnevnik.i18n import tr
from dnevnik.services import ValidationError
from dnevnik.services.tracking import format_digit_count, normalize_tracking


@dataclass
class CourierInput:
    name: str
    prefixes: str = ""  # razdvojeni zarezom, npr. „688001, 688002“
    number_format: str = ""  # npr. „### ###/########“ (# je cifra)
    min_length: str = ""
    max_length: str = ""
    digits_only: bool = False
    is_active: bool = True
    example: str = ""  # primer broja (pomoć pri unosu)
    tracking_url: str = ""  # zvanična stranica za praćenje


OTHER_COURIER = "Ostalo"


def list_couriers(session: Session, only_active: bool = True) -> list[Courier]:
    # „Ostalo“ je uvek poslednje, i kad se posle njega dodaju novi kuriri (1.1.8).
    stmt = select(Courier).order_by(Courier.name == OTHER_COURIER, Courier.id)
    if only_active:
        stmt = stmt.where(Courier.is_active.is_(True))
    return list(session.scalars(stmt))


def courier_to_input(c: Courier) -> CourierInput:
    return CourierInput(
        name=c.name, prefixes=", ".join(c.prefixes), number_format=c.number_format or "",
        min_length=str(c.min_length or ""), max_length=str(c.max_length or ""),
        digits_only=bool(c.digits_only), is_active=bool(c.is_active), example=c.example or "",
        tracking_url=c.tracking_url or "",
    )


def _parse_length(text: str, label: str, errors: list[str]) -> int | None:
    text = (text or "").strip()
    if not text:
        return None
    if not text.isdigit() or int(text) == 0:
        errors.append(tr("{0} mora biti pozitivan ceo broj.", label))
        return None
    return int(text)


def _validate(session: Session, data: CourierInput, courier_id: int | None) -> dict:
    errors: list[str] = []
    name = (data.name or "").strip()
    if not name:
        errors.append(tr("Naziv kurirske službe je obavezan."))
    else:
        stmt = select(Courier.id).where(func.lower(Courier.name) == name.lower())
        if courier_id is not None:
            stmt = stmt.where(Courier.id != courier_id)
        if session.scalar(stmt) is not None:
            errors.append(tr("Kurirska služba „{0}“ već postoji.", name))
    prefixes = [p.strip() for p in (data.prefixes or "").replace(";", ",").split(",") if p.strip()]
    prefixes = ["".join(p.split()).upper() for p in prefixes]
    fmt = (data.number_format or "").strip()
    if fmt:
        if "#" not in fmt or not re.fullmatch(r"[# /\-.]+", fmt):
            errors.append(tr("Oblik broja sme da sadrži samo # (cifra), razmak, /, - i tačku, i bar jedan #."))
    for p in prefixes:
        if fmt and not p.isdigit():
            errors.append(tr("Početak „{0}“ mora sadržati samo cifre kada je zadat oblik broja.", p))
        elif fmt and len(p) > format_digit_count(fmt):
            errors.append(tr("Početak „{0}“ je duži od broja cifara u obliku.", p))
    min_len = _parse_length(data.min_length, tr("Najmanja dužina"), errors)
    max_len = _parse_length(data.max_length, tr("Najveća dužina"), errors)
    if min_len and max_len and min_len > max_len:
        errors.append(tr("Najmanja dužina ne može biti veća od najveće."))
    values = dict(
        name=name, tracking_prefixes=",".join(prefixes) or None, number_format=fmt or None,
        min_length=None if fmt else min_len, max_length=None if fmt else max_len,
        digits_only=False if fmt else bool(data.digits_only), is_active=bool(data.is_active),
    )
    example = (data.example or "").strip()
    if example and not errors:
        # Primer mora da prođe ista pravila kao pravi broj, inače bi zbunjivao korisnika.
        formatted, example_errors = normalize_tracking(Courier(**values), example)
        if example_errors:
            errors.append(tr("Primer broja ne odgovara pravilima: ") + " ".join(example_errors))
        else:
            example = formatted
    url = (data.tracking_url or "").strip()
    if url and (not re.fullmatch(r"https?://[^\s/]+\.[^\s]+", url) or len(url) > 300):
        errors.append(tr("Stranica za praćenje mora biti adresa koja počinje sa https:// (ili http://), bez razmaka."))
    if errors:
        raise ValidationError(errors)
    values["example"] = example or None
    values["tracking_url"] = url or None
    return values


def create_courier(session: Session, data: CourierInput) -> Courier:
    courier = Courier(**_validate(session, data, None))
    session.add(courier)
    session.commit()
    return courier


def update_courier(session: Session, courier_id: int, data: CourierInput) -> Courier:
    courier = session.get(Courier, courier_id)
    if courier is None:
        raise ValidationError([tr("Kurirska služba ne postoji.")])
    for key, value in _validate(session, data, courier_id).items():
        setattr(courier, key, value)
    session.commit()
    return courier
