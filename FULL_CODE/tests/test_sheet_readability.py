"""Fridge-sheet readability: numbered dots, 'time not written: ask your doctor', the packet line, readable
dates, time-of-day pictures. None of it may add, drop or change a medicine, dose, number or date."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app import views
from caresetu.models import Medicine
from caresetu.pipeline import process

DEMO = (Path(__file__).resolve().parents[1] / "docs" / "demo_new_summary.txt").read_text(encoding="utf-8")
# the demo summary, plus one twice-daily medicine with no time of day written
SUMMARY = DEMO.replace("T Shelcal 500 1-0-1 x 6 mo", "T Shelcal 500 1-0-1 x 6 mo\nT Metoprolol 25 BD x 30d")


def _med(line: str) -> Medicine:
    plan = process("T", f"Rx on discharge:\n1. {line}\n").plan
    assert len(plan.medicines) == 1
    return plan.medicines[0]


@pytest.mark.parametrize(
    "line, missing",
    [
        ("Tab Metoprolol 25 mg BD x 30 days", True),
        ("Tab Metoprolol 25 mg OD x 30 days", True),
        ("Tab Atorvastatin 40 mg OD at night x 30 days", False),
        ("Tab Pantoprazole 40 mg OD before breakfast x 14 days", False),
        ("Tab Paracetamol 500 mg SOS for fever", False),  # SOS: no fixed time to ask about
    ],
)
def test_time_missing_only_when_no_time_of_day_is_written(line, missing):
    assert views.time_missing(_med(line)) is missing


def test_readable_visit_says_the_date_once_in_words():
    assert views.readable_visit("2026-06-05 (शुक्रवार, 5 जून 2026): OPD", "hi") == "5 जून 2026 (शुक्रवार): OPD"
    assert views.readable_visit("2026-06-05 (Friday, 5 June 2026): OPD", "en") == "5 June 2026 (Friday): OPD"


def test_readable_visit_keeps_the_line_if_the_two_dates_disagree():
    line = "2026-06-05 (शुक्रवार, 6 जून 2026): OPD"
    assert views.readable_visit(line, "hi") == line
    assert views.readable_visit("Review when reports come", "hi") == "Review when reports come"


def test_readable_date():
    assert views.readable_date("2026-02-13", "hi") == "13 फ़रवरी 2026"
    assert views.readable_date("2026-02-13", "en") == "13 February 2026"
    assert views.readable_date("13/02/2026", "en") == "13/02/2026"  # not ISO: shown as written
    assert views.readable_date(None, "en") == ""


def test_twelve_colours_and_each_row_numbered():
    assert len(set(views.COLOURS)) == 12
    rows = views.med_rows(process("T-1", SUMMARY), "en")
    assert [r.num for r in rows] == list(range(1, len(rows) + 1))


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_sheet_model_keeps_every_number_and_adds_the_notes(lang):
    ctx = views.sheet_model(process("T-1", SUMMARY), lang)
    ui = ctx["ui"]
    assert ui["packet"] and ui["ask_time"]
    flagged = [r.name for r in ctx["rows"] if r.time_missing]
    assert len(flagged) == 1 and "Metoprolol" in flagged[0]
    assert all(re.search(r"\d", v) for v in ctx["visits"])
    assert not any(re.match(r"\d{4}-\d{2}-\d{2}", v) for v in ctx["visits"])  # readable date first
    assert not re.search(r"\d{4}-\d{2}-\d{2}", ctx["dod"])


def test_hindi_notes_have_no_digits_or_latin_words():
    for key in ("packet", "ask_time"):
        assert not re.search(r"[0-9A-Za-z]", views.UI["hi"][key])


def test_reading_level_reports_the_submission_score_as_is():
    assert views.reading_level({"readability": {"metric": "flesch_kincaid_grade", "score": 6.4}}) == {
        "score": 6.4,
        "class": 6,
        "ok": True,
        "target": 8,
    }
    assert views.reading_level({"readability": {"score": 8.06}})["ok"] is False  # above target is shown
    assert views.reading_level({"readability": {"score": None}}) is None
