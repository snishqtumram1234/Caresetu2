"""dates.py: every day-first format seen in the pack -> ISO."""

import pytest

from caresetu.dates import find_dates, parse_date


@pytest.mark.parametrize(
    "text,iso",
    [
        ("05/06/2026", "2026-06-05"),
        ("5/6/2026", "2026-06-05"),
        ("05-06-2026", "2026-06-05"),
        ("13.05.2026", "2026-05-13"),
        ("12/03/26", "2026-03-12"),
        ("01-May-26", "2026-05-01"),
        ("28 Apr 2026", "2026-04-28"),
        ("23rd June 2026", "2026-06-23"),
        ("1st Sept 2026", "2026-09-01"),
        ("21st October 2026", "2026-10-21"),
        ("12 March, 2026", "2026-03-12"),
        ("March 12, 2026", "2026-03-12"),
        ("2026-03-12", "2026-03-12"),
    ],
)
def test_formats(text: str, iso: str) -> None:
    assert parse_date(f"Review on {text} (Thu)") == iso


@pytest.mark.parametrize(
    "text",
    [
        "BP 164/107 mmHg",
        "x 5/7",
        "x 6/12",
        "APGAR 9/10",
        "Platelets 1.9 lakh",
        "1-0-1",
        "12-0-6 U",
        "32/05/2026",
    ],
)
def test_not_dates(text: str) -> None:
    assert find_dates(text) == []


def test_find_dates_positions_and_order() -> None:
    hits = find_dates("CAG on 16 Apr 2026; review 28/04/2026")
    assert [h[3] for h in hits] == ["2026-04-16", "2026-04-28"]
    assert hits[0][2] == "16 Apr 2026"
