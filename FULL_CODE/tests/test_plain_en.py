"""plain_en: phrase rules keep meaning and numbers and never bring in a drug name."""

from __future__ import annotations

import re

import pytest

from caresetu import plain_en, reference


@pytest.mark.parametrize(
    "src,expected",
    [
        ("Breathlessness / difficulty in breathing", "Shortness of breath, trouble breathing"),
        ("Fever > 100.4 F (38 C)", "Fever higher than 100.4 F (38 C)"),
        ("Avoid driving x 1 week", "Do not drive for 1 week"),
        ("Normal diet as tolerated", "Eat your normal food, as much as you are comfortable with"),
        ("Keep wound site clean and dry", "Keep the wound clean and dry"),
        ("Convulsions / seizures", "Fits (seizures)"),
    ],
)
def test_phrase_rules(src, expected):
    assert plain_en.simplify(src) == expected


def test_longest_phrase_wins_over_single_word_rule():
    # 'fever > 3 days' is a duration, not a temperature: the whole-phrase rule must win
    out = plain_en.simplify("Recurrence of fever / fever > 3 days after discharge")
    assert "higher than 3" not in out and "3 days" in out


def test_units_with_slash_are_not_split():
    assert "mg/dl" in plain_en.simplify("Sugar > 300 mg/dl on 2 readings")
    assert "/" in plain_en.simplify("3-4 times/day")


def test_no_new_number_from_a_rule():
    # a rule whose wording carries a number the line lacks ('4 times') must not fire for 'QID'
    out = plain_en.simplify("SMBG QID (pre-meals + bedtime) - maintain sugar chart")
    assert re.findall(r"\d", out) == []


def test_glossary_expansion_once_and_not_inside_brackets():
    assert plain_en.expand_abbreviations("Emergency LSCS") == "Emergency LSCS (caesarean operation)"
    assert "(NVD)" in plain_en.expand_abbreviations("induced vaginal delivery (NVD)")
    assert "(normal delivery)" not in plain_en.expand_abbreviations("induced vaginal delivery (NVD)")


def test_expansion_never_names_a_drug():
    # NSAIDs / Rif plain meanings name drugs: they must not be expanded
    for src in ("Avoid NSAIDs", "Rif resistance not detected"):
        assert {d.generic for d in reference.find_drugs(plain_en.expand_abbreviations(src))} <= {
            d.generic for d in reference.find_drugs(src)
        }


def test_sentence_ends_with_full_stop():
    assert plain_en.sentence("Keep the wound clean and dry").endswith(".")
