"""Formats the pack never uses (found by running the engine on 6,000 rewritten summaries): Markdown headings,
a heading on the same line as the drug, extra spaces inside a drug name, a short unknown heading inside the
medicines block. A medicine must never be dropped, invented or moved between 'take' and 'stop' silently."""

from __future__ import annotations

import pytest

from caresetu import mt_hi
from caresetu.pipeline import process

HEAD = "CITY HOSPITAL\nName : A B   Age/Sex : 50 Y / M\nDOA : 01/04/2026   DOD : 05/04/2026\n"
TAIL = (
    "Advice:\n  Diet: Less salt\nReturn to emergency immediately if: chest pain\n"
    "Follow-up: Review on 12/04/2026\n"
)


@pytest.fixture(autouse=True)
def _no_translator(monkeypatch):
    monkeypatch.setattr(mt_hi, "translate", lambda lines: {})


def run(body: str):
    res = process("T", HEAD + body + TAIL)
    meds = [m.generic for m in res.plan.medicines]
    stops = [s.generic for s in res.plan.stops]
    alarms = [a["type"] for a in res.accounting["alarms"]]
    return meds, stops, alarms


def test_extra_spaces_inside_a_drug_name_still_find_it():
    meds, _, _ = run(
        "Discharge medications:\n1. Tab. Met  XL 50 mg OD x lifelong\n"
        "2. Tab. Isosorbide  dinitrate 5 mg SOS\n"
    )
    assert meds == ["metoprolol succinate", "isosorbide dinitrate"]


def test_markdown_stop_heading_makes_a_stop_not_a_medicine():
    meds, stops, _ = run(
        "Discharge medications:\n1. Tab. Metformin 500 mg BD x lifelong\n"
        "## Medicines to discontinue\n- Tab. Glimepiride 1 mg\n"
    )
    assert meds == ["metformin"] and stops == ["glimepiride"]


def test_stop_heading_on_the_same_line_as_the_drug():
    meds, stops, _ = run(
        "Discharge medications:\n1. Tab. Metformin 500 mg BD x lifelong\n"
        "medicines to be stopped Tab. Glimepiride 1 mg\n"
    )
    assert meds == ["metformin"] and stops == ["glimepiride"]


def test_unknown_heading_ends_the_medicine_block():
    body = (
        "Discharge medications:\n1. Tab. Metformin 500 mg BD x lifelong\nCLINICAL HISTORY:\n"
        "Admitted with fever, treated and now well.\n## Labs\nHb 12 g/dl\n"
    )
    meds, _, alarms = run(body)
    assert meds == ["metformin"]
    assert "unknown_medicine_line" not in alarms  # the story lines are no longer read as medicines


def test_a_drug_with_a_dose_left_off_every_list_raises_an_alarm():
    body = "Discharge medications:\n1. Tab. Metformin 500 mg BD x lifelong\nNOTES:\nTab. Glimepiride 1 mg\n"
    meds, stops, alarms = run(body)
    assert "glimepiride" not in meds + stops
    assert "medicine_not_on_plan" in alarms  # never silent


def test_time_group_words_do_not_end_the_medicine_block():
    body = (
        "Discharge medications:\nMORNING:\n1. Tab. Metformin 500 mg OD x lifelong\nNIGHT:\n"
        "2. Tab. Atorvastatin 20 mg HS x lifelong\n"
    )
    meds, _, _ = run(body)
    assert meds == ["metformin", "atorvastatin"]


def test_take_and_stop_and_twice_raise_alarms():
    meds, stops, alarms = run(
        "Discharge medications:\n1. Tab. Aspirin 75 mg OD x lifelong\n2. Tab. Aspirin 75 mg OD x lifelong\n"
        "Medicines to be stopped:\n- Tab. Aspirin 75 mg\n"
    )
    assert "medicine_listed_twice" in alarms and "medicine_to_take_and_to_stop" in alarms


@pytest.mark.parametrize(
    "heading",
    ["## Prescription", "  ## Discharge medications", "**Discharge medications**", "discharge medications"],
)
def test_markdown_or_same_line_medicine_heading_never_crashes(heading):
    sep = " " if heading == "discharge medications" else "\n"
    res = process("T", HEAD + heading + sep + "Tab. Metformin 500 mg BD x lifelong\n" + TAIL)
    assert res.error is None
    assert [m.generic for m in res.plan.medicines] == ["metformin"]
    assert res.plan.template


def test_a_medicine_with_no_frequency_and_no_duration_raises_an_alarm():
    """The stop heading was deleted: 'Tab. Glimepiride 1 mg' alone looks like a medicine to take."""
    meds, _, alarms = run(
        "Discharge medications:\n1. Tab. Metformin 500 mg BD x lifelong\n  - Tab. Glimepiride 1 mg\n"
    )
    assert "glimepiride" in meds
    assert "medicine_without_how_often_or_how_long" in alarms


def test_extra_spaces_are_not_shown_in_the_medicine_name():
    res = process("T", HEAD + "Discharge medications:\n1. Tab. Seloken  XL 25 mg OD x lifelong\n" + TAIL)
    assert "  " not in res.line["care_plan"]["medicines"][0]["name"]


def test_common_heading_wordings_need_no_model():
    body = (
        "FINAL IMPRESSION:\n1. Type 2 diabetes mellitus\nSummary of stay:\nTreated and stable.\n"
        "LABS\nHb 12 g/dl\nMedication list:\n1. Tab. Metformin 500 mg BD x lifelong\n"
        "**Lifestyle**\n  ## Nutrition\n  - Less salt\n  EXERCISE:\n  - Walk daily\n  ALSO:\n  - No smoking\n"
        "## When to come back\n- Chest pain\nREVISIT:\n- Review on 12/04/2026\n"
    )
    res = process("T", HEAD + body)
    assert not [f for f in res.flags if f.code == "model_found_lines"]
    cp = res.line["care_plan"]
    assert cp["warning_signs"] == ["Chest pain"]  # the lab line is not a warning sign
    assert (
        cp["diet"] == ["Less salt"]
        and cp["activity"] == ["Walk daily"]
        and cp["other_advice"] == ["No smoking"]
    )
    assert [f["date"] for f in cp["follow_ups"]] == ["2026-04-12"]


def test_same_line_warning_and_follow_up_headings():
    body = (
        "Discharge medications:\n1. Tab. Metformin 500 mg BD x lifelong\n"
        "return to emergency immediately if High grade fever with chills\n"
        "follow-up Review with reports - Medicine OPD on 02/05/2026\n"
    )
    cp = process("T", HEAD + body).line["care_plan"]
    assert cp["warning_signs"] == ["High grade fever with chills"]
    assert [f["date"] for f in cp["follow_ups"]] == ["2026-05-02"]


def test_extra_spaces_do_not_cost_the_hindi_translation():
    spaced = process(
        "T", HEAD + "Diagnosis:\n1. Type 2 diabetes  mellitus\n" + TAIL.replace("Less salt", "Less  salt")
    )
    plain = process("T", HEAD + "Diagnosis:\n1. Type 2 diabetes mellitus\n" + TAIL)
    assert spaced.line["translation"] == plain.line["translation"]
