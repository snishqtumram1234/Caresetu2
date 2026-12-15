"""find_meds: line classification, first-named drug, brands, STOP, continue-previous (pattern snippets)."""

import pytest

from caresetu.find_meds import brand_written, build_stop, classify, name_as_written
from caresetu.normalize import normalize
from caresetu.pipeline import process
from caresetu.sections import split_sections


def kinds(text: str) -> list[tuple[str, str | None]]:
    return [(ml.kind, ml.generic) for ml in classify(split_sections(normalize(text)))]


@pytest.mark.parametrize(
    "line,generic",
    [
        ("1) T. Pan 40 OD 30 min before breakfast x 5/7", "pantoprazole"),
        ("- Tab. Crocin 500 mg 1-1-1 after food x 7 days", "paracetamol"),
        ("• Tab. Iron + Folic acid (IFA) 1 tab PO OD after dinner x 6/12", "ferrous sulphate + folic acid"),
        ("3. Tablet Metoprolol Succinate ER 25 mg once daily", "metoprolol succinate"),
        ("- Sachet Vitamin D3 (Cholecalciferol) 60,000 IU once a week x 8 weeks", "cholecalciferol"),
        ("2) T. Thyronorm 50 OD empty stomach lifelong (1 hr gap from calcium & iron)", "levothyroxine"),
        ("- Tab. Clopidogrel 75 mg (switched to Ticagrelor)", "clopidogrel"),
        ("1. Inj. Premixed Insulin 30/70 (Human Mixtard 30) 12-0-6 IU SC BD", "insulin premix 30/70"),
    ],
)
def test_first_named_drug_is_the_medicine(line: str, generic: str) -> None:
    assert kinds("Rx on discharge:\n" + line) == [("medicine", generic)]


def test_table_rows_header_border_and_taper_step() -> None:
    text = (
        "DISCHARGE MEDICATIONS:\n"
        "+----+------+\n"
        "| No | Medicine | Dose | Route | Frequency | Duration | Instructions |\n"
        "+----+------+\n"
        "| 1  | Tab. Prednisolone | 30 mg | PO | OD (1-0-0) | 5 days | after breakfast |\n"
        "|    |   then            | 20 mg |    | OD         | 5 days |  |\n"
        "| 2  | Tab. Storvas      | 40 mg | PO | HS (0-0-1) | Lifelong |  |\n"
        "+----+------+\n"
    )
    assert kinds(text) == [
        ("nonmed", None),
        ("nonmed", None),
        ("nonmed", None),
        ("medicine", "prednisolone"),
        ("taper_step", None),
        ("medicine", "atorvastatin"),
        ("nonmed", None),
    ]


@pytest.mark.parametrize(
    "block",
    [
        "ADV ON DISCHARGE -\n• Stop Tab. Aspirin 75 mg (antenatal aspirin - not needed after delivery)",
        "Rx on discharge:\nSTOP Tab. Ecosprin 75 mg (low-dose aspirin of pregnancy - stop after delivery)",
        "Medications at Discharge:\n- STOP Tab. Aspirin 75 mg (now on anticoagulant)",
        "PLEASE STOP:\n  - Tab. Aspirin 75 mg (low-dose aspirin of pregnancy - stop after delivery)",
        "MEDICINES TO BE STOPPED:\n  - Tab. Ecosprin 75 mg (since started on anticoagulant)",
    ],
)
def test_stop_lines_and_blocks(block: str) -> None:
    assert kinds(block) == [("stop", "aspirin")]


def test_stop_item_fields() -> None:
    ml = classify(split_sections("PLEASE STOP:\n  - Tab. Glimepiride 2 mg (now on insulin)"))[0]
    st = build_stop(ml)
    assert (st.generic, st.name_as_written, st.strength, st.reason) == (
        "glimepiride",
        "Tab. Glimepiride",
        "2 mg",
        "now on insulin",
    )


@pytest.mark.parametrize(
    "line",
    [
        "Continue previous medications for HTN as before.",
        "To continue other previous medicines for hypothyroidism and BPH as before (unchanged).",
    ],
)
def test_continue_previous(line: str) -> None:
    assert kinds("Rx on discharge:\n1) T. Pan 40 OD x 5/7\n" + line) == [
        ("medicine", "pantoprazole"),
        ("continue_previous", None),
    ]


@pytest.mark.parametrize(
    "text,name,brand",
    [
        ("T. Pan 40 OD", "T. Pan", "Pan"),
        ("Tab. Rabeprazole (Razo) 20 mg once daily", "Tab. Rabeprazole (Razo)", "Razo"),
        ("Tab. Iron + Folic acid (IFA) 1 tab PO OD", "Tab. Iron + Folic acid (IFA)", None),
        ("Inj. Insulin Regular (Human) 6-4-6 units", "Inj. Insulin Regular (Human)", None),
        (
            "Tab. Isoniazid + Rifampicin + Pyrazinamide + Ethambutol (4-FDC) (Forecox) 3 tablets OD",
            "Tab. Isoniazid + Rifampicin + Pyrazinamide + Ethambutol (4-FDC) (Forecox)",
            "Forecox",
        ),
        (
            "Inj. Premixed Insulin 30/70 (Human Mixtard 30) 12-0-6 IU",
            "Inj. Premixed Insulin 30/70 (Human Mixtard 30)",
            "Human Mixtard 30",
        ),
        ("Inh. Budesonide + Formoterol (6/200 mcg) 2 puffs BD", "Inh. Budesonide + Formoterol", None),
    ],
)
def test_name_and_brand_as_written(text: str, name: str, brand: str | None) -> None:
    from caresetu.find_meds import first_drug

    assert name_as_written(text) == name
    assert brand_written(text, first_drug(text).generic) == brand


def test_hospital_only_drug_never_a_medicine() -> None:
    res = process(
        "H2S-TEST", "Rx on discharge:\n1) Inj. Ceftriaxone 1 g IV BD x 3/7\n2) T. Pan 40 OD x 5/7\n"
    )
    assert [m.generic for m in res.plan.medicines] == ["pantoprazole"]
    assert any(a["type"] == "hospital_only_in_med_section" for a in res.accounting["alarms"])
    assert any(f.code == "hospital_only" for f in res.flags)


def test_accounting_labels_every_drug_mention() -> None:
    text = (
        "Course: Treated with Inj. Ceftriaxone 1 g IV BD and Tab. Azithromycin 500 mg OD.\n"
        "Rx on discharge:\n1) T. Thyronorm 50 OD (1 hr gap from calcium & iron)\n"
        "STOP Tab. Amaryl 2 mg (now on insulin)\n"
    )
    res = process("H2S-TEST", text)
    labels = {(d["name"], d["label"]) for d in res.accounting["drug_labels"]}
    assert ("Ceftriaxone", "hospital-only") in labels
    assert ("Azithromycin", "elsewhere") in labels
    assert ("Thyronorm", "discharge medicine") in labels
    assert ("calcium", "instruction") in labels
    assert ("Amaryl", "stopped") in labels
    assert res.accounting["alarms"] == []
