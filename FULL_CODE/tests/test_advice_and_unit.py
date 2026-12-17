"""Two technical fixes (v2.23):
1. an advice line under the medicines heading ('Drink plenty of water') is moved, as written, to the advice
   list and flagged; anything that could be a medicine (even misspelt) still raises the alarm;
2. a bare-number dose ('T Pan 45') whose number is not a usual strength of the drug gets a review flag.
Hand-written summaries only (the demo summary plus added lines), never pack summaries."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import views
from caresetu import fields
from caresetu.find_meds import looks_like_advice
from caresetu.pipeline import process

DEMO = (Path(__file__).resolve().parents[1] / "docs" / "demo_new_summary.txt").read_text(encoding="utf-8")
LAST_MED = "T Shelcal 500 1-0-1 x 6 mo\n"


def _with(extra: str):
    assert LAST_MED in DEMO
    return process("T", DEMO.replace(LAST_MED, LAST_MED + extra + "\n"))


def _codes(res) -> list[str]:
    return [f.code for f in res.flags]


def _alarms(res) -> list[str]:
    return [a["type"] for a in res.accounting["alarms"]]


def _meds(res) -> list[tuple]:
    meds = res.plan.medicines
    return [(m.generic, m.dose_value, m.dose_unit, m.frequency_code, m.duration_days) for m in meds]


BASE = process("T", DEMO)


@pytest.mark.parametrize(
    "line",
    [
        "Drink plenty of water",
        "Do not lift heavy weights for 6 weeks",
        "Avoid alcohol and smoking",
        "Stop smoking completely now",
    ],
)
def test_advice_line_is_moved_as_written_and_flagged(line):
    res = _with(line)
    assert res.plan.other_advice[-1] == line  # word for word
    assert _codes(res).count("advice_in_medicine_list") == 1
    assert "unknown_medicine" not in _codes(res)
    assert _alarms(res) == _alarms(BASE)  # the line is accounted for: no new alarm
    assert _meds(res) == _meds(BASE)  # no medicine added, dropped or changed
    # the English plan says it once more, in plain words like every advice line ('Avoid' -> 'Keep away from')
    advice_en = res.line["plain_text_en"].split("OTHER ADVICE")[1].split("\n\n")[0]
    base_en = BASE.line["plain_text_en"].split("OTHER ADVICE")[1].split("\n\n")[0]
    assert advice_en.count("\n- ") == base_en.count("\n- ") + 1
    flag = next(f for f in res.flags if f.code == "advice_in_medicine_list")
    assert line in flag.message


def test_moved_advice_is_on_the_sheet():
    res = _with("Drink plenty of water")
    advice = views.sheet_model(res, "en")["advice"]
    assert any("Drink plenty of water" in x for _title, items in advice for x in items)


@pytest.mark.parametrize(
    "line",
    [
        "Tab Metfromin 500 mg BD x 30 days",  # misspelt medicine with dose and frequency
        "Metfromin twice a day",  # misspelt, frequency only
        "Continue Metfromin as before please",  # misspelt, nothing else of a medicine
        "Walk daily for 20 minutes",  # 'daily' is a frequency word: kept for a human
        "Plenty fluids",  # too short to judge
        "Tab Unknownol for the pain",  # a tablet word
        "Stop all antibiotics after course",  # a medicine word
        "Sugar free syrup at night",  # a medicine word
        "Keep the wound clean and dry",  # 'clean' is close to the drug name 'clexane': a human checks
    ],
)
def test_anything_like_a_medicine_still_raises_the_alarm(line):
    res = _with(line)
    assert "advice_in_medicine_list" not in _codes(res)
    assert line not in res.plan.other_advice
    assert set(_alarms(res)) - set(_alarms(BASE))  # a new alarm for a human
    assert _meds(res) == _meds(BASE)


@pytest.mark.parametrize(
    "text, advice",
    [
        ("Drink plenty of water", True),
        ("Eat small frequent meals", True),
        ("Aspirin after food", False),  # a drug name
        ("Pantoprazol before breakfast", False),  # close to a drug name
        ("Take 2 tablets", False),
        ("One spoon twice a day", False),
        ("1-0-1 after food", False),
        ("Only if needed for pain", False),
        ("Rest well", False),  # under 3 words
    ],
)
def test_looks_like_advice(text, advice):
    assert looks_like_advice(text) is advice


def test_advice_like_line_in_a_stop_block_stays_a_stop_line():
    stop_block = "Medicines to be stopped:\nT Aspirin 75\nDrink plenty of water\n"
    text = DEMO.replace("Stop: T Aspirin 75\n", "").replace("Red flags:", stop_block + "Red flags:")
    res = process("T", text)
    assert [s.generic for s in res.plan.stops] == ["aspirin"]  # the block is read as a stop block
    assert "advice_in_medicine_list" not in _codes(res)
    assert "Drink plenty of water" not in res.plan.other_advice


# ------------------------------------------------------------------------------------- unit not written


def test_bare_number_not_a_known_strength_is_flagged_and_kept():
    res = process("T", DEMO.replace("T Pan 40", "T Pan 45"))
    pan = next(m for m in res.plan.medicines if m.generic == "pantoprazole")
    assert (pan.dose_value, pan.dose_unit) == ("45", "mg")  # the number as written, unit as before
    flags = [f for f in res.flags if f.code == "unit_not_written"]
    assert len(flags) == 1 and flags[0].medicine == "pantoprazole" and "'45'" in flags[0].message


def test_bare_number_that_is_a_known_strength_is_not_flagged():
    assert "unit_not_written" not in _codes(BASE)  # 'T Pan 40', 'T Shelcal 500', 'T Cefuroxime 500'


def test_a_written_unit_is_never_flagged():
    res = process("T", DEMO.replace("T Pan 40", "T Pan 45 mg"))
    assert "unit_not_written" not in _codes(res)


@pytest.mark.parametrize(
    "generic, number, known",
    [("pantoprazole", "40", True), ("pantoprazole", "45", False), ("pantoprazole", "40.0", True)],
)
def test_is_known_strength(generic, number, known):
    assert fields.is_known_strength(generic, number) is known


def test_unknown_drug_has_no_known_strength():
    assert fields.is_known_strength("no such drug", "40") is False
