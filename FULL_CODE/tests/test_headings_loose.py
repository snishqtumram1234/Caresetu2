"""Headings written in other words (v2.9). The summary text here is synthetic, written for these tests."""

import pytest

from caresetu.pipeline import process
from caresetu.sections import heading_key, split_sections


@pytest.mark.parametrize(
    ("line", "key"),
    [
        ("Medicines to continue at home", "medications"),
        ("Home medicines:", "medications"),
        ("YOUR MEDICINES", "medications"),
        ("Take home medication", "medications"),
        ("Stop these medicines", "stop"),
        ("Medicines to be stopped", "stop"),
        ("Medicines to discontinue -", "stop"),
        ("When to rush back to hospital", "warning_signs"),
        ("Warning signs:", "warning_signs"),
        ("Red flags", "warning_signs"),
        ("Next visits", "follow_up"),
        ("Next appointment:", "follow_up"),
        ("Home care tips", "advice"),
        ("Care at home", "advice"),
        ("Diagnosis", "diagnosis"),
    ],
)
def test_heading_in_other_words(line, key):
    assert heading_key(line) == (key, "")


@pytest.mark.parametrize(
    "line",
    [
        "Continue previous medications for hypothyroidism as before.",
        "Stop smoking",
        "Review after 1 week",
        "Medicines to continue at home for the next 2 weeks and then review",
        "Take all medicines on time",
        "Do not stop medicines on your own.",
        "  Home medicines",  # indented: not a heading
        "- Warning signs",  # a bullet: not a heading
    ],
)
def test_sentences_are_not_headings(line):
    assert heading_key(line) is None


def test_advice_sub_headings_in_other_words():
    sec = split_sections("Home care tips\n  Food:\n    - Less salt\n  Exercise:\n    - Walk daily\n")
    assert [ln.text.strip() for ln in sec.advice["diet"]] == ["- Less salt"]
    assert [ln.text.strip() for ln in sec.advice["activity"]] == ["- Walk daily"]


DOC = """TEST HOSPITAL - DISCHARGE SUMMARY
Patient : Test Person        Age/Sex : 60 Y / F
Diagnosis:
1. Type 2 diabetes mellitus
Medicines to continue at home
(1) Tab. Metformin 500 mg twice daily after meals for 3 months
Stop these medicines
(2) STOP Tab. Glimepiride 1 mg - sugar went low
When to come back to hospital
- Sugar below 70 mg/dL
Next visits
- Medicine OPD on 22-Jul-26
"""


def test_plan_from_other_wordings_needs_no_line_model():
    res = process("TEST-LOOSE", DOC)
    plan = res.plan
    assert [m.generic for m in plan.medicines] == ["metformin"]
    assert [s.generic for s in plan.stops] == ["glimepiride"]
    assert plan.warning_signs == ["Sugar below 70 mg/dL"]
    assert [f.date for f in plan.follow_ups] == ["2026-07-22"]
    assert "model_found_lines" not in [f.code for f in plan.flags]
