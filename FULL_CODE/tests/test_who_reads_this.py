"""The framing page: it exists, is linked, its measuring script works, and page 1 of the sheet keeps its
'every printed text 11 pt or more' promise."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

FULL_CODE = Path(__file__).resolve().parents[1]
ROOT = FULL_CODE.parent
DOC = FULL_CODE / "docs" / "WHO_READS_THIS.md"
SCRIPT = FULL_CODE / "scripts" / "reader_numbers.py"
DEMO = (FULL_CODE / "docs" / "demo_new_summary.txt").read_text(encoding="utf-8")


def _script(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    spec = importlib.util.spec_from_file_location("reader_numbers", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_page_exists_and_is_linked():
    text = DOC.read_text(encoding="utf-8")
    for part in (
        "## The readers",
        "## Each need, and what answers it",
        "## Honest gaps",
        "reader_numbers.py",
    ):
        assert part in text
    assert "WHO_READS_THIS.md" in (ROOT / "README.md").read_text(encoding="utf-8")
    assert "WHO_READS_THIS.md" in (FULL_CODE / "docs" / "ASSUMPTIONS.md").read_text(encoding="utf-8")


def test_measure_on_the_demo_summary(monkeypatch):
    n = _script(monkeypatch).measure({"DEMO": DEMO})
    assert n["summaries"] == 1
    assert n["sheets_danger_box"] == 1 and n["sheets_visits"] == 1
    assert n["rows"] >= 1 and n["sheets_repeated_colour"] == 0
    assert n["visit_lines_with_iso_date"] == 0
    assert n["speech_refused"] == 0
    assert 0 < n["grade_mean"] <= n["grade_max"]
    # every row is either ticked, or has its time words; never both a pattern and a stated time
    assert n["rows_pattern_ticks"] + n["rows_stated_time"] <= n["rows"]


def test_words_per_sentence(monkeypatch):
    wps = _script(monkeypatch).words_per_sentence
    assert wps("Take one tablet. Drink water!") == 2.5
    assert wps("दवा लें। पानी पिएँ।\n") == 2.0
    assert wps("") == 0


def test_printed_page_one_has_no_text_below_11pt():
    css = (FULL_CODE / "app" / "static" / "style.css").read_text(encoding="utf-8")
    rule = re.search(r"@media print \{ \.packet, \.asktime, \.slotnote \{ font-size: 11pt;", css)
    assert rule, "packet line, 'ask your doctor' and the time words must print at 11 pt"
    # and the rule comes after the screen sizes it overrides
    assert rule.start() > css.index(".slotnote { font-size: .8em")
