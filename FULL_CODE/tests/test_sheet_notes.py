"""Fridge-sheet notes: taper step days, product strength as written, tests not ready at discharge."""

from __future__ import annotations

import re

import pytest

from caresetu import fields, sheet_notes
from caresetu.models import Medicine
from caresetu.pipeline import process


def _med(line: str) -> Medicine:
    plan = process("T", f"Rx on discharge:\n1. {line}\n").plan
    assert len(plan.medicines) == 1
    return plan.medicines[0]


def _nums(s: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?", s)


def test_taper_steps_list_line_keeps_each_steps_days_and_stop():
    m = _med("Tab. Prednisolone 40 mg OD x 5 days, then 30 mg OD x 3 days, then 20 mg OD x 3 days, then stop")
    en = sheet_notes.taper_steps_en(m)
    assert en == "How to step down: 40 mg for 5 days → 30 mg for 3 days → 20 mg for 3 days → then stop."
    hi = sheet_notes.taper_steps_hi(m)
    assert "40 mg 5 दिन" in hi and "फिर बंद करें" in hi
    assert sorted(_nums(en)) == sorted(_nums(hi))


def test_taper_without_written_stop_does_not_add_stop():
    m = _med("Tab. Prednisolone 30 mg OD x 5 days, then 20 mg OD x 5 days")
    assert "stop" not in sheet_notes.taper_steps_en(m)


def test_table_taper_reads_stop_from_then_rows():
    row = {
        "medicine": "Tab. Prednisolone",
        "dose": "40 mg",
        "route": "PO",
        "frequency": "OD (1-0-0)",
        "duration": "5 days",
        "instructions": "after breakfast",
    }
    then = [
        {"medicine": "then", "dose": "30 mg", "frequency": "OD", "duration": "3 days", "instructions": ""},
        {
            "medicine": "then",
            "dose": "10 mg",
            "frequency": "OD",
            "duration": "3 days",
            "instructions": "then stop",
        },
    ]
    p = fields.parse_table_row(row, "prednisolone", then)
    assert p.taper_ends_stop and [s.duration_days for s in p.taper] == [5, 3, 3]
    assert "then stop" not in p.extra


def test_no_taper_no_note():
    assert sheet_notes.taper_steps_en(_med("Tab. Pan 40 OD x 5/7")) is None


@pytest.mark.parametrize(
    "line,label",
    [
        ("Inh. Salbutamol (100 mcg) 2 puffs SOS for wheeze (max 8 puffs/day)", "100 mcg"),
        ("Inh. Budesonide + Formoterol (6/400 mcg) 1 puff 1-0-1 lifelong", "6/400 mcg"),
        ("Tab. Sacubitril + Valsartan (24/26 mg) 50 mg BD lifelong", "24/26 mg"),
        ("E/D Timolol 0.5% 1 drop 1-0-1 lifelong (BE)", "0.5%"),
        (
            "Tab. IFA (Iron 60 mg + Folic acid 500 mcg) 1 tab OD after dinner x 6/12",
            "Iron 60 mg + Folic acid 500 mcg",
        ),
        ("Inh. Budamate 200 2 puffs BD lifelong", "Budamate 200"),
    ],
)
def test_strength_label_is_copied_from_the_line(line, label):
    m = _med(line)
    assert sheet_notes.strength_label(m) == label
    assert all(n in line for n in _nums(sheet_notes.strength_hi(m)))


@pytest.mark.parametrize(
    "line",
    [
        "Inh. Asthalin 2 puffs SOS for wheeze (max 8 puffs/day)",  # not written: never from reference
        "Rotacap Tiotropium 18 mcg 1 cap OD lifelong",  # already shown in the dose
        "Tab. Metformin 500 mg BD after food lifelong",
    ],
)
def test_no_strength_label_when_not_written_or_already_in_dose(line):
    assert sheet_notes.strength_label(_med(line)) is None


def test_pending_results_found_and_stated_as_fact_only():
    lines = [
        "* Hb 12.3 g/dl; LFT: within normal limits; HPE: awaited",
        "Ix: TLC 18,900/cumm, Culture report: pending",
    ]
    assert sheet_notes.find_pending(lines) == ["HPE", "Culture"]
    assert sheet_notes.find_pending(["HPE: sent", "Hb 12 g/dl"]) == []
    en = sheet_notes.pending_en("HPE")
    assert "not ready" in en and "biopsy" in en and "visit" not in en.lower()
    assert "HPE" in sheet_notes.pending_hi("HPE")


def test_pending_result_raises_a_review_flag():
    text = "Investigations:\n  * Hb 12 g/dl; HPE: awaited\nRx on discharge:\n1. T. Pan 40 OD x 5/7\n"
    res = process("T", text)
    assert res.plan.pending_results == ["HPE"]
    assert any(f.code == "pending_result" for f in res.flags)
