"""Sopstveni tipovi kolona."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Integer
from sqlalchemy.types import TypeDecorator

from dnevnik.money import from_para, to_para


class Money(TypeDecorator):
    """Decimal u Python-u, cele pare (INTEGER) u SQLite-u.

    SQLAlchemy `Numeric` na SQLite-u čuva vrednost kao REAL (floating-point),
    što je za novac nedozvoljeno; zato koristimo celobrojne pare.
    """

    impl = Integer
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return to_para(value)

    def process_result_value(self, value, dialect) -> Decimal | None:
        if value is None:
            return None
        return from_para(value)
