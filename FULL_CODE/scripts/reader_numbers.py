"""The reader-facing numbers quoted in FULL_CODE/docs/WHO_READS_THIS.md, measured on the pack's summaries.

Usage (repo root):
    python FULL_CODE/scripts/reader_numbers.py            # all 2,000 summaries (about 3 minutes)
    python FULL_CODE/scripts/reader_numbers.py --limit 50 # a quick look

Nothing is written; the numbers are printed. Every number comes from the same code the app uses to draw the
fridge sheet (app.views.sheet_model) and to make the Hindi audio (caresetu.speech_hi.build).
"""

from __future__ import annotations

import argparse
import re
import statistics as st
import sys

import _bootstrap  # noqa: F401

from app import views
from caresetu import config, speech_hi
from caresetu.pipeline import process

_SENTENCE_END = re.compile(r"[.!?।\n]+")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def words_per_sentence(text: str) -> float:
    sentences = [s for s in _SENTENCE_END.split(text) if s.split()]
    return sum(len(s.split()) for s in sentences) / max(1, len(sentences))


def measure(texts: dict[str, str]) -> dict:
    """summary_id -> text  ->  the numbers, as a dict (used by the tests on hand-written summaries)."""
    grade, en_wps, hi_wps, rows_per_sheet, speech_len = [], [], [], [], []
    n = dict(
        summaries=0,
        rows=0,
        rows_pattern_ticks=0,
        rows_stated_time=0,
        rows_stated_ticked=0,
        rows_time_not_written=0,
        rows_only_when_needed=0,
        sheets_danger_box=0,
        sheets_phone=0,
        sheets_stop_box=0,
        sheets_visits=0,
        sheets_repeated_colour=0,
        speech_refused=0,
        visit_lines_hi_en=0,
        visit_lines_with_iso_date=0,
    )
    for sid, text in texts.items():
        res = process(sid, text)
        n["summaries"] += 1
        score = res.line.get("readability", {}).get("score")
        if score is not None:
            grade.append(score)
        en_wps.append(words_per_sentence(res.line.get("plain_text_en", "")))
        hi = res.line.get("translation", {})
        hi_wps.append(words_per_sentence(hi.get("text", "") if isinstance(hi, dict) else str(hi)))
        ctx = views.sheet_model(res, "hi")
        rows = ctx["rows"]
        rows_per_sheet.append(len(rows))
        n["rows"] += len(rows)
        n["sheets_danger_box"] += bool(ctx["warnings"])
        n["sheets_phone"] += bool(ctx["phones"])
        n["sheets_stop_box"] += bool(ctx["stops"])
        n["sheets_visits"] += bool(ctx["visits"])
        colours = [r.colour for r in rows]
        n["sheets_repeated_colour"] += len(colours) != len(set(colours))
        for r in rows:
            if r.slots:
                n["rows_pattern_ticks"] += 1
            elif r.stated_slot:
                n["rows_stated_time"] += 1
                n["rows_stated_ticked"] += r.stated_slot in ctx["slot_icons"]
            n["rows_time_not_written"] += bool(r.time_missing)
            n["rows_only_when_needed"] += r.is_sos
        for visits in (ctx["visits"], views.sheet_model(res, "en")["visits"]):
            n["visit_lines_hi_en"] += len(visits)
            n["visit_lines_with_iso_date"] += sum(bool(_ISO_DATE.search(v)) for v in visits)
        speech, problems = speech_hi.build(ctx)
        if problems:
            n["speech_refused"] += 1
        else:
            speech_len.append(len(speech))
    if grade:
        n.update(
            grade_mean=round(st.mean(grade), 2),
            grade_max=round(max(grade), 2),
            grade_over_target=sum(g > views.READING_TARGET for g in grade),
        )
    if rows_per_sheet:
        n.update(
            en_words_per_sentence=round(st.mean(en_wps), 1),
            hi_words_per_sentence=round(st.mean(hi_wps), 1),
            rows_per_sheet_median=st.median(rows_per_sheet),
            rows_per_sheet_max=max(rows_per_sheet),
        )
    if speech_len:
        n.update(speech_chars_median=st.median(speech_len), speech_chars_max=max(speech_len))
    return n


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=0, help="only the first N summaries")
    args = ap.parse_args()
    texts = config.load_summaries()
    if args.limit:
        texts = dict(list(texts.items())[: args.limit])
    for k, v in measure(texts).items():
        print(f"{k:28} {v}")


if __name__ == "__main__":
    main()
