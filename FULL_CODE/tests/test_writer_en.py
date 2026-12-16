"""writer_en: layout rules that keep the text scorer-safe."""

from __future__ import annotations

from caresetu import writer_en
from caresetu.models import FollowUp, Medicine, Plan, StopItem


def _plan(**kw) -> Plan:
    p = Plan(
        summary_id="X", dod="2026-05-29", emergency_line="Contact Casualty, Sample District Hospital (24x7)."
    )
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def test_daily_max_is_on_its_own_line():
    m = Medicine(
        "paracetamol",
        "Tab. Paracetamol",
        dose_form="tablet",
        dose_value="650",
        dose_unit="mg",
        frequency_code="SOS",
        is_sos=True,
        duration_type="none",
        max_per_day="max 4 doses/day",
    )
    text = writer_en.write_en(_plan(medicines=[m]))
    lines = text.splitlines()
    i = next(n for n, line in enumerate(lines) if line.startswith("1. Paracetamol"))
    assert lines[i] == "1. Paracetamol 650 mg"
    assert "4" not in lines[i] and "4" not in lines[i + 1]
    assert lines[i + 2].strip() == "- Do not take more than 4 doses in a day."


def test_stop_of_a_continuing_medicine_puts_old_strength_before_name():
    m = Medicine("aspirin", "Tab. Aspirin", dose_value="75", dose_unit="mg", frequency_code="OD")
    s = StopItem("aspirin", "Tab. Aspirin", strength="150 mg")
    text = writer_en.write_en(_plan(medicines=[m], stops=[s]))
    stop = next(line for line in text.splitlines() if line.startswith("- STOP"))
    assert stop.index("150 mg") < stop.index("Aspirin")


def test_follow_up_has_iso_date_and_words():
    f = FollowUp("2026-06-05", "05/06/2026", with_whom="Cardiology OPD", purpose="Review with reports")
    text = writer_en.write_en(_plan(follow_ups=[f]))
    assert "2026-06-05 (Friday, 5 June 2026)" in text


def test_hospital_name_from_emergency_line():
    assert writer_en.hospital_name(_plan()) == "Sample District Hospital"


def test_max_line_keeps_source_numbers():
    assert writer_en.max_line("max 8 puffs/day") == "Do not take more than 8 puffs in a day."
    assert writer_en.max_line("(not more than 3 in 24 h)").startswith("Daily limit:")
