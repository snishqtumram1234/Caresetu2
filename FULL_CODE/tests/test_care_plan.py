"""care_plan.py: one test per dose-string shape, each also checked with the official scorer helpers."""

from __future__ import annotations

import pytest

from caresetu import care_plan as cp
from caresetu.config import EVALUATE_PY
from caresetu.models import FollowUp, Medicine, StopItem, TaperStep


@pytest.fixture(scope="module")
def ev():
    if not EVALUATE_PY.exists():
        pytest.skip("official evaluate.py not present")
    from caresetu.selfcheck import scorer

    return scorer()


def _truth(alts, half=None, extra=()):
    """half = the tablet strength for a half-tablet prescription (key lists it as a requires_half option)."""
    options = [{"values": alts, "requires_half": False}]
    if half:
        options.append({"values": [half], "requires_half": True})
    return {
        "dose_alternatives": options,
        "extra_instructions_as_written": list(extra),
    }


def _check(ev, m: Medicine, alts, half=None, extra=()):
    e = cp.medicine_entry(m)
    assert ev.dose_ok(_truth(alts, half, extra), [e["dose"]], [e["name"]]), e
    return e


def test_plain_mg(ev):
    m = Medicine(
        "metformin",
        "Tab. Glycomet",
        brand="Glycomet",
        dose_form="tablet",
        dose_value="500",
        dose_unit="mg",
        frequency_code="BD",
        slot_pattern="1-0-1",
        timing="after_food",
        duration_type="days",
        duration_days=30,
        duration_as_written="x 1 month",
    )
    e = _check(ev, m, [["500", "mg"]])
    assert e["name"] == "Metformin (Glycomet)"
    assert e["dose"] == "500 mg"
    assert e["frequency"] == "BD (1-0-1)" and ev.freq_class(e["frequency"]) == 2
    assert e["duration"] == "1 month" and ev.dur_parse(e["duration"]) == ("days", [30])
    assert e["timing"] == "after food"
    assert "1 tablet (500 mg)" in e["how_to_take_plain"]


def test_half_tablet(ev):
    m = Medicine(
        "spironolactone",
        "Tab. Aldactone",
        brand="Aldactone",
        dose_form="tablet",
        dose_value="12.5",
        dose_unit="mg",
        strength="25 mg",
        dose_quantity="½ tablet",
        frequency_code="OD",
        duration_type="lifelong",
    )
    e = _check(ev, m, [["12.5", "mg"]], half=["25", "mg"])
    assert e["dose"] == "½ tablet of 25 mg (12.5 mg)"
    assert ev.dur_parse(e["duration"])[0] == "lifelong"


def test_split_insulin(ev):
    m = Medicine(
        "insulin regular",
        "Inj. Actrapid",
        dose_form="injection",
        dose_value="12-0-6",
        dose_unit="units",
        slot_doses=["12", "0", "6"],
        frequency_code="BD",
        duration_type="till_review",
    )
    e = _check(ev, m, [["12", "units"], ["6", "units"]])
    assert e["dose"] == "12 units before breakfast, 6 units before dinner"
    assert ev.dur_parse(e["duration"])[0] == "till_review"


def test_taper(ev):
    steps = [TaperStep(v, "mg", "OD", 5) for v in ("30", "20", "10")]
    m = Medicine(
        "prednisolone",
        "Tab. Prednisolone",
        dose_form="tablet",
        frequency_code="OD",
        taper=steps,
        duration_type="days",
        duration_days=15,
        duration_as_written="x 5 days each",
    )
    e = _check(ev, m, [["30", "mg"], ["20", "mg"], ["10", "mg"]])
    assert e["dose"] == "30 mg, then 20 mg, then 10 mg"
    assert e["duration"] == "15 days"
    assert e["how_to_take_plain"].endswith("Then stop.")


def test_puffs_sos_with_max(ev):
    m = Medicine(
        "salbutamol",
        "Inh. Salbutamol",
        dose_form="inhaler",
        dose_value="2",
        dose_unit="puffs",
        frequency_code="SOS",
        is_sos=True,
        duration_type="none",
        sos_indication_as_written="for breathlessness",
        max_per_day="max 8 puffs/day",
    )
    e = _check(ev, m, [["2", "puffs"]], extra=["max 8 puffs/day"])
    assert e["dose"] == "2 puffs"
    assert e["duration"] is None
    assert ev.freq_class(e["frequency"]) == "SOS"
    assert "max" not in e["dose"]  # the daily maximum lives in how_to_take_plain only
    assert "max 8 puffs/day" in e["how_to_take_plain"]


def test_drops(ev):
    m = Medicine(
        "timolol",
        "Timolol eye drops",
        dose_form="eye drops",
        dose_value="1",
        dose_unit="drops",
        frequency_code="BD",
        duration_type="lifelong",
    )
    e = _check(ev, m, [["1", "drops"]])
    assert e["dose"] == "1 drop"
    assert e["how_to_take_plain"].startswith("Put 1 drop")


def test_ointment_has_no_number():
    m = Medicine(
        "mupirocin",
        "Oint. Mupirocin",
        dose_form="ointment",
        frequency_code="BD",
        duration_type="days",
        duration_days=7,
    )
    e = cp.medicine_entry(m)
    assert e["dose"] is None
    assert e["duration"] == "7 days"


def test_weekly(ev):
    m = Medicine(
        "cholecalciferol",
        "Sachet D3",
        dose_form="sachet",
        dose_value="60000",
        dose_unit="IU",
        frequency_code="WEEKLY",
        duration_type="days",
        duration_days=56,
        duration_as_written="x 8 wks",
    )
    e = _check(ev, m, [["60000", "IU"]])
    assert e["frequency"] == "once weekly" and ev.freq_class(e["frequency"]) == "WEEKLY"
    assert e["duration"] == "8 weeks"


def test_brand_equal_to_generic_not_repeated():
    m = Medicine(
        "paracetamol",
        "Tab. Paracetamol",
        brand="Paracetamol",
        dose_value="650",
        dose_unit="mg",
        frequency_code="TDS",
    )
    assert cp.display_name(m) == "Paracetamol"


def test_title_generic_combination():
    assert cp.title_generic("calcium carbonate + vitamin d3") == "Calcium Carbonate + Vitamin D3"


def test_stop_entry_has_strength_and_no_second_drug():
    s = StopItem("aspirin", "Tab. Ecosprin", strength="75 mg")
    assert cp.stop_entry(s) == "Aspirin (Ecosprin) 75 mg"
    assert cp.stop_entry(StopItem("aspirin", "Tab. Aspirin")) == "Aspirin"


def test_follow_up_entry_keeps_iso_date():
    f = FollowUp(
        "2026-06-05", "05/06/2026", with_whom="Cardiology OPD", purpose="review", tests_to_bring=["ECG"]
    )
    assert cp.follow_up_entry(f) == {
        "date": "2026-06-05",
        "with_whom": "Cardiology OPD",
        "purpose": "review",
        "tests_to_bring": ["ECG"],
    }


@pytest.mark.parametrize(
    "days,written,expected",
    [
        (5, "x 5/7", "5 days"),
        (14, "x 2/52", "2 weeks"),
        (90, "x 3 months", "3 months"),
        (7, "x 1 week", "1 week"),
        (10, "for 10 days", "10 days"),
    ],
)
def test_duration_units(days, written, expected):
    m = Medicine("x", "x", duration_type="days", duration_days=days, duration_as_written=written)
    assert cp.duration_string(m) == expected
