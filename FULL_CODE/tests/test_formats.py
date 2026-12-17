"""Wordings from unfamiliar formats (found by the ML phase B variant check). Synthetic lines."""

import pytest

from caresetu.pipeline import process


def med(line: str):
    text = "DISCHARGE MEDICATIONS:\n" + line + "\n\nFOLLOW UP:\n- Medicine OPD on 2026-04-10\n"
    return process("FORMAT-TEST", text).plan.medicines[0]


@pytest.mark.parametrize(
    "words,days",
    [
        ("for five days", 5),
        ("for one week", 7),
        ("for two weeks", 14),
        ("for six months", 180),
        ("for one month", 30),
        ("for twelve months", 360),
        ("for ten days", 10),
        ("for a week", 7),
        ("for a month", 30),
    ],
)
def test_durations_written_in_words(words, days):
    m = med(f"1. Tab. Cefuroxime 500 mg BD after food {words}")
    assert (m.duration_type, m.duration_days) == ("days", days)


@pytest.mark.parametrize(
    "line,code",
    [
        ("1. Tab. Pan 40 once  a day  before breakfast x 5/7", "OD"),
        ("1. Tab. Dolo 650 mg three  times a day  after food x 5 days", "TDS"),
        ("1. Tab. Paracetamol 650  mg  only when  needed  for  fever", "SOS"),
    ],
)
def test_extra_spaces_do_not_hide_the_frequency(line, code):
    assert med(line).frequency_code == code


def test_extra_spaces_keep_the_dose():
    m = med("1. Tab.  Metformin   500  mg  BD  x  1/12")
    assert (m.dose_value, m.dose_unit, m.frequency_code, m.duration_days) == ("500", "mg", "BD", 30)


@pytest.mark.parametrize("line", ["- Medicine OPD on 01/06/2026.", "Review in Medicine OPD on 2026-06-01."])
def test_a_full_stop_after_a_follow_up_date(line):
    from caresetu.advice import parse_follow_up

    assert [f.date for f in parse_follow_up(line)] == ["2026-06-01"]


@pytest.mark.parametrize("words", ["for life", "for the rest of your life", "for the rest of his life"])
def test_for_life_is_lifelong(words):
    assert med(f"1. Tab. Amlodipine 5 mg OD {words}").duration_type == "lifelong"


def plan(text: str):
    return process("FORMAT-TEST", text)


def test_two_medicines_on_one_line_are_split_and_still_reviewed():
    """v2.14: split at the ',' (each part has its own drug and amount); before, only an alarm."""
    r = plan(
        "DISCHARGE MEDICATIONS:\n"
        "1. Tab. Thyronorm 50 mcg OD lifelong, Tab. Ferrous sulphate 200 mg OD x 3 months\n"
        "\nFOLLOW UP:\n- Medicine OPD on 2026-04-10\n"
    )
    by = {m.generic: m for m in r.plan.medicines}
    assert by["levothyroxine"].duration_type == "lifelong"
    assert by["ferrous sulphate + folic acid"].duration_days == 90
    assert "several_medicines_split" in [f.code for f in r.flags]  # the plan stays locked for review


def test_two_medicines_joined_by_and_still_raise_an_alarm():
    r = plan(
        "DISCHARGE MEDICATIONS:\n"
        "1. Tab. Thyronorm 50 mcg OD lifelong and Tab. Ferrous sulphate 200 mg OD x 3 months\n"
        "\nFOLLOW UP:\n- Medicine OPD on 2026-04-10\n"
    )
    assert "several_medicines_on_one_line" in [a["type"] for a in r.accounting["alarms"]]


def test_combination_drug_is_one_medicine_not_an_alarm():
    r = plan(
        "DISCHARGE MEDICATIONS:\n1. Tab. Shelcal 500 mg BD x 6/12\n2. Tab. Augmentin 625 mg BD x 5/7\n"
        "\nFOLLOW UP:\n- Medicine OPD on 2026-04-10\n"
    )
    assert not r.accounting["alarms"]


TABLE = """DISCHARGE MEDICATIONS:
| Drug              | How often | Dose   | Days |
|-------------------|-----------|--------|------|
| Tab. Pantoprazole | OD        | 40 mg  | 7    |
| Tab. Ondansetron  | SOS       | 4 mg   | 3    |

FOLLOW UP:
- Medicine OPD on 2026-04-10
"""


def test_table_columns_are_read_by_their_header_names():
    meds = {m.generic: m for m in plan(TABLE).plan.medicines}
    p, o = meds["pantoprazole"], meds["ondansetron"]
    assert (p.dose_value, p.dose_unit, p.frequency_code, p.duration_days) == ("40", "mg", "OD", 7)
    assert (o.dose_value, o.dose_unit, o.frequency_code, o.is_sos) == ("4", "mg", "SOS", True)


def test_unknown_table_header_raises_an_alarm_instead_of_guessing():
    text = TABLE.replace("How often", "Xyzzy    ")
    r = plan(text)
    assert any(a["type"] == "unknown_table_column" for a in r.accounting["alarms"])


@pytest.mark.parametrize(
    "line,reason",
    [
        (
            "STOP Tab. Brufen 400 mg - painkiller makes heart failure worse",
            "painkiller makes heart failure worse",
        ),
        (
            "STOP Tab. Brufen 400 mg: painkiller makes heart failure worse",
            "painkiller makes heart failure worse",
        ),
        (
            "STOP Tab. Brufen 400 mg (painkiller makes heart failure worse)",
            "painkiller makes heart failure worse",
        ),
    ],
)
def test_stop_reason_after_a_dash_or_colon(line, reason):
    r = plan(
        "DISCHARGE MEDICATIONS:\n1. Tab. Pan 40 OD x 5/7\n" + line + "\n\nFOLLOW UP:\n- OPD on 2026-04-10\n"
    )
    assert [(s.generic, s.reason) for s in r.plan.stops] == [("ibuprofen", reason)]


def test_follow_up_with_for_purpose_after_the_date():
    from caresetu.advice import parse_follow_up

    f = parse_follow_up("- Chest OPD on 05.08.2026 for COPD review")[0]
    assert (f.date, f.with_whom, f.purpose) == ("2026-08-05", "Chest OPD", "COPD review")


def test_advice_lines_without_a_sub_heading_are_kept():
    r = plan(
        "DISCHARGE MEDICATIONS:\n1. Tab. Pan 40 OD x 5/7\n\nADVICE:\n- Weigh yourself every morning\n"
        "Diet:\n- Low salt\n\nFOLLOW UP:\n- OPD on 2026-04-10\n"
    )
    assert r.plan.other_advice == ["Weigh yourself every morning"]
    assert r.plan.diet == ["Low salt"]
