from datetime import date

import pytest

from permitnear.text.dates import parse_date, parse_range


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1/19/2027", date(2027, 1, 19)),
        ("12/15/2026", date(2026, 12, 15)),
        ("2026-12-11", date(2026, 12, 11)),
        ("Dec. 15, 2026", date(2026, 12, 15)),
        ("Sept. 3, 2026", date(2026, 9, 3)),
        ("Thursday, January 13, 2027 6:00 p.m. ET", date(2027, 1, 13)),
        ("to be determined", None),
        ("-", None),
        (None, None),
        ("13/45/2026", None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


def test_parse_range_variants():
    assert parse_range("12/15/2026 - 01/14/2027") == (date(2026, 12, 15), date(2027, 1, 14))
    assert parse_range("Dec. 15, 2026, through Jan. 14, 2027.") == (
        date(2026, 12, 15),
        date(2027, 1, 14),
    )
    assert parse_range("11/13/2026 - to be determined") == (date(2026, 11, 13), None)
    assert parse_range("") == (None, None)


def test_parse_range_fixes_missing_year_rollover():
    # Seen on IDEM's site: the end date kept the old year.
    assert parse_range("12/10/2026 - 01/09/2026") == (date(2026, 12, 10), date(2027, 1, 9))


def test_parse_range_keeps_real_backwards_ranges():
    start, end = parse_range("12/10/2026 - 01/09/2020")
    assert (start, end) == (date(2026, 12, 10), date(2020, 1, 9))
