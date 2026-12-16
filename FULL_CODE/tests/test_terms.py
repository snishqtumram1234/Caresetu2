"""Medical short forms get a plain meaning in the output.

Glossary-based; no new number in digits, no drug name."""

import re
from types import SimpleNamespace

from caresetu import phrases_hi as P
from caresetu import plain_en, reference, writer_en, writer_hi


def test_visit_terms_get_a_meaning_without_new_digits():
    out = plain_en.simplify("Diabetes clinic, Medicine OPD. HbA1c and PPBS")
    assert "OPD (the clinic where you come for check-ups)" in out
    assert "HbA1c (average sugar of the last three months)" in out
    assert "PPBS (sugar test two hours after a meal)" in out
    assert re.findall(r"\d", out) == re.findall(r"\d", "HbA1c")  # only the digit of the name itself


def test_extra_meanings_hold_no_digit_and_no_drug_name():
    for abbr, plain in plain_en.EXTRA_GLOSS.items():
        assert not re.search(r"\d", plain), abbr
        assert not reference.find_drugs(plain), abbr


def test_nsaid_reason_explained_without_naming_a_drug():
    out = plain_en.sentence("NSAID - avoid in heart disease")
    assert "NSAID (a type of painkiller)" in out
    assert not reference.find_drugs(out.replace("NSAID", ""))


def test_a_date_in_brackets_is_not_taken_as_a_meaning():
    out = plain_en.expand_abbreviations("s/p Right TKR (31-Aug-26)")
    assert out.startswith("s/p (after the operation) Right TKR (knee joint replaced) (31-Aug-26)")


def test_a_meaning_already_given_is_not_repeated():
    line = "Medicine OPD (out-patient clinic)"
    assert plain_en.expand_abbreviations(line) == line


def test_dept_with_or_without_full_stop():
    assert "Dept (department)" in plain_en.simplify("Physiotherapy Dept.")
    assert "Department (" not in plain_en.simplify("Physiotherapy Department")


def test_hindi_lookup_key_has_no_english_meaning():
    assert plain_en.simplify("Medicine OPD", extra=False) == "Medicine OPD"


def test_hindi_visit_line_explains_opd_and_hba1c():
    where = "Diabetes clinic, Medicine OPD"
    f = SimpleNamespace(date="2026-06-02", with_whom=where, purpose="HbA1c and review", tests_to_bring=[])
    line = writer_hi.follow_up_hi(f)
    assert f"OPD ({P.GLOSS_HI['OPD']})" in line
    assert f"HbA1c ({P.GLOSS_HI['HbA1c']})" in line


def test_short_words_list_units_once_and_only_when_used():
    text = "1. Metoprolol Succinate (Met XL) 25 mg\n- Blood sugar higher than 300 mg/dl."
    assert [a for a, _ in plain_en.short_words(text)] == ["XL", "mg", "mg/dl"]
    assert plain_en.short_words("Walk every day.") == []
    lines = writer_en.legend(text)
    assert lines[1] == writer_en.LEGEND_TITLE and "- mg: milligram (amount of medicine)." in lines


def test_every_short_word_has_a_hindi_meaning():
    for _pat, abbr, _plain in plain_en._legend_rows():
        assert abbr in P.SHORT_WORDS, abbr
    lines = writer_hi.legend_hi("Lactulose 15 ml")
    assert lines[1] == P.SHORT_WORDS_TITLE and lines[2] == f"- ml: {P.SHORT_WORDS['ml']}"
