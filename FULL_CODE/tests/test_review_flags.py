"""Three cases that must never be silent (A, B, C): each is shown and flagged for the reviewer."""

from fastapi.testclient import TestClient

from app import main
from caresetu.pipeline import process

HEAD = (
    "DISCHARGE SUMMARY\nDate of admission: 01/03/2026  Date of discharge: 05/03/2026\n\n"
    "DISCHARGE MEDICATIONS:\n"
)
ONE_MED = "1. Tab. Amlodipine 5 mg OD lifelong\n"


def run(meds: str, follow_up: str):
    return process("T", HEAD + meds + "\nFOLLOW UP:\n" + follow_up)


def codes(r) -> list[str]:
    return [f.code for f in r.flags]


# A: a follow-up line with no readable date is kept as written and flagged


def test_undated_follow_up_is_shown_in_english_and_flagged():
    r = run(ONE_MED, "- Review after 2 weeks in Cardiology OPD\n- Bring all reports\n")
    assert codes(r).count("follow_up_no_date") == 2
    en = r.line["plain_text_en"]
    visits = en[en.index("YOUR NEXT HOSPITAL VISITS") :]
    assert "after 2 weeks in Cardiology" in visits
    assert "Bring all reports" in visits


def test_undated_follow_up_is_kept_in_hindi_plan():
    r = run(ONE_MED, "- Dressing change every 3rd day at nearest PHC\n")
    hi = r.line["translation"]["text"]
    line = "Dressing change every 3rd day at nearest PHC"
    machine = {k.rstrip("."): v for k, v in r.plan.machine_hi.items()}
    assert line in hi or machine.get(line, "\0") in hi  # kept in English, or its checked machine Hindi
    assert "follow_up_no_date" in codes(r)


def test_dates_that_cannot_be_read_are_flagged_not_dropped():
    for line in ("- Medicine OPD on 19/03", "- Medicine OPD next Monday", "- Medicine OPD on 31/02/2026"):
        r = run(ONE_MED, line + "\n")
        assert r.plan.follow_ups == [], line
        assert "follow_up_no_date" in codes(r), line
        assert "Medicine OPD" in r.line["plain_text_en"].split("YOUR NEXT HOSPITAL VISITS")[1], line


def test_dated_follow_up_gets_no_new_flag():
    r = run(ONE_MED, "- Medicine OPD on 19/03/2026\n")
    assert [f.date for f in r.plan.follow_ups] == ["2026-03-19"]
    assert r.plan.follow_up_notes == []
    assert "follow_up_no_date" not in codes(r)


def test_undated_follow_up_does_not_enter_structured_follow_ups():
    # the scorer's follow_ups field holds dates only; an undated line must not invent one
    r = run(ONE_MED, "- Review after 2 weeks\n")
    assert r.line["care_plan"]["follow_ups"] == []


# B: the same medicine twice


def test_same_medicine_twice_is_flagged_and_both_lines_kept():
    meds = "1. Tab. Pantoprazole 40 mg OD x 7 days\n2. Tab. Pantoprazole 40 mg OD x 7 days\n"
    r = run(meds, "- Medicine OPD on 19/03/2026\n")
    assert codes(r).count("same_medicine_twice") == 1
    assert "Pantoprazole" in next(f.message for f in r.flags if f.code == "same_medicine_twice")
    assert len(r.line["care_plan"]["medicines"]) == 2  # nothing is dropped or merged: the reviewer decides


def test_two_different_medicines_are_not_flagged():
    meds = "1. Tab. Pantoprazole 40 mg OD x 7 days\n2. Tab. Amlodipine 5 mg OD lifelong\n"
    assert "same_medicine_twice" not in codes(run(meds, "- Medicine OPD on 19/03/2026\n"))


# C: a visit dated before discharge


def test_visit_before_discharge_is_flagged():
    r = run(ONE_MED, "- Medicine OPD on 19/02/2026\n")
    assert [f.date for f in r.plan.follow_ups] == ["2026-02-19"]  # kept as written, not changed
    assert "follow_up_before_discharge" in codes(r)


def test_visit_on_or_after_discharge_is_not_flagged():
    for d in ("05/03/2026", "06/03/2026"):
        assert "follow_up_before_discharge" not in codes(run(ONE_MED, f"- Medicine OPD on {d}\n")), d


# the flags lock the fridge sheet until ticked, like every other flag


def test_new_flag_is_shown_on_the_review_page():
    text = HEAD + ONE_MED + "\nFOLLOW UP:\n- Review after 2 weeks\n"
    c = TestClient(main.app)
    page = c.post("/paste", data={"text": text})
    assert "Review after 2 weeks" in page.text and "no date that could be read" in page.text
