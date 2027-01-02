"""Novčani iznosi: uvek Decimal u kodu, cele pare u bazi. Nikada float."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from dnevnik.i18n import tr

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_INPUT = Decimal("999999999.99")  # samo za unos (npr. broj pošiljke u pogrešnom polju); zbirovi smeju da budu veći

_THOUSANDS_DOT = re.compile(r"^\d{1,3}(\.\d{3})+$")


class MoneyError(ValueError):
    pass


def parse_amount(value: object) -> Decimal:
    """Pretvara unos u Decimal sa 2 decimale.

    Pravila (srpski format): zarez je decimalni separator, tačka je separator hiljada.
    Ako unos ima samo tačku, ona je decimalni separator, osim kada je unos u obliku
    hiljada (npr. "1.250" ili "1.250.000"), kada je tačka separator hiljada.
    """
    if isinstance(value, float):
        raise MoneyError("Novčani iznos ne sme biti float.")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        text = value.strip().replace(" ", "").replace(" ", "")
        if text == "":
            raise MoneyError(tr("Iznos nije unet."))
        if "," in text:
            text = text.replace(".", "").replace(",", ".")
        elif _THOUSANDS_DOT.match(text):
            text = text.replace(".", "")
        try:
            result = Decimal(text)
        except InvalidOperation as exc:
            raise MoneyError(tr("Neispravan iznos: {0!r}", value)) from exc
    else:
        raise MoneyError(tr("Nepodržan tip iznosa: {0}", type(value).__name__))
    if not result.is_finite() or (isinstance(value, str) and abs(result) > MAX_INPUT):
        raise MoneyError(tr("Neispravan iznos."))
    return result.quantize(CENT, rounding=ROUND_HALF_UP)


def to_para(amount: Decimal) -> int:
    return int((parse_amount(amount) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def from_para(para: int) -> Decimal:
    return (Decimal(int(para)) / 100).quantize(CENT)


def format_amount(amount: Decimal | None) -> str:
    """1250.5 -> '1.250,50'. None -> ''."""
    if amount is None:
        return ""
    text = f"{parse_amount(amount):,.2f}"  # 1,250.50
    return text.replace(",", "\u0000").replace(".", ",").replace("\u0000", ".")
