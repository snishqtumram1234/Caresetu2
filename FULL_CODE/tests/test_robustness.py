"""process() never raises and always returns a valid line, whatever the input; output is deterministic."""

from __future__ import annotations

import json

import pytest

from caresetu import config
from caresetu.pipeline import process
from caresetu.selfcheck import format_errors

MED_TABLE = """DISCHARGE MEDICATIONS:
+----+--------------------+--------+
| No | Medicine           | Dose   |
+----+--------------------+--------+
| 1  | Tab. Pan 40        | 40 mg  |
"""

ODD_INPUTS = [
    "",
    "   \n\n  ",
    "random words with no sections at all",
    "Rx on discharge:\n1. T. Pan 40 OD x 5/7\n",  # only a med section
    MED_TABLE,  # table cut off in the middle
    "Rx on discharge:\r\n1. T. Pan 40 OD x 5/7\r\n",  # CRLF
    "ADV ON DISCHARGE -\n• Tab. Nonexistentium 10 mg OD\n",  # unknown drug
    "Follow up -\n  • Review - Surgery OPD on 31/02/2026\n",  # impossible date
    "x" * 20000,
]


@pytest.mark.parametrize("text", ODD_INPUTS)
def test_never_raises_and_line_is_valid(text):
    res = process("H2S-TEST0001", text)
    line = res.line
    assert line["summary_id"] == "H2S-TEST0001"
    if config.EVALUATE_PY.exists():
        assert format_errors(line) == []
    json.dumps(line, ensure_ascii=False)  # serialisable


def test_unknown_drug_is_not_invented():
    res = process("H2S-TEST0002", "ADV ON DISCHARGE -\n• Tab. Nonexistentium 10 mg OD\n")
    assert res.line["care_plan"]["medicines"] == []


def test_deterministic():
    text = "Rx on discharge:\n1. T. Pan 40 OD x 5/7\n"
    a = json.dumps(process("H2S-TEST0003", text).line, ensure_ascii=False, sort_keys=True)
    b = json.dumps(process("H2S-TEST0003", text).line, ensure_ascii=False, sort_keys=True)
    assert a == b
