"""Phase B: the line model and how the pipeline uses it.

The model only finds lines when a section heading is unknown; the rules still read every value, and a plan
built with the model's help is always flagged for a human. Summaries here are synthetic.
"""

import pytest

from app import views
from caresetu import config, linemodel
from caresetu.pipeline import process

pytestmark = pytest.mark.skipif(linemodel.get_model() is None, reason="model file not built")

UNKNOWN_HEADINGS = """CHANDRAPURI DISTRICT HOSPITAL
Name: Test Patient    Age/Sex: 58/F
DIAGNOSIS: Type 2 diabetes mellitus
HOSPITAL COURSE:
Treated with Inj. Ceftriaxone 1 g IV BD and Inj. Pantoprazole 40 mg IV OD.
Medicines to take at home
1. Tab. Metformin 500 mg BD after food x 1/12
2. Tab. Atorvastatin 20 mg HS x 1/12
3. Tab. Paracetamol 650 mg SOS for fever
STOP Tab. Glimepiride 2 mg (low sugars)
When to come back
- Fever above 101 F
- Sugar below 70 mg/dL
Next visit
- Medicine OPD on 12/04/2026 with FBS report
"""


def test_features_are_deterministic_and_hide_numbers_and_drug_names():
    lines = ["1. Tab. Metformin 500 mg BD after food x 1/12", "Medicines to take at home"]
    a, b = linemodel.line_features(lines), linemodel.line_features(lines)
    assert a == b
    assert "w:zdrug" in a[0] and "w:metformin" not in a[0]
    words = [f for f in a[0] if f.startswith(("w:", "bi:"))]
    assert not any(ch.isdigit() and ch != "0" for f in words for ch in f)


def test_tiny_training_set_is_learnt():
    docs = [
        [("Rx:", "HEADING"), ("1. Tab. Metformin 500 mg BD", "MED"), ("Course: stable", "NARRATIVE")],
        [("Rx:", "HEADING"), ("1. Tab. Atorvastatin 20 mg HS", "MED"), ("Course: improved", "NARRATIVE")],
    ] * 10
    model = linemodel.train(docs, min_df=1, epochs=30)
    got = [lab for lab, _ in model.predict(["Rx:", "1. Tab. Pantoprazole 40 mg OD", "Course: better"])]
    assert got == ["HEADING", "MED", "NARRATIVE"]


def test_unknown_headings_still_give_the_medicines_with_their_doses():
    r = process("T", UNKNOWN_HEADINGS)
    meds = {m.generic: m for m in r.plan.medicines}
    assert set(meds) == {"metformin", "atorvastatin", "paracetamol"}
    assert meds["metformin"].dose_value == "500" and meds["metformin"].frequency_code == "BD"
    assert [s.generic for s in r.plan.stops] == ["glimepiride"]
    assert [f["date"] for f in r.line["care_plan"]["follow_ups"]] == ["2026-04-12"]
    assert any("Fever above 101" in w for w in r.plan.warning_signs)


def test_hospital_course_drugs_never_become_medicines_through_the_model():
    r = process("T", UNKNOWN_HEADINGS)
    assert not {"ceftriaxone", "pantoprazole"} & {m.generic for m in r.plan.medicines}


def test_a_plan_built_with_the_model_is_always_flagged_and_locked():
    r = process("T", UNKNOWN_HEADINGS)
    assert any(f.code == "model_found_lines" for f in r.plan.flags)
    items = views.review_items(r)
    assert any("line model" in it.text.lower() for it in items)


def test_known_headings_do_not_use_the_model():
    known = UNKNOWN_HEADINGS.replace("Medicines to take at home", "DISCHARGE MEDICATIONS:")
    known = known.replace("When to come back", "REVIEW SOS IF:").replace("Next visit", "FOLLOW UP:")
    r = process("T", known)
    assert not any(f.code == "model_found_lines" for f in r.plan.flags)
    assert {m.generic for m in r.plan.medicines} == {"metformin", "atorvastatin", "paracetamol"}


def test_a_stop_word_line_is_a_stop_whatever_the_model_says():
    text = UNKNOWN_HEADINGS.replace("STOP Tab. Glimepiride 2 mg (low sugars)", "Stop: T Glimepiride 2")
    r = process("T", text)
    assert [s.generic for s in r.plan.stops] == ["glimepiride"]
    assert "glimepiride" not in {m.generic for m in r.plan.medicines}


@pytest.mark.skipif(not config.SUMMARIES_JSONL.exists(), reason="official pack not present")
def test_the_model_file_holds_no_patient_or_doctor_name_words():
    import json

    import numpy as np

    names = json.loads(str(np.load(linemodel.MODEL_PATH)["vocab"]))
    tokens = {t for f in names if ":" in f for t in f.split(":", 1)[1].split("_")}
    people = linemodel.person_name_tokens(config.load_summaries().values())
    assert people and not tokens & people
