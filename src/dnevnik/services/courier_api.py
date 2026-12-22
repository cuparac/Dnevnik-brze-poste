"""Zajedničko za provere statusa preko API-ja kurira (`cityexpress_api`, `postexpress_api`)."""

from __future__ import annotations


class CourierApiError(Exception):
    """Greška koja se prikazuje korisniku (bez ključa, korisničkog imena i lozinke u tekstu)."""
