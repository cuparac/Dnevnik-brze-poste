from datetime import date

import pytest

from dnevnik.dates import DateError, format_date, parse_date

TODAY = date(2026, 12, 5)


def test_format_is_day_month_year():
    assert format_date(date(2026, 3, 7)) == "07.03.2026."


@pytest.mark.parametrize(
    "text, expected",
    [
        ("05.12.2026.", date(2026, 12, 5)),
        ("5.12.2026", date(2026, 12, 5)),
        ("3.4.2026", date(2026, 4, 3)),  # dan pa mesec, nikad mesec pa dan
        ("13/01/2026", date(2026, 1, 13)),
        ("1-2-26", date(2026, 2, 1)),
        ("25.11.", date(2026, 11, 25)),
        ("25.11", date(2026, 11, 25)),
        (" 7 3 2025 ", date(2025, 3, 7)),
    ],
)
def test_parse_day_month_year(text, expected):
    assert parse_date(text, TODAY) == expected


@pytest.mark.parametrize("text", ["", "abc", "12", "31.02.2026", "1.13.2026", "1.1.202", "2026-12-05x"])
def test_parse_rejects_invalid(text):
    with pytest.raises(DateError):
        parse_date(text, TODAY)


def test_month_first_input_is_not_accepted_silently():
    # 12/31/2026 (američki redosled) je neispravan datum, ne 31. decembar.
    with pytest.raises(DateError):
        parse_date("12/31/2026", TODAY)
