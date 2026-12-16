"""phrases_hi: every bank entry keeps the numbers of its English sentence and names no drug."""

from __future__ import annotations

import re

import pytest

from caresetu import phrases_hi as P
from caresetu import plain_en, reference


def _nums(s: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", s))


@pytest.mark.parametrize("en,hi", list(P._ADVICE.items()))
def test_advice_entry_keeps_numbers_and_is_hindi(en, hi):
    assert _nums(hi) == _nums(en), (en, hi)
    assert not re.search(r"[०-९]", hi)  # Western digits only
    devanagari = sum(1 for c in hi if "ऀ" <= c <= "ॿ")
    letters = sum(1 for c in hi if c.isalpha())
    assert devanagari / letters > 0.8


@pytest.mark.parametrize(
    "table", [P._ADVICE, P.PURPOSES, P.STOP_REASONS, P.PLACES, P.PURPOSES_FU, P.TESTS, P.SOS_FOR]
)
def test_bank_names_no_drug(table):
    for en, hi in table.items():
        assert {d.generic for d in reference.find_drugs(hi)} <= {
            d.generic for d in reference.find_drugs(en)
        }, hi


def test_key_ignores_punctuation_only():
    assert P.key("Eat small meals often; never miss a meal.") == P.key(
        "Eat small meals often - never miss a meal"
    )
    assert P.key("Do not drive for 1 week") != P.key("Do not drive for 2 weeks")


def test_every_reference_purpose_has_hindi():
    for d in reference.load_drugs().values():
        if d.purpose:
            assert d.purpose.lower().rstrip(".") in P.PURPOSES, d.purpose


@pytest.mark.parametrize(
    "src,expected",
    [
        ("Type 2 diabetes mellitus - uncontrolled", "टाइप 2 डायबिटीज़ (शुगर) - काबू में नहीं"),
        ("Cellulitis left foot", "बाएँ पैर की त्वचा में संक्रमण (सेल्युलाइटिस)"),
        ("Ischaemic cardiomyopathy, LVEF 29%", "दिल की नसों की बीमारी से दिल की मांसपेशी कमज़ोर; दिल की पंपिंग 29%"),
        ("G2P2L2", "गर्भ 2, प्रसव 2, जीवित बच्चे 2"),
    ],
)
def test_diagnosis_rules(src, expected):
    assert plain_en.apply_rules(src, P.DIAG_COMPILED) == expected


def test_diagnosis_rule_keeps_iso_date():
    out = plain_en.apply_rules("s/p Left TKR (2026-05-09)", P.DIAG_COMPILED)
    assert "2026-05-09" in out and "बाएँ" in out
