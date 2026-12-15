"""Section headings of the five doctor styles (pattern snippets, not whole summaries)."""

import pytest

from caresetu.sections import header_fields, heading_key, split_sections


@pytest.mark.parametrize(
    "line,key",
    [
        ("DISCHARGE MEDICATIONS:", "medications"),
        ("Medications at Discharge:", "medications"),
        ("Rx on discharge:", "medications"),
        ("ADV ON DISCHARGE -", "medications"),
        ("TREATMENT ADVISED ON DISCHARGE:", "medications"),
        ("MEDICINES TO BE STOPPED:", "stop"),
        ("PLEASE STOP:", "stop"),
        ("ADVICE:", "advice"),
        ("Advice on Discharge:", "advice"),
        ("Adv:", "advice"),
        ("Instructions -", "advice"),
        ("GENERAL ADVICE:", "advice"),
        ("RETURN TO EMERGENCY IMMEDIATELY IF:", "warning_signs"),
        ("Danger signs - report to Casualty immediately:", "warning_signs"),
        ("Review SOS if:", "warning_signs"),
        ("Report immediately to Casualty in case of -", "warning_signs"),
        ("COME BACK TO THE HOSPITAL IMMEDIATELY IF:", "warning_signs"),
        ("FOLLOW-UP:", "follow_up"),
        ("Follow-up:", "follow_up"),
        ("F/U:", "follow_up"),
        ("Follow up -", "follow_up"),
        ("REVIEW:", "follow_up"),
        ("DIAGNOSIS:", "diagnosis"),
        ("Final Diagnosis:", "diagnosis"),
        ("Dx:", "diagnosis"),
        ("Diagnosis -", "diagnosis"),
        ("HOSPITAL COURSE:", "course"),
        ("Course in Hospital:", "course"),
        ("COURSE IN THE HOSPITAL:", "course"),
        ("Hospital course -", "course"),
        ("PROCEDURE(S) DONE:", "procedure"),
        ("OPERATIVE PROCEDURE:", "procedure"),
        ("Operative notes -", "procedure"),
        ("KEY INVESTIGATIONS:", "investigations"),
        ("RELEVANT INVESTIGATIONS:", "investigations"),
        ("BRIEF HISTORY:", "history"),
        ("HISTORY:", "history"),
    ],
)
def test_block_headings(line: str, key: str) -> None:
    hk = heading_key(line)
    assert hk is not None and hk[0] == key and hk[1] == ""


@pytest.mark.parametrize(
    "line,key,rest",
    [
        ("Course: Treated with IV antibiotics.", "course", "Treated with IV antibiotics."),
        ("H/o: 29/M, fever x 5 days.", "history", "29/M, fever x 5 days."),
        ("Presenting complaints & history - 32/F, G3.", "history", "32/F, G3."),
        ("Condn at d/c: Afebrile.", "condition", "Afebrile."),
        ("Status at discharge - Asymptomatic.", "condition", "Asymptomatic."),
        ("CONDITION AT THE TIME OF DISCHARGE: Stable.", "condition", "Stable."),
        ("Procedure: Lap cholecystectomy", "procedure", "Lap cholecystectomy"),
        ("Ix: TLC 13,200/cumm", "investigations", "TLC 13,200/cumm"),
    ],
)
def test_inline_headings(line: str, key: str, rest: str) -> None:
    assert heading_key(line) == (key, rest)


@pytest.mark.parametrize(
    "line",
    [
        "  Diet:",  # indented = advice sub-heading, not a section
        "STOP Tab. Ecosprin 75 mg (antenatal aspirin - not needed after delivery)",
        "STOP Inj. Actrapid (GDM - not needed after delivery)",
        "Continue previous medications for HTN as before.",
        "UHID: CDH1234567",
        "Name - A Patient | 32 Y/F | UHID X",
    ],
)
def test_not_headings(line: str) -> None:
    assert heading_key(line) is None


SNIPPET = """CDH / General Medicine / DISCHARGE SUMMARY
Name - A Patient | 45 Y/M | UHID CDH0000000 | IP IP/26/000000
DOA - 02/03/2026 | DOD - 05/03/2026 | Consultant - Dr. X

Diagnosis -
  • Something

ADV ON DISCHARGE -
• Tab. Labetalol 100 mg PO BD till next visit

• Stop Tab. Aspirin 75 mg (reason)

Instructions -
  Diet:
    • Low salt diet
  Activity:
    • Walk daily
  Others:
    • Check BP

Report immediately to Casualty in case of -
  • Headache

Follow up -
  • Review - OPD on 12/03/2026

In case of emergency contact Casualty, Chandrapuri District Hospital (24x7).

Dr. A (Resident)      Dr. B (Consultant)"""


def test_split_sections_snippet() -> None:
    s = split_sections(SNIPPET)
    assert s.template == "ADV ON DISCHARGE"
    meds = [ln.text.strip() for ln in s.get("medications")]
    assert meds == ["• Tab. Labetalol 100 mg PO BD till next visit", "• Stop Tab. Aspirin 75 mg (reason)"]
    assert [ln.text.strip() for ln in s.advice["diet"]] == ["• Low salt diet"]
    assert [ln.text.strip() for ln in s.advice["activity"]] == ["• Walk daily"]
    assert [ln.text.strip() for ln in s.advice["other"]] == ["• Check BP"]
    assert len(s.get("warning_signs")) == 1 and len(s.get("follow_up")) == 1
    assert len(s.get("footer")) == 2
    assert "Review - OPD" in s.get("follow_up")[0].text


@pytest.mark.parametrize(
    "lines,expect",
    [
        (
            [
                "Name - Pooja Singh | 32 Y/F | UHID CDH1",
                "DOA - 26/05/2026 | DOD - 29/05/2026 | Consultant - Dr. X",
            ],
            ("Pooja Singh", "32", "F", "2026-05-26", "2026-05-29"),
        ),
        (
            [
                "Patient name : Fatima Rajput",
                "Age / Sex    : 41 yrs / Female",
                "Admitted on  : 10/02/2026      Discharged on: 17/02/2026",
            ],
            ("Fatima Rajput", "41", "F", "2026-02-10", "2026-02-17"),
        ),
        (
            ["Pt: Sachin Meena, 29/M  UHID: CDH8", "DOA: 16/05/2026  DOD: 21/05/2026  Cons: Dr. R"],
            ("Sachin Meena", "29", "M", "2026-05-16", "2026-05-21"),
        ),
        (
            [
                "Name       : Shankar Patnaik                Age/Sex  : 50 Y / M",
                "DOA        : 15 Apr 2026                    DOD      : 21 Apr 2026",
            ],
            ("Shankar Patnaik", "50", "M", "2026-04-15", "2026-04-21"),
        ),
        (
            [
                "Patient: Ramesh Jadhav    Age: 70 years    Sex: Male",
                "Date of admission: 7th June 2026    Date of discharge: 13th June 2026",
            ],
            ("Ramesh Jadhav", "70", "M", "2026-06-07", "2026-06-13"),
        ),
    ],
)
def test_header_fields(lines: list[str], expect: tuple) -> None:
    from caresetu.sections import Line

    h = header_fields([Line(i, t) for i, t in enumerate(lines)])
    assert (h["name"], h["age"], h["sex"], h["doa"], h["dod"]) == expect
