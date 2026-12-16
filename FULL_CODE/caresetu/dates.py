"""Day-first Indian date formats to ISO YYYY-MM-DD."""

from __future__ import annotations

import re
from datetime import date

MONTHS = {
    m: i
    for i, names in enumerate(
        [
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ],
        1,
    )
    for m in names
}
_MON = r"(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")"

# Each pattern: (regex, kind). Numeric dates are always day-first.
DATE_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(?<![\d/.\-])(\d{4})-(\d{2})-(\d{2})(?![\d/\-]|\.\d)"), "iso"),  # a full stop may end it
    (re.compile(r"(?<![\d/.\-])(\d{1,2})([/.\-])(\d{1,2})\2(\d{4}|\d{2})(?![\d/\-]|\.\d)"), "dmy"),
    (
        re.compile(
            r"(?<![\w])(\d{1,2})(?:st|nd|rd|th)?[\s\-]+(" + _MON + r")\.?,?[\s\-]+(\d{4}|\d{2})(?![\d])", re.I
        ),
        "d_mon_y",
    ),
    (
        re.compile(r"(?<![\w])(" + _MON + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})(?![\d])", re.I),
        "mon_d_y",
    ),
]


def _year(y: str) -> int:
    n = int(y)
    return 2000 + n if len(y) == 2 else n


def _make(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _from_match(m: re.Match, kind: str) -> date | None:
    if kind == "iso":
        return _make(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if kind == "dmy":
        return _make(_year(m.group(4)), int(m.group(3)), int(m.group(1)))
    if kind == "d_mon_y":
        return _make(_year(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    return _make(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))


def find_dates(text: str) -> list[tuple[int, int, str, str]]:
    """All dates in `text`: (start, end, as_written, iso), in order, non-overlapping."""
    hits: list[tuple[int, int, str, str]] = []
    taken: list[tuple[int, int]] = []
    for rx, kind in DATE_PATTERNS:
        for m in rx.finditer(text):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            d = _from_match(m, kind)
            if d:
                hits.append((m.start(), m.end(), m.group(0), d.isoformat()))
                taken.append((m.start(), m.end()))
    return sorted(hits)


def parse_date(text: str) -> str | None:
    """First date in `text` as ISO YYYY-MM-DD, or None."""
    hits = find_dates(text)
    return hits[0][3] if hits else None
