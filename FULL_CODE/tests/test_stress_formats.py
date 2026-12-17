"""Hand-written summaries in formats unlike the pack (tests/fixtures/stress/), plus the rules added for #3
(several medicines in one sentence) and #5 (a terse 'F/u <clinic> <date>' line)."""

import json
from pathlib import Path

import pytest

from caresetu.advice import parse_follow_up
from caresetu.care_plan import display_name, stop_entry
from caresetu.find_meds import split_medicines
from caresetu.models import Medicine, StopItem
from caresetu.pipeline import process

DIR = Path(__file__).parent / "fixtures" / "stress"
EXPECTED = json.loads((DIR / "expected.json").read_text(encoding="utf-8"))
FIELDS = ("dose_value", "dose_unit", "frequency_code", "duration_type", "duration_days")


@pytest.fixture(autouse=True)
def no_machine_translation(monkeypatch, tmp_path):
    """The rules only: the offline translator is switched off."""
    from caresetu import mt_hi

    monkeypatch.setenv("CARESETU_MT_DIR", str(tmp_path))
    mt_hi._engine.cache_clear()
    yield
    monkeypatch.undo()
    mt_hi._engine.cache_clear()


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_stress_summary_is_read_fully_and_still_locked_for_review(name):
    exp = EXPECTED[name]
    res = process(name, (DIR / name).read_text(encoding="utf-8"))
    got = {m.generic: [getattr(m, f) for f in FIELDS] for m in res.plan.medicines}
    assert got == {g: v for g, v in exp["meds"].items() if v is not None}
    assert sorted(s.generic for s in res.plan.stops) == sorted(exp["stops"])
    assert sorted(f.date for f in res.plan.follow_ups) == sorted(exp["dates"])
    # an unfamiliar format is always shown to a reviewer before the sheet unlocks
    assert [f.code for f in res.flags] + [a["type"] for a in res.accounting.get("alarms", [])]


# ---- #3: several medicines in one sentence


def test_line_with_two_medicines_is_split_at_the_comma():
    line = (
        "Plan: Tab. Thyronorm 50 mcg OD empty stomach lifelong, "
        "Tab. Ferrous sulphate 200 mg OD after lunch x 3 months."
    )
    assert split_medicines(line) == [
        "Plan: Tab. Thyronorm 50 mcg OD empty stomach lifelong",
        "Tab. Ferrous sulphate 200 mg OD after lunch x 3 months",
    ]
    assert split_medicines("Tab. Ecosprin 75 mg OD; Tab. Atorva 40 mg HS") == [
        "Tab. Ecosprin 75 mg OD",
        "Tab. Atorva 40 mg HS",
    ]


@pytest.mark.parametrize(
    "line",
    [
        "Tab. Ecosprin 75 mg and Tab. Atorva 40 mg",  # not split at 'and': stays whole, with its alarm
        "Tab Pan 40 mg OD before food, keep apart from iron 100 mg",  # the second name is an instruction
        "Tab. Metformin 500 mg BD after food x 1 month",  # one medicine
        "Tab. Calcium 500 mg + Vitamin D3 1000 IU OD",  # one combination tablet
    ],
)
def test_line_is_not_split_when_unsure(line):
    assert split_medicines(line) is None


def test_split_line_gives_each_medicine_its_own_duration_and_a_review_flag():
    text = (DIR / "3_one_line_many.txt").read_text(encoding="utf-8")
    res = process("t", text)
    by = {m.generic: m for m in res.plan.medicines}
    assert by["levothyroxine"].duration_type == "lifelong"  # not the iron tablet's 3 months
    assert by["ferrous sulphate + folic acid"].duration_days == 90
    assert "several_medicines_split" in [f.code for f in res.flags]
    assert not res.accounting["alarms"]


# ---- the patient never reads an ingredient the doctor did not write


def test_one_part_of_a_combination_is_shown_as_written():
    m = Medicine(generic="ferrous sulphate + folic acid", name_as_written="Tab. Ferrous sulphate")
    assert display_name(m) == "Ferrous Sulphate"
    both = Medicine(
        generic="ferrous sulphate + folic acid", name_as_written="Tab. Ferrous sulphate + Folic acid"
    )
    assert display_name(both) == "Ferrous Sulphate + Folic Acid"
    brand = Medicine(
        generic="calcium carbonate + vitamin d3", name_as_written="Tab. Shelcal", brand="Shelcal"
    )
    assert display_name(brand).startswith("Calcium Carbonate + Vitamin D3")
    assert stop_entry(StopItem("ferrous sulphate + folic acid", "Tab. Ferrous sulphate 200 mg")).startswith(
        "Ferrous Sulphate"
    )


@pytest.mark.parametrize(
    ("generic", "written"),
    [
        (
            "ferrous sulphate + folic acid",
            "Tab. Iron + Folic acid (IFA)",
        ),  # 'iron' is not spelled as in the list
        ("ferrous sulphate + folic acid", "Tab. IFA (Iron 60 mg + Folic acid 500 mcg)"),
        ("calcium carbonate + vitamin d3", "Tab. Calcium + Vitamin D3"),
        ("amoxicillin + clavulanic acid", "Tab. Amoxicillin-Clavulanate"),
        ("amoxicillin + clavulanic acid", "Tab. Amoxycillin + Clavulanic acid"),
    ],
)
def test_a_written_combination_keeps_its_full_name(generic, written):
    """Pack wordings: a part must never be dropped because the reference spells another part differently."""
    assert display_name(Medicine(generic=generic, name_as_written=written)).lower() == generic


def test_no_folic_acid_in_any_text_when_the_summary_has_none():
    res = process("t", (DIR / "3_one_line_many.txt").read_text(encoding="utf-8"))
    assert "folic" not in json.dumps(res.line, ensure_ascii=False).lower()


# ---- #5: 'F/u <clinic> <date>'


@pytest.mark.parametrize(
    ("line", "who", "why"),
    [
        ("F/u Obs OPD 12.06.2026", "Obs OPD", "Follow-up"),
        ("Review Medicine OPD 01/06/2026", "Medicine OPD", "Review"),
        ("Review in Medicine OPD on 01/06/2026.", "Medicine OPD", "Review"),  # the older form is unchanged
    ],
)
def test_terse_follow_up_line(line, who, why):
    (fu,) = parse_follow_up(line)
    assert (fu.with_whom, fu.purpose) == (who, why)


def test_terse_follow_up_in_a_summary_without_a_follow_up_heading():
    res = process("t", (DIR / "5_terse_shorthand.txt").read_text(encoding="utf-8"))
    assert [(f.date, f.with_whom) for f in res.plan.follow_ups] == [("2026-06-12", "Obs OPD")]
    assert not res.accounting["alarms"]  # the line is no longer an 'unknown medicine'
