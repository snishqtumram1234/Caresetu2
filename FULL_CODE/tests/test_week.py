"""Phase C: the 7-day timetable must not add days to a short course and must show every taper dose.

Synthetic summary, written for these tests.
"""

from app import views
from caresetu.pipeline import process

TEXT = """CHANDRAPURI DISTRICT HOSPITAL
DISCHARGE MEDICATIONS:
1. Tab. Azithromycin 500 mg OD x 3/7
2. Tab. Atorvastatin 20 mg HS lifelong
3. Tab. Prednisolone 40 mg OD after breakfast for 2 days, then reduce by 10 mg every 2 days until stopped
4. Tab. Paracetamol 650 mg SOS for fever

FOLLOW UP:
- Medicine OPD on 2026-04-10
"""


def rows():
    wk = views.week_model(process("T", TEXT), "en")
    return {r.name.split()[0]: r for r in wk["daily"]}, wk


def test_short_course_gets_boxes_only_for_its_days():
    r = rows()[0]["Azithromycin"]
    assert r.day_marks == ["", "", "", "done", "done", "done", "done"]


def test_lifelong_medicine_gets_seven_days():
    assert rows()[0]["Atorvastatin"].day_marks == [""] * 7


def test_taper_shows_the_dose_of_each_day_and_then_finished():
    r = rows()[0]["Prednisolone"]
    assert r.day_marks == ["40 mg", "40 mg", "30 mg", "30 mg", "20 mg", "20 mg", "10 mg"]


def test_sos_medicine_is_not_in_the_daily_grid():
    daily, wk = rows()
    assert "Paracetamol" not in daily and wk["sos"]


def test_unclear_taper_gets_no_boxes():
    text = TEXT.replace(
        "for 2 days, then reduce by 10 mg every 2 days until stopped", "x 5/7 then taper slowly"
    )
    wk = views.week_model(process("T", text), "en")
    r = next(r for r in wk["daily"] if r.name.startswith("Prednisolone"))
    assert r.unclear and r.day_marks == ["unclear"] * 7
