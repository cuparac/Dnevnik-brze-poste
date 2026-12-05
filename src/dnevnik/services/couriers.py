"""Kurirske službe."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from dnevnik.db.models import Courier


def list_couriers(session: Session, only_active: bool = True) -> list[Courier]:
    stmt = select(Courier).order_by(Courier.id)
    if only_active:
        stmt = stmt.where(Courier.is_active.is_(True))
    return list(session.scalars(stmt))
