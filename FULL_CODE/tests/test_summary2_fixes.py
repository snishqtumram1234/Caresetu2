"""Fixes found with a hand-written orthopaedic summary (v2.10).

All text here is synthetic, written for these tests.
"""

import pytest

from caresetu import writer_en, writer_hi
from caresetu.advice import parse_follow_up
from caresetu.fields import frequency
from caresetu.find_meds import _last_bracket
from caresetu.models import Plan, StopItem
from caresetu.pipeline import process
from caresetu.sections import split_sections


@pytest.fixture(autouse=True)
def no_machine_translation(monkeypatch, tmp_path):
    """These tests check the rules; the offline translator is switched off so they never depend on it."""
    from caresetu import mt_hi

    monkeypatch.setenv("CARESETU_MT_DIR", str(tmp_path))
    mt_hi._engine.cache_clear()
    yield
    monkeypatch.undo()
    mt_hi._engine.cache_clear()


# ------------------------------------------------------------------------------------------ follow-ups
@pytest.mark.parametrize(
    ("line", "who", "why", "tests"),
    [
        (
            "- Physiotherapy OPD from 10th November 2026, daily for 2 weeks",
            "Physiotherapy OPD",
            "daily for 2 weeks",
            [],
        ),
        ("- Medicine OPD on 06 Dec 2026 with fresh TSH report", "Medicine OPD", None, ["fresh TSH report"]),
        (
            "- Ortho OPD on 18/11/2026 (Wednesday) for stitch removal - bring X-ray films",
            "Ortho OPD",
            "stitch removal",
            ["X-ray films"],
        ),
    ],
)
def test_follow_up_who_why_and_what_to_bring(line, who, why, tests):
    (f,) = parse_follow_up(line)
    assert (f.with_whom, f.purpose, f.tests_to_bring) == (who, why, tests)


# ------------------------------------------------------------------------------------------ sections
def test_advice_sub_headings_with_no_advice_heading():
    sec = split_sections(
        "Medicines stopped:\n- Tab. Amlong 5 mg - stopped\n\nWound care:\n- Keep it dry\n"
        "Exercise:\n- Walk daily\nDiet:\n- More protein\n- Drink water\n\nWarning signs:\n- Fever\n"
    )
    assert [ln.text for ln in sec.get("stop")] == ["- Tab. Amlong 5 mg - stopped"]
    assert {k: len(v) for k, v in sec.advice.items()} == {"wound": 1, "activity": 1, "diet": 2}
    assert "advice" in sec.headings


def test_operation_notes_is_a_heading():
    sec = split_sections("Operation notes:\nKnee replaced.\n")
    assert [ln.text for ln in sec.get("procedure")] == ["Knee replaced."]


# ------------------------------------------------------------------------------------------ stops
@pytest.mark.parametrize(
    ("line", "inside"),
    [
        ("STOP Inj. Insulin Regular (Human) (not required post delivery)", "not required post delivery"),
        ("STOP Tab. X 5 mg (not suitable in weak heart (low EF))", "not suitable in weak heart (low EF)"),
        ("STOP Tab. X (Human) and more", None),
    ],
)
def test_reason_is_the_closing_bracket(line, inside):
    assert _last_bracket(line) == inside


def test_stop_reason_after_the_word_stopped():
    text = "Discharge medicines:\n1) Tab. Telma 40 mg once daily lifelong\nMedicines stopped:\n"
    text += "- Tab. Amlong 5 mg - stopped, BP is controlled with Telma alone\n"
    (stop,) = process("T-STOP", text).plan.stops
    assert stop.generic == "amlodipine" and stop.reason == "BP is controlled with Telma alone"


def test_switched_to_has_hindi():
    s = StopItem(
        generic="clopidogrel",
        name_as_written="Tab. Clopilet",
        strength="75 mg",
        reason="switched to Ticagrelor",
    )
    missing: list = []
    out = " ".join(writer_hi.stop_hi(s, set(), missing))
    assert "इसकी जगह अब Ticagrelor दी गई है" in out and missing == []


def test_unknown_stop_reason_is_reported_not_hidden():
    s = StopItem(
        generic="amlodipine", name_as_written="Tab. Amlong", strength="5 mg", reason="BP fine on other pill"
    )
    missing: list = []
    writer_hi.stop_hi(s, set(), missing)
    assert missing == ["BP fine on other pill"]


# ------------------------------------------------------------------------------------------ medicine wording
@pytest.mark.parametrize(
    ("text", "code", "slots"),
    [
        ("once in the morning, to continue", "OD", "1-0-0"),
        ("on empty stomach early morning, lifelong", "OD", "1-0-0"),
        ("once at night", "OD", "0-0-1"),
    ],
)
def test_one_time_of_day_is_once_a_day(text, code, slots):
    assert frequency(text)[:2] == (code, slots)


def _med(line: str):
    (m,) = process("T-MED", f"Discharge medicines:\n1) {line}\n").plan.medicines
    return m


def test_only_if_vomiting_is_sos_with_its_reason():
    m = _med("Tab. Emeset 4 mg only if vomiting, maximum 2 tablets in a day")
    assert m.is_sos and m.sos_indication_as_written == "if vomiting"
    assert m.max_per_day == "maximum 2 tablets in a day"


def test_only_if_needed_is_unchanged():
    m = _med("Tab. Dolo 650 mg only if needed")
    assert m.is_sos and m.sos_indication_as_written is None


SUMMARY = """SHREE TEST HOSPITAL, NASHIK
Name: Test Person   Age: 70 years   Sex: Female
Discharge Medicines:
1) Inj. Clexane 40 mg under the skin once a day at 8 pm for 10 days
2) Tab. Emeset 4 mg only if vomiting, maximum 2 tablets in a day
3) Inh. Salbutamol (100 mcg) 2 puffs SOS for wheeze
For any emergency contact 0253-2224455 (24 hours) or come to Casualty.
"""


def test_clock_time_limit_reason_hospital_and_phone_reach_both_sheets():
    res = process("T-SHEET", SUMMARY)
    en, hi = res.line["plain_text_en"], res.line["translation"]["text"]
    assert "once a day, at 8 pm, for 10 days" in en and "रात 8 बजे" in hi
    assert "Take 1 tablet (4 mg) only if vomiting." in en and "सिर्फ़ उल्टी होने पर" in hi
    assert "Do not take more than 2 tablets in a day." in en and "दिन भर में 2 गोली से ज़्यादा न लें" in hi
    assert "सिर्फ़ सांस में सीटी जैसी आवाज़ आने पर" in hi  # the SOS reason is never dropped from the Hindi
    assert en.startswith("MY CARE PLAN - Shree Test Hospital, Nashik")
    assert "Emergency phone: 0253-2224455." in en and "इमरजेंसी फ़ोन: 0253-2224455" in hi
    assert writer_hi.fallbacks(res.plan) == []


@pytest.mark.parametrize(
    ("line", "phones"),
    [
        ("In case of emergency call 108 or come to Casualty.", ["108"]),
        ("For any emergency contact 0253-2224455 (24 hours) or come to Casualty.", ["0253-2224455"]),
        ("In case of emergency contact Casualty, Test District Hospital (24x7).", []),
        ("For any emergency report to the Casualty of Test Hospital (open 24 hours).", []),
    ],
)
def test_emergency_phones(line, phones):
    assert writer_en.emergency_phones(Plan(summary_id="x", emergency_line=line)) == phones
