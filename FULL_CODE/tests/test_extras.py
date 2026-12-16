"""Extra bracket instructions after a medicine: every one is kept, numbers only from the source."""

from __future__ import annotations

import re

import pytest

from caresetu import care_plan as cp
from caresetu import extras, writer_en, writer_hi
from caresetu.models import Medicine

KNOWN = [
    ("via spacer", "spacer"),
    ("with Rotahaler device", "Rotahaler"),
    ("gargle after use", "Gargle"),
    ("rinse mouth after use", "Rinse your mouth"),
    ("under the tongue for chest pain, may repeat every 5 min, max 3", "every 5 minutes, up to 3 tablets"),
    ("SL for chest pain, repeat q10min, max 2 tabs", "every 10 minutes, up to 2 tablets"),
    ("to complete 8 weeks of intensive phase", "first 8 weeks"),
    ("to complete IP of 6 wks", "first 6 weeks"),
    ("review for CP thereafter", "next phase"),
    ("weight-band dose", "body weight"),
    ("SC over abdomen", "skin of the belly"),
    ("same day every week", "same day every week"),
    ("with a glass of milk", "glass of milk"),
    ("no alcohol during course", "alcohol"),
    ("further dose as per INR", "INR"),
    ("4 hr gap from calcium & iron", "gap of 4 hours"),
    ("keep 3 h apart from calcium / iron tablets", "gap of 3 hours"),
    ("BE", "both eyes"),
]


@pytest.mark.parametrize("extra,expect", KNOWN)
def test_known_extras_translate_with_same_numbers(extra, expect):
    en, hi = extras.translate(extra)
    assert expect in en
    nums = sorted(re.findall(r"\d+", extra))
    assert sorted(x for x in re.findall(r"\d+", en) if x != "1") == nums
    assert sorted(x for x in re.findall(r"\d+", hi) if x != "1") == nums
    assert re.search(r"[ऀ-ॿ]", hi)


def test_unknown_extra_is_kept_not_dropped():
    assert extras.translate("shake well before use xyz") is None
    assert "shake well" in extras.english("shake well before use xyz").lower()
    missing: list = []
    assert "shake well" in writer_hi.extra_hi("shake well before use xyz", missing).lower()
    assert missing


def _sl() -> Medicine:
    return Medicine(
        generic="isosorbide dinitrate",
        name_as_written="Isosorbide Dinitrate",
        dose_form="tablet",
        route="SL",
        dose_value="5",
        dose_unit="mg",
        frequency_code="SOS",
        is_sos=True,
        duration_type="none",
        sos_indication_as_written="for chest pain",
        extra_as_written=["under the tongue for chest pain, may repeat every 5 min, max 3"],
    )


def test_sublingual_route_is_written_and_extras_follow_on_own_line():
    m = _sl()
    assert "under the tongue" in cp.how_to_take(m)
    block = writer_en.medicine_block(1, m)
    assert block[0] == "1. Isosorbide Dinitrate 5 mg"
    assert "under the tongue" in block[1] and "every 5 minutes" not in block[1]
    assert any("every 5 minutes, up to 3 tablets" in x for x in block[2:])
    hi = writer_hi.medicine_block_hi(1, m, [])
    assert "जीभ के नीचे" in hi[1] and any("5 मिनट" in x for x in hi[2:])
