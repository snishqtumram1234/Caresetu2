"""phrases_te (draft): the same coverage as the Hindi bank, every number kept, no drug brought in."""

from __future__ import annotations

import re

import pytest

from app import views
from caresetu import phrases_hi as HI
from caresetu import phrases_te as TE
from caresetu import plain_en, reference

TABLES = ["_ADVICE", "PURPOSES", "STOP_REASONS", "PLACES", "PURPOSES_FU", "TESTS", "SOS_FOR", "SHORT_WORDS"]
SAME_KEYS = TABLES + ["DEPARTMENTS", "CONDITIONS", "FREQ", "TIMING", "FORM_WORD", "VERB", "HOSPITALS"]
TEMPLATES = [
    "TREATED_BY", "EMERGENCY", "MAX_DOSES", "MAX_UNITS", "MAX_OTHER", "STOP_LINE", "STOP_OLD_DOSE",
    "CONTINUE", "DUR_DAYS", "DUR_WEEKS", "DUR_MONTHS", "DUR_YEARS", "SWITCHED", "DO_NOT_TAKE",
]  # fmt: skip


def _nums(s: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", s))


def _telugu_share(s: str) -> float:
    letters = [c for c in s if c.isalpha()]
    return sum(1 for c in letters if "\u0c00" <= c <= "\u0c7f") / len(letters)


@pytest.mark.parametrize("name", SAME_KEYS)
def test_same_entries_as_the_hindi_bank(name):
    assert set(getattr(TE, name)) == set(getattr(HI, name))


def test_same_screen_words_as_the_hindi_sheet():
    assert set(TE.UI) == set(views.UI["hi"])
    for k, hi in views.UI["hi"].items():  # numbers as on the checked Hindi sheet ("once" is "1 बार" there)
        assert _nums(TE.UI[k]) == _nums(hi), k


def test_same_months_days_and_templates():
    assert len(TE.MONTHS) == 12 and len(TE.DAYS) == 7 and len(TE.SLOT_MEALS) == len(HI.SLOT_MEALS)
    for name in TEMPLATES:
        fields = set(re.findall(r"\{(\w+)\}", getattr(HI, name)))
        assert set(re.findall(r"\{(\w+)\}", getattr(TE, name))) == fields, name


@pytest.mark.parametrize("name", TABLES)
def test_every_entry_keeps_its_numbers_and_is_telugu(name):
    for en, te in getattr(TE, name).items():
        # SHORT_WORDS keys are unit names ("cm2"): compare with the Hindi meaning instead
        assert _nums(te) == _nums(HI.SHORT_WORDS[en] if name == "SHORT_WORDS" else en), (en, te)
        assert not re.search(r"[౦-౯]", te)  # Western digits only
        if name == "_ADVICE":
            assert _telugu_share(te) > 0.8, te


@pytest.mark.parametrize("name", TABLES)
def test_bank_names_no_drug(name):
    for en, te in getattr(TE, name).items():
        assert {d.generic for d in reference.find_drugs(te)} <= {
            d.generic for d in reference.find_drugs(en)
        }, te


def test_every_reference_purpose_has_telugu():
    for d in reference.load_drugs().values():
        if d.purpose:
            assert d.purpose.lower().rstrip(".") in TE.PURPOSES, d.purpose


def test_advice_lookup_uses_the_hindi_key():
    assert set(TE.ADVICE_TE) == set(HI.ADVICE_HI)


def test_line_46_says_irregular_not_regular():
    heart = TE._ADVICE["Heart beating fast or unevenly"]
    assert "క్రమం తప్పకుండా" not in heart and "క్రమం తప్పి" in heart


def test_diagnosis_rules_have_the_hindi_patterns():
    assert [p for p, _ in TE.DIAG_RULES] == [p for p, _ in HI.DIAG_RULES]


@pytest.mark.parametrize(
    "src,expected",
    [
        ("Type 2 diabetes mellitus - uncontrolled", "టైప్ 2 డయాబెటిస్ (షుగర్) - అదుపులో లేదు"),
        ("Cellulitis left foot", "ఎడమ పాదం చర్మంలో ఇన్ఫెక్షన్ (సెల్యులైటిస్)"),
        ("Ischaemic cardiomyopathy, LVEF 29%", "గుండె రక్తనాళాల వ్యాధి వల్ల గుండె కండరం బలహీనపడటం; గుండె పంపింగ్ 29%"),
        ("G2P2L2", "గర్భాలు 2, ప్రసవాలు 2, జీవించి ఉన్న పిల్లలు 2"),
    ],
)
def test_diagnosis_rules(src, expected):
    assert plain_en.apply_rules(src, TE.DIAG_COMPILED) == expected


def test_diagnosis_rule_keeps_iso_date():
    out = plain_en.apply_rules("s/p Left TKR (2026-05-09)", TE.DIAG_COMPILED)
    assert "2026-05-09" in out and "ఎడమ" in out


@pytest.mark.parametrize(
    "n,words",
    [
        (0, "సున్నా"), (7, "ఏడు"), (15, "పదిహేను"), (21, "ఇరవై ఒకటి"), (40, "నలభై"), (99, "తొంభై తొమ్మిది"),
        (100, "వంద"), (150, "నూట యాభై"), (300, "మూడు వందలు"), (325, "మూడు వందల ఇరవై ఐదు"),
        (1000, "వెయ్యి"), (2000, "రెండు వేలు"), (2500, "రెండు వేల ఐదు వందలు"),
    ],
)  # fmt: skip
def test_int_words(n, words):
    assert TE.int_words(n) == words
