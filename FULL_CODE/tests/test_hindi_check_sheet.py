"""The printable Hindi checking sheet (scripts/hindi_check_sheet.py), on the hand-written demo summary."""

from __future__ import annotations

import csv
import importlib.util
import re
from pathlib import Path

import pytest

from caresetu import speech_hi
from caresetu.pipeline import process

FULL_CODE = Path(__file__).resolve().parents[1]
SCRIPT = FULL_CODE / "scripts" / "hindi_check_sheet.py"
DEMO = (FULL_CODE / "docs" / "demo_new_summary.txt").read_text(encoding="utf-8")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


@pytest.fixture
def mod(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    spec = importlib.util.spec_from_file_location("hindi_check_sheet", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_fixed_lines_hold_the_sheet_words_and_the_audio_sentences(mod):
    rows = mod.fixed_lines()
    his = [hi for _, _, hi in rows]
    assert speech_hi.INTRO in his and speech_hi.OUTRO in his
    assert "रात" in his and "सुबह" in his
    assert any("पत्ते या डिब्बे" in hi for hi in his)  # the packet line
    for where, en, hi in rows:
        assert en and hi and where
        assert DEVANAGARI.search(hi), hi


def test_audio_still_says_its_own_first_and_last_sentence():
    from app import views

    lines = speech_hi.sheet_lines(views.sheet_model(process("D", DEMO), "hi"))
    assert lines[0] == speech_hi.INTRO and lines[-1] == speech_hi.OUTRO


def test_sheet_pairs_are_english_with_their_hindi(mod):
    pairs = mod.sheet_pairs(process("D", DEMO))
    assert pairs
    for part, en, hi in pairs:
        assert part and en and hi
        assert not DEVANAGARI.search(en)
        assert DEVANAGARI.search(hi) or re.fullmatch(r"[\d\s.:()/-]+", hi), (part, en, hi)


def test_most_shown_counts_and_blanks(mod):
    lines, stats = mod.most_shown({"D1": DEMO, "D2": DEMO}, top=5)
    assert len(lines) == 5
    assert stats["summaries"] == 2 and stats["lines"] >= stats["covered"] > 0
    assert all(c["sheets"] <= 2 for c in lines)
    assert lines == sorted(lines, key=lambda c: -c["shown"])
    assert mod._blank("दिन में 2 बार", []) == mod._blank("दिन में 3 बार", []) == "दिन में N बार"
    assert mod._blank("Pantoprazole 40 mg", ["Pantoprazole"]) == "[MED] N mg"


def test_files_are_written(mod, tmp_path):
    fixed = mod.fixed_lines()
    lines, stats = mod.most_shown({"D": DEMO}, top=3)
    mod.write_html(tmp_path / "s.html", fixed, lines, stats)
    mod.write_csv(tmp_path / "s.csv", fixed, lines)
    page = (tmp_path / "s.html").read_text(encoding="utf-8")
    assert page.count("<td class='box'>☐</td>") == 3 * (len(fixed) + len(lines))
    assert "fonts.googleapis" not in page  # the bundled font, nothing fetched
    raw = (tmp_path / "s.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # Excel opens the Hindi correctly
    rows = list(csv.DictReader((tmp_path / "s.csv").open(encoding="utf-8-sig")))
    assert len(rows) == len(fixed) + len(lines)
    assert {r["part"] for r in rows} == {"A", "B"}
