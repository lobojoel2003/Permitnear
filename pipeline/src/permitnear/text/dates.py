"""Lenient date parsing for the many ways agencies write dates."""

from __future__ import annotations

import re
from datetime import date

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}  # fmt: skip

_NUMERIC = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b")
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_WORDY = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})\b",
    re.IGNORECASE,
)


def _year(value: str) -> int:
    year = int(value)
    return year + 2000 if year < 100 else year


def parse_date(text: str | None) -> date | None:
    """Return the first date found in ``text`` or ``None``.

    >>> parse_date("1/19/2027")
    datetime.date(2027, 1, 19)
    >>> parse_date("Dec. 15, 2026")
    datetime.date(2026, 12, 15)
    >>> parse_date("to be determined") is None
    True
    """
    if not text:
        return None
    candidates: list[tuple[int, date]] = []
    for match in _ISO.finditer(text):
        try:
            candidates.append((match.start(), date(*map(int, match.groups()))))
        except ValueError:
            continue
    for match in _NUMERIC.finditer(text):
        month, day, year = match.groups()
        try:
            candidates.append((match.start(), date(_year(year), int(month), int(day))))
        except ValueError:
            continue
    for match in _WORDY.finditer(text):
        month_name, day, year = match.groups()
        month = MONTHS[month_name.lower()[:3]]
        try:
            candidates.append((match.start(), date(int(year), month, int(day))))
        except ValueError:
            continue
    if not candidates:
        return None
    return min(candidates, key=lambda item: item[0])[1]


def parse_range(text: str | None) -> tuple[date | None, date | None]:
    """Parse "12/15/2026 - 01/14/2027" or "Dec. 15, 2026, through Jan. 14, 2027"."""
    if not text:
        return None, None
    parts = re.split(r"\s+(?:-|–|—|to|through|thru)\s+", text, maxsplit=1, flags=re.IGNORECASE)
    start = parse_date(parts[0])
    end = parse_date(parts[1]) if len(parts) > 1 else None
    if start and end and end < start:
        # Agencies sometimes forget to roll the year over: "12/10/2026 - 01/09/2026".
        try:
            rolled = end.replace(year=end.year + 1)
        except ValueError:  # Feb 29
            rolled = end.replace(year=end.year + 1, day=28)
        if 0 <= (rolled - start).days <= 180:
            end = rolled
    return start, end
