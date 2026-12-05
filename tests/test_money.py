from decimal import Decimal

import pytest

from dnevnik.money import MoneyError, format_amount, from_para, parse_amount, to_para


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1250,50", "1250.50"),
        ("1.250,50", "1250.50"),
        ("1250.50", "1250.50"),
        ("1.250", "1250.00"),
        ("1.250.000", "1250000.00"),
        ("0,1", "0.10"),
        (" 300 ", "300.00"),
        ("12,345", "12.35"),  # zaokruživanje na pare (pola naviše)
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize("bad", ["", "abc", "1,2,3x", "NaN", "Infinity"])
def test_parse_amount_rejects_invalid(bad):
    with pytest.raises(MoneyError):
        parse_amount(bad)


def test_float_is_rejected():
    with pytest.raises(MoneyError):
        parse_amount(0.1)


def test_para_roundtrip_is_exact():
    for text in ["0,01", "0,10", "0,20", "999999,99", "1234567,89"]:
        amount = parse_amount(text)
        assert from_para(to_para(amount)) == amount


def test_sum_has_no_float_error():
    # 0.1 + 0.2 u float-u daje 0.30000000000000004
    total = sum((parse_amount("0,10"), parse_amount("0,20")), Decimal("0"))
    assert total == Decimal("0.30")


def test_format_amount():
    assert format_amount(Decimal("1250.5")) == "1.250,50"
    assert format_amount(Decimal("0")) == "0,00"
    assert format_amount(None) == ""
