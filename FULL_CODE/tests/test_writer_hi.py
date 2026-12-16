"""writer_hi: Latin drug names and Western digits, dose window kept clean, nothing dropped."""

from __future__ import annotations

from caresetu import writer_hi
from caresetu.models import FollowUp, Medicine, Plan, TaperStep


def _plan(**kw) -> Plan:
    p = Plan(
        summary_id="X", dod="2026-05-29", emergency_line="Contact Casualty, Sample District Hospital (24x7)."
    )
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def test_medicine_head_line_is_latin_name_and_dose():
    m = Medicine(
        "labetalol",
        "Tab. Labetalol",
        dose_form="tablet",
        dose_value="100",
        dose_unit="mg",
        frequency_code="BD",
        duration_type="till_review",
    )
    lines = writer_hi.write_hi(_plan(medicines=[m])).splitlines()
    assert "1. Labetalol 100 mg" in lines
    how = lines[lines.index("1. Labetalol 100 mg") + 1]
    assert "दिन में 2 बार" in how and "(100 mg)" in how


def test_daily_max_on_next_line():
    m = Medicine(
        "paracetamol",
        "Tab. Paracetamol",
        dose_form="tablet",
        dose_value="650",
        dose_unit="mg",
        frequency_code="SOS",
        is_sos=True,
        duration_type="none",
        sos_indication_as_written="for fever",
        max_per_day="max 4 doses/day",
    )
    lines = writer_hi.write_hi(_plan(medicines=[m])).splitlines()
    i = lines.index("1. Paracetamol 650 mg")
    assert "4" not in lines[i + 1] and "बुखार होने पर" in lines[i + 1]
    assert lines[i + 2].strip() == "- दिन भर में 4 बार से ज़्यादा न लें।"


def test_taper_and_split_insulin_keep_every_number():
    t = Medicine(
        "prednisolone",
        "Tab. Prednisolone",
        dose_form="tablet",
        frequency_code="OD",
        taper=[TaperStep("30", "mg", "OD", 5), TaperStep("20", "mg", "OD", 5)],
        duration_type="days",
        duration_days=10,
    )
    i = Medicine(
        "insulin regular",
        "Inj. Actrapid",
        dose_form="injection",
        dose_value="12-0-6",
        dose_unit="units",
        slot_doses=["12", "0", "6"],
        frequency_code="BD",
        duration_type="till_review",
    )
    text = writer_hi.write_hi(_plan(medicines=[t, i]))
    assert "Prednisolone 30 mg, फिर 20 mg" in text
    assert "नाश्ते से पहले 12 units, रात के खाने से पहले 6 units" in text


def test_follow_up_iso_date_and_hindi_weekday():
    f = FollowUp("2026-06-05", "05/06/2026", with_whom="Surgery OPD", purpose="Suture removal")
    text = writer_hi.write_hi(_plan(follow_ups=[f]))
    assert "2026-06-05 (शुक्रवार, 5 जून 2026): सर्जरी OPD (जाँच के लिए आने वाला क्लिनिक)। टाँके निकालना।" in text


def test_unknown_advice_is_kept_in_a_hindi_frame_and_reported():
    text, missing = writer_hi.build(_plan(other_advice=["Zzq unusual advice line"]))
    assert "Zzq unusual advice line" in text
    assert missing == ["Zzq unusual advice line"]


def test_known_advice_is_translated():
    text, missing = writer_hi.build(_plan(warning_signs=["Breathlessness / difficulty in breathing"]))
    assert "सांस फूलना, सांस लेने में तकलीफ़।" in text and missing == []
