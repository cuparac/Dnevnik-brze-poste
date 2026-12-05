"""Podešavanja programa sačuvana u bazi (aktivna firma, vidljive kolone...)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from dnevnik.db.models import Setting


def get_setting(session: Session, key: str, default: str | None = None) -> str | None:
    row = session.get(Setting, key)
    return row.value if row is not None and row.value is not None else default


def set_setting(session: Session, key: str, value: str | None) -> None:
    row = session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
    session.commit()
