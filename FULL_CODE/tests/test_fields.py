"""fields.py: one test per notation family (pattern snippets)."""

import pytest

from caresetu import fields
from caresetu.fields import dose, duration, frequency, parse_list_line, parse_table_row, timing


@pytest.mark.parametrize(
    "main,generic,expect",
    [
        ("500 mg PO BD", "metformin", ("500", "mg", None, None)),
        ("40 OD x 5/7", "pantoprazole", ("40", "mg", None, None)),  # brand number hides the unit
        ("50 OD empty stomach", "levothyroxine", ("50", "mcg", None, None)),
        ("60,000 IU once weekly", "cholecalciferol", ("60000", "IU", None, None)),
        ("1 tab PO OD after dinner", "ferrous sulphate + folic acid", ("1", "tablets", None, None)),
        (
            "3 tabs OD empty stomach",
            "isoniazid + rifampicin + pyrazinamide + ethambutol",
            ("3", "tablets", None, None),
        ),
        ("2 puffs SOS for wheeze", "salbutamol", ("2", "puffs", None, None)),
        ("1 drop BD lifelong", "timolol", ("1", "drops", None, None)),
        ("15 mL 0-0-1 HS x 2 weeks", "lactulose", ("15", "ml", None, None)),
        ("18 mcg 1 cap OD lifelong", "tiotropium", ("18", "mcg", None, None)),
        ("25 mg ½ tab PO OD lifelong", "spironolactone", ("12.5", "mg", "25 mg", "½ tablet")),
        ("6.25 mg half tablet twice daily", "carvedilol", ("3.125", "mg", "6.25 mg", "½ tablet")),
    ],
)
def test_dose_families(main: str, generic: str, expect: tuple) -> None:
    d = dose(main, generic)
    assert (d.value, d.unit, d.strength, d.quantity) == expect


def test_half_tablet_strength_from_table_name_cell() -> None:
    d = dose("½ tab", "carvedilol", name_part="Tab. Carvedilol 6.25 mg")
    assert (d.value, d.unit, d.strength, d.quantity) == ("3.125", "mg", "6.25 mg", "½ tablet")


@pytest.mark.parametrize(
    "main,slots",
    [
        ("12-0-6 units SC before breakfast & dinner", ["12", "0", "6"]),
        ("6-4-6 U SC ½ hr before meals", ["6", "4", "6"]),
        ("12 units before breakfast, 6 units before dinner SC", ["12", "0", "6"]),
    ],
)
def test_split_insulin(main: str, slots: list[str]) -> None:
    d = dose(main, "insulin premix 30/70")
    assert d.slots == slots and d.unit == "units" and d.value == "-".join(slots)


@pytest.mark.parametrize(
    "text,expect",
    [
        ("OD (1-0-0)", ("OD", "1-0-0", False)),
        ("BD (1-0-1)", ("BD", "1-0-1", False)),
        ("1-1-1 after food", ("TDS", "1-1-1", False)),
        ("½-0-½", ("BD", "½-0-½", False)),
        ("0-0-1 (HS)", ("HS", "0-0-1", False)),
        ("HS", ("HS", None, False)),
        ("TDS PC", ("TDS", None, False)),
        ("twice daily", ("BD", None, False)),
        ("three times daily", ("TDS", None, False)),
        ("once daily in the morning", ("OD", "1-0-0", False)),
        ("once daily at night after dinner", ("OD", "0-0-1", False)),
        ("once daily at bedtime", ("HS", None, False)),
        ("SOS for fever", ("SOS", None, True)),
        ("only if needed (SOS) for chest pain", ("SOS", None, True)),
        ("once weekly x 8 weeks", ("WEEKLY", None, False)),
        ("1/week x 8/52", ("WEEKLY", None, False)),
    ],
)
def test_frequency_families(text: str, expect: tuple) -> None:
    assert frequency(text) == expect


@pytest.mark.parametrize(
    "text,expect",
    [
        ("x 5/7", ("days", 5)),
        ("x 2/52", ("days", 14)),
        ("x 6/12", ("days", 180)),
        ("x 7 days", ("days", 7)),
        ("for 2 weeks", ("days", 14)),
        ("x 2 wks", ("days", 14)),
        ("6 months", ("days", 180)),
        ("x 1 yr", ("days", 365)),
        ("lifelong", ("lifelong", None)),
        ("life long", ("lifelong", None)),
        ("long term (lifelong)", ("lifelong", None)),
        ("to continue lifelong", ("lifelong", None)),
        ("till next review", ("till_review", None)),
        ("until the next visit", ("till_review", None)),
        ("Till review", ("till_review", None)),
    ],
)
def test_duration_families(text: str, expect: tuple) -> None:
    assert duration(text)[:2] == expect


@pytest.mark.parametrize(
    "text,code",
    [
        ("30 min before breakfast", "before_breakfast"),
        ("½ hr before breakfast", "before_breakfast"),
        ("½ hr before breakfast & dinner", "before_bf_dinner_30"),
        ("30 min before meals", "before_meals_30"),
        ("0-15 min before meals", "before_meals_15"),
        ("on empty stomach", "empty_stomach"),
        ("after dinner", "after_dinner"),
        ("after lunch", "after_lunch"),
        ("after breakfast", "after_breakfast"),
        ("with evening meal", "with_evening_meal"),
        ("at 10 PM", "at_10pm"),
        ("PC", "after_food"),
        ("after food", "after_food"),
    ],
)
def test_timing_families(text: str, code: str) -> None:
    assert timing(text)[0] == code


def test_sos_with_daily_max_and_indication() -> None:
    p = parse_list_line(" 650 mg PO SOS for fever (max 4 doses/day)", "paracetamol")
    assert (p.dose_value, p.frequency_code, p.duration_type) == ("650", "SOS", "none")
    assert p.sos_indication_as_written == "for fever" and p.max_per_day == "max 4 doses/day"


def test_inhaler_strength_label_and_extra_instructions() -> None:
    p = parse_list_line(
        " (6/200 mcg) 2 puffs BD lifelong (via spacer; rinse mouth after use)", "budesonide + formoterol"
    )
    assert (p.dose_value, p.dose_unit, p.strength) == ("2", "puffs", "6/200 mcg")
    assert p.extra == ["via spacer", "rinse mouth after use"]


@pytest.mark.parametrize(
    "rest",
    [
        " 30 mg 1-0-0 x 5 days, then 20 mg 1-0-0 x 5 days, then 10 mg 1-0-0 x 5 days,"
        " then stop (after breakfast)",
        " 30 mg OD x 5/7 then 20 mg OD x 5 days then 10 mg OD x 5/7 then stop (after breakfast)",
    ],
)
def test_taper_in_one_line(rest: str) -> None:
    p = parse_list_line(rest, "prednisolone")
    assert [(s.dose_value, s.duration_days) for s in p.taper] == [("30", 5), ("20", 5), ("10", 5)]
    assert (p.dose_value, p.duration_days, p.frequency_code, p.timing) == (None, 15, "OD", "after_breakfast")


def test_taper_table_rows() -> None:
    row = {
        "no": "1",
        "medicine": "Tab. Prednisolone",
        "dose": "40 mg",
        "route": "PO",
        "frequency": "OD (1-0-0)",
        "duration": "3 days",
        "instructions": "after breakfast",
    }
    then = [
        {
            "no": "",
            "medicine": "then",
            "dose": f"{d} mg",
            "route": "",
            "frequency": "OD",
            "duration": "3 days",
            "instructions": "",
        }
        for d in (30, 20, 10)
    ]
    p = parse_table_row(row, "prednisolone", then)
    assert [s.dose_value for s in p.taper] == ["40", "30", "20", "10"] and p.duration_days == 12


def test_table_sos_row() -> None:
    row = {
        "no": "7",
        "medicine": "Tab. Isosorbide Dinitrate",
        "dose": "5 mg",
        "route": "SL",
        "frequency": "SOS",
        "duration": "-",
        "instructions": "for chest pain; SL for chest pain, repeat q5min, max 3 tabs",
    }
    p = parse_table_row(row, "isosorbide dinitrate", [])
    assert (p.dose_value, p.frequency_code, p.duration_type, p.route) == ("5", "SOS", "none", "SL")
    assert p.sos_indication_as_written == "for chest pain"
    assert p.extra == ["SL for chest pain, repeat q5min, max 3 tabs"]


def test_slot_words_in_brackets() -> None:
    p = parse_list_line(
        " 500 mg twice daily (morning and afternoon) after food for 6 months",
        "calcium carbonate + vitamin d3",
    )
    assert (p.frequency_code, p.slot_pattern, p.extra) == ("BD", "1-1-0", [])


def test_fmt_num() -> None:
    assert [fields.fmt_num(x) for x in (12.5, 40.0, 3.125)] == ["12.5", "40", "3.125"]
