"""Safety rules (audit 2026-12-16).

A 'do not' line never becomes a medicine to take; a taper is never cut to its first step; any other
negation word left in a medicine line locks the plan for review.

Every summary here is synthetic; the wordings are general patterns, not copied answer-key values.
"""

import pytest

from app import views
from caresetu.pipeline import process


def run(*lines: str):
    text = (
        "CHANDRAPURI DISTRICT HOSPITAL\nDISCHARGE MEDICATIONS:\n"
        + "\n".join(lines)
        + "\n\nFOLLOW UP:\n- Medicine OPD on 2026-04-10\n"
    )
    return process("SAFETY-TEST", text)


def taken(r) -> set[str]:
    return {m.generic for m in r.plan.medicines}


def json_names(r) -> str:
    return " ".join(m["name"].lower() for m in r.line["care_plan"]["medicines"])


def medicines_part(r) -> str:
    t = r.line["plain_text_en"]
    return t.split("YOUR MEDICINES", 1)[1].split("\n\n", 1)[0]


def alarm_types(r) -> set[str]:
    return {a["type"] for a in r.accounting["alarms"]}


def flag_codes(r) -> set[str]:
    return {f.code for f in r.flags}


KEEP = "1. Tab. Atorvastatin 20 mg HS x 30 days"


# ---------------------------------------------------------------- 1. clear stop verbs at the start


@pytest.mark.parametrize(
    "line",
    [
        "2. Do not take Tab. Glycomet 500 mg any more (not required post delivery)",
        "2. Don't take Tab. Glycomet 500 mg",
        "2. do not give T. Glycomet 500 mg",
        "2. DO NOT TAKE TAB. GLYCOMET 500 MG",
        "2. Discontinue Tab. Glycomet 500 mg",
        "2. Discontinued: Tab. Glycomet 500 mg",
        "2. Stop taking Tab. Glycomet 500 mg",
        "- No more Tab. Glycomet 500 mg",
        "• Not to be taken: Tab. Glycomet 500 mg",
    ],
)
def test_leading_stop_verb_is_a_stop_never_a_medicine(line):
    r = run(KEEP, line)
    assert "metformin" not in taken(r)
    assert "metformin" not in json_names(r) and "glycomet" not in json_names(r)
    assert [s.generic for s in r.plan.stops] == ["metformin"]
    assert "Metformin" not in medicines_part(r)
    assert "atorvastatin" in taken(r)  # the other line is untouched


def test_stop_reason_kept_from_do_not_line():
    r = run(KEEP, "2. Do not take Tab. Glycomet 500 mg any more (not required post delivery)")
    assert r.plan.stops[0].reason == "not required post delivery"


# ------------------------------------------------- 2. drug negated after its name, or hold / avoid


@pytest.mark.parametrize(
    "line",
    [
        "2. Tab. Azithromycin 500 mg - completed, do not give",
        "2. Tab. Azithromycin 500 mg OD - discontinued",
        "2. Tab. Azithromycin 500 mg (stopped)",
        "2. Tab. Azithromycin 500 mg: stop",
        "2. Hold Tab. Azithromycin 500 mg",
        "2. Withhold Tab. Azithromycin 500 mg",
        "2. Omit Tab. Azithromycin 500 mg",
        "2. Avoid Tab. Azithromycin",
        "2. Tab. Azithromycin 500 mg - do not take",
    ],
)
def test_negated_line_is_kept_off_the_list_and_locks_the_plan(line):
    r = run(KEEP, line)
    assert "azithromycin" not in taken(r)
    assert "azithromycin" not in json_names(r)
    assert "negated_medicine_line" in alarm_types(r)
    assert "negated_medicine" in flag_codes(r)
    assert views.review_items(r)  # the fridge sheet stays locked until a human ticks it
    assert "Azithromycin" not in medicines_part(r)
    assert "Do not take Azithromycin" in r.line["plain_text_en"]  # the patient still sees the warning


def test_negated_line_in_a_table_row():
    r = run(
        "| No | Medicine | Dose | Route | Frequency | Duration | Instructions |",
        "| 1 | Tab. Atorvastatin | 20 mg | PO | HS | 30 days | |",
        "| 2 | Tab. Azithromycin | 500 mg | PO | OD | 3 days | completed, do not give |",
    )
    assert "azithromycin" not in taken(r)
    assert "negated_medicine_line" in alarm_types(r)


def test_leading_stop_verb_in_a_table_row():
    r = run(
        "| No | Medicine | Dose | Route | Frequency | Duration | Instructions |",
        "| 1 | Tab. Atorvastatin | 20 mg | PO | HS | 30 days | |",
        "| 2 | Do not take Tab. Glycomet | 500 mg | PO | BD | - | |",
    )
    assert "metformin" not in taken(r)
    assert [s.generic for s in r.plan.stops] == ["metformin"]


# ------------------------------------------------------------------------- 3. safety net for other negations


@pytest.mark.parametrize(
    "line",
    [
        "2. Tab. Metformin 500 mg BD x 30 days (hold if vomiting)",
        "2. Tab. Telma 40 mg OD x 30 days, stop if dizzy",
        "2. Tab. Lasix 40 mg OD x 7 days, do not continue after the swelling settles",
    ],
)
def test_other_negation_keeps_the_medicine_but_locks_the_plan(line):
    r = run(KEEP, line)
    assert len(taken(r)) == 2  # nothing dropped
    assert "meaning_check" in flag_codes(r)
    assert "negation_in_medicine_line" in alarm_types(r)
    assert views.review_items(r)


@pytest.mark.parametrize(
    "line",
    [
        "2. Tab. Metronidazole 400 mg TDS after food x 5 days (avoid alcohol)",
        "2. Tab. Metronidazole 400 mg 1-1-1 after food x 5 days (no alcohol during course)",
        "2. Cap. Tramadol 50 mg SOS for severe pain (not more than 2 doses in 24 h)",
        "2. Tab. Prednisolone 30 mg OD x 5 days, then 20 mg OD x 5 days, then 10 mg OD x 5 days, then stop",
    ],
)
def test_harmless_wording_raises_nothing(line):
    r = run(KEEP, line)
    assert len(taken(r)) == 2
    assert not ({"meaning_check", "negated_medicine", "taper_unclear"} & flag_codes(r))
    assert not alarm_types(r)


# ------------------------------------------------------------------------------------------------- 4. tapers


def test_reduce_by_rule_is_worked_out_into_every_step():
    r = run(
        KEEP,
        "2. Tab. Prednisolone 40 mg OD after breakfast for 3 days, "
        "then reduce by 10 mg every 3 days until stopped",
    )
    m = next(x for x in r.plan.medicines if x.generic == "prednisolone")
    assert [(s.dose_value, s.duration_days) for s in m.taper] == [("40", 3), ("30", 3), ("20", 3), ("10", 3)]
    assert m.taper_ends_stop and m.duration_days == 12
    assert "taper_unclear" not in flag_codes(r)
    text = r.line["plain_text_en"]
    for dose in ("40 mg", "30 mg", "20 mg", "10 mg"):
        assert dose in text


def test_reduce_by_weekly_rule():
    r = run(KEEP, "2. Tab. Prednisolone 20 mg OD x 1 week, then decrease by 5 mg every week till stopped")
    m = next(x for x in r.plan.medicines if x.generic == "prednisolone")
    assert [(s.dose_value, s.duration_days) for s in m.taper] == [("20", 7), ("15", 7), ("10", 7), ("5", 7)]


@pytest.mark.parametrize(
    "line",
    [
        "2. Tab. Prednisolone 40 mg OD for 3 days, then taper slowly",
        "2. Tab. Prednisolone 40 mg OD for 3 days, then reduce gradually as advised",
        "2. Tab. Prednisolone 40 mg OD for 3 days, then reduce by 15 mg every 3 days until stopped",
        "2. Tab. Prednisolone 40 mg OD for 3 days, then tail off over 2 weeks",
    ],
)
def test_unreadable_taper_flags_the_whole_medicine_and_never_shows_only_step_one(line):
    r = run(KEEP, line)
    m = next(x for x in r.plan.medicines if x.generic == "prednisolone")
    assert "taper_unclear" in flag_codes(r)
    assert views.review_items(r)
    assert m.duration_days is None  # '3 days' is the first step only, never the whole course
    block = medicines_part(r).split("Prednisolone", 1)[1]
    assert "for 3 days" not in block.split("\n2.")[0]
    assert "dose-reduction plan" in block


# ---- case and bullet robustness (found by the ML phase B variant check)


@pytest.mark.parametrize(
    "line",
    [
        "- ROTACAP TIOTROPIUM 18 MCG 1 CAP 1-0-0 LIFELONG",
        "- rotacap tiotropium 18 mcg 1 cap 1-0-0 lifelong",
    ],
)
def test_unit_case_does_not_change_the_dose(line):
    m = run(line).plan.medicines[0]
    assert (m.dose_value, m.dose_unit) == ("18", "mcg")


@pytest.mark.parametrize(
    "code,want", [("bd", "BD"), ("od", "OD"), ("tds", "TDS"), ("hs", "HS"), ("Bd", "BD")]
)
def test_lower_case_frequency_codes_are_read(code, want):
    m = run(f"1. Tab. Metformin 500 mg {code} after food x 1/12").plan.medicines[0]
    assert m.frequency_code == want


def test_upper_case_line_is_read_like_the_original():
    a = run("1. Tab. Metformin 500 mg BD after food x 1/12").plan.medicines[0]
    b = run("1. TAB. METFORMIN 500 MG BD AFTER FOOD X 1/12").plan.medicines[0]
    assert (a.dose_value, a.dose_unit, a.frequency_code, a.duration_days) == (
        b.dose_value,
        b.dose_unit,
        b.frequency_code,
        b.duration_days,
    )


@pytest.mark.parametrize("bullet", ["(13)", "(2)", "13)", "a)", "(a)", "iv."])
def test_stop_after_any_bullet_is_a_stop(bullet):
    r = run(f"{bullet} STOP Tab. Diclofenac 50 mg (not safe with heart disease)")
    assert not r.plan.medicines
    assert [s.generic for s in r.plan.stops] == ["diclofenac"]
