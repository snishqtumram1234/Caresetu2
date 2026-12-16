"""Phase A: line labels from the rule engine, and generated format variants.

The summary below is synthetic and written for these tests; it is not copied from the pack.
"""

import re

from caresetu import linedata

DOC = """CHANDRAPURI DISTRICT HOSPITAL
Name: Test Patient    Age/Sex: 50/M
DIAGNOSIS: Type 2 diabetes mellitus
HOSPITAL COURSE:
Treated with Inj. Ceftriaxone 1 g IV BD for 3 days.
DISCHARGE MEDICATIONS:
1. Tab. Metformin 500 mg BD after food x 1/12
2. Tab. Pan 40 OD before breakfast x 5/7
STOP Tab. Glimepiride 2 mg (low sugars)
ADVICE:
  Diet: Diabetic diet
  Activity: Walk 30 minutes daily
REVIEW SOS IF:
- Fever above 101 F
FOLLOW UP:
- Medicine OPD on 12/04/2026
"""


def labels_of(rows, word):
    return [lab for text, lab in rows if word in text]


def test_every_non_blank_line_gets_one_label():
    rows = linedata.label_lines(DOC)
    assert len(rows) == len([ln for ln in DOC.split("\n") if ln.strip()])
    assert all(lab in linedata.LABELS for _, lab in rows)


def test_labels_follow_the_rule_engine():
    rows = linedata.label_lines(DOC)
    assert labels_of(rows, "Metformin") == ["MED"]
    assert labels_of(rows, "Tab. Pan 40") == ["MED"]
    assert labels_of(rows, "Glimepiride") == ["STOP"]
    assert labels_of(rows, "Ceftriaxone") == ["NARRATIVE"]  # hospital course, not a discharge medicine
    assert labels_of(rows, "Fever above") == ["WARN"]
    assert labels_of(rows, "Medicine OPD") == ["FOLLOWUP"]
    assert labels_of(rows, "Diabetic diet") == ["DIET"]
    assert labels_of(rows, "Walk 30") == ["ACTIVITY"]
    assert labels_of(rows, "DISCHARGE MEDICATIONS") == ["HEADING"]
    assert labels_of(rows, "Name: Test") == ["HEADER"]


def test_variant_keeps_every_content_line_and_its_label():
    rows = linedata.label_lines(DOC)
    for seed in range(30):
        var = linedata.make_variant(rows, seed)
        want = sorted(lab for _, lab in rows if lab not in ("HEADING", "MED_OTHER"))
        got = sorted(lab for _, lab in var.rows if lab not in ("HEADING", "MED_OTHER"))
        assert got == want, (seed, var.ops)


def test_variants_are_deterministic():
    rows = linedata.label_lines(DOC)
    assert linedata.make_variant(rows, 7) == linedata.make_variant(rows, 7)


def test_heading_rename_uses_names_the_rules_do_not_know():
    rows = linedata.label_lines(DOC)
    var = linedata.apply_ops(rows, ["rename_headings"], seed=1)
    heads = [t for t, lab in var if lab == "HEADING"]
    assert heads and not any(re.search(r"DISCHARGE MEDICATIONS", t) for t in heads)
    for t in heads:
        assert linedata.known_heading(t) is False


def test_words_for_codes_keeps_the_meaning():
    rows = [("1. Tab. Metformin 500 mg BD after food x 1/12", "MED"), ("2. T. Dolo 650 SOS x 5/7", "MED")]
    out = [t for t, _ in linedata.apply_ops(rows, ["words_for_codes"], seed=0)]
    assert out[0] == "1. Tab. Metformin 500 mg twice a day after food for one month"
    assert out[1] == "2. T. Dolo 650 only when needed for five days"


def test_table_to_list_drops_only_borders_and_header_row():
    rows = [
        ("+----+------------+--------+", "MED_OTHER"),
        ("| No | Medicine   | Dose   |", "MED_OTHER"),
        ("| 1  | Tab. Pan   | 40 mg  |", "MED"),
    ]
    out = linedata.apply_ops(rows, ["table_to_list"], seed=0)
    assert out == [("1 Tab. Pan 40 mg", "MED")]


def numbers(rows):
    """Numbers in medicine lines, ignoring the list numbering ('1.', '2)') that a bullet change may drop."""
    body = [re.sub(r"^\W*\d{1,2}[.)\]]?\s+", "", t.strip("| ")) for t, lab in rows if lab == "MED"]
    return sorted(re.findall(r"\d+(?:\.\d+)?", " ".join(body)))


def test_no_variant_changes_a_number():
    rows = linedata.label_lines(DOC)
    digits = numbers(rows)
    for seed in range(30):
        var = linedata.make_variant(rows, seed)
        if "words_for_codes" in var.ops:
            continue  # x 5/7 -> 'for five days' writes a number in words, checked above
        assert numbers(var.rows) == digits, (seed, var.ops)


def test_inline_headings_join_a_heading_to_its_first_line():
    rows = [("REVIEW SOS IF:", "HEADING"), ("- Fever above 101 F", "WARN"), ("- Chest pain", "WARN")]
    out = linedata.apply_ops(rows, ["inline_headings"], seed=0)
    assert out == [("REVIEW SOS IF: Fever above 101 F", "WARN"), ("- Chest pain", "WARN")]
