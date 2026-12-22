"""Zajedničko za provere statusa preko API-ja kurira (`cityexpress_api`, `postexpress_api`)."""

from __future__ import annotations


class CourierApiError(Exception):
    """Greška koja se prikazuje korisniku (bez ključa, korisničkog imena i lozinke u tekstu).

    `stop_after`: posle koliko istih grešaka zaredom zbirna provera više ne pita kurira sa tim pristupom
    (0 = nastavlja; npr. nepoznat broj pošiljke ne govori ništa o sledećoj)."""

    def __init__(self, message: str, stop_after: int = 0):
        super().__init__(message)
        self.stop_after = stop_after


def access_key(setting: str, company_id: int | None) -> str:
    """Ime podešavanja za pristup jedne firme; bez firme je to zajednički pristup (jedini do 1.2.8)."""
    return setting if company_id is None else f"{setting}:{company_id}"


def access_levels(company_id: int | None) -> tuple[int | None, ...]:
    """Prvo pristup te firme, pa zajednički."""
    return (None,) if company_id is None else (company_id, None)
