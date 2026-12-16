"""Ranked failure buckets from an official score file (per_summary), one example each.

Usage (repo root, after score_dev.py):
    python FULL_CODE/scripts/failure_report.py                    # outputs/score_build.json
    python FULL_CODE/scripts/failure_report.py --subset holdout   # outputs/score_holdout.json
Buckets: dropped, invented, dose, freq, duration, follow-up, stop, text-EN, text-HI.
Writes outputs/failure_report_<subset>.json.  For the holdout subset (CLAUDE.md §9) use it to name failure
TYPES only; fix them with general rules.
"""

from __future__ import annotations

import argparse
import json
import sys

import _bootstrap  # noqa: F401

from caresetu import config

BUCKETS = [
    ("dropped", lambda r: r["n_dropped"] > 0, lambda r: r["dropped"]),
    ("invented", lambda r: r["n_invented_med"] > 0, lambda r: r["invented"]),
    ("dose", lambda r: r["dose_acc"] < 1 or r["n_altered_dose"] > 0, lambda r: r["altered_dose"]),
    ("freq", lambda r: r["freq_acc"] < 1, lambda r: r["freq_acc"]),
    ("duration", lambda r: r["duration_acc"] < 1, lambda r: r["duration_acc"]),
    (
        "follow-up",
        lambda r: r["followup_recall"] < 1 or r["n_invented_followup"] > 0,
        lambda r: {"recall": r["followup_recall"], "invented": r["invented_followup"]},
    ),
    (
        "stop",
        lambda r: (r["stop_recall"] is not None and r["stop_recall"] < 1) or r["n_wrong_stop"] > 0,
        lambda r: {"recall": r["stop_recall"], "wrong": r["wrong_stop"]},
    ),
    (
        "text-EN",
        lambda r: r["text_en_coverage"] < 1 or r["invented_drugs_in_text"],
        lambda r: {"coverage": r["text_en_coverage"], "invented_drugs": r["invented_drugs_in_text"]},
    ),
    (
        "text-HI",
        lambda r: not r["translation_ok"] or r["text_translation_coverage"] < 1,
        lambda r: {
            "ok": r["translation_ok"],
            "coverage": r["text_translation_coverage"],
            **r["translation_checks"],
        },
    ),
]


def report(subset: str) -> dict:
    path = config.OUTPUTS_DIR / f"score_{subset}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))["per_summary"]
    out = {"subset": subset, "n": len(rows), "buckets": []}
    for name, hit, detail in BUCKETS:
        bad = [r for r in rows if hit(r)]
        lost = sum(1 - r["score"] for r in bad)
        entry = {"bucket": name, "n_summaries": len(bad), "score_lost": round(lost, 4)}
        if bad:
            worst = min(bad, key=lambda r: r["score"])
            entry["example"] = {
                "summary_id": worst["summary_id"],
                "score": worst["score"],
                "detail": detail(worst),
            }
        out["buckets"].append(entry)
    out["buckets"].sort(key=lambda b: (-b["score_lost"], -b["n_summaries"]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", default="build")
    args = ap.parse_args()
    rep = report(args.subset)
    dest = config.OUTPUTS_DIR / f"failure_report_{args.subset}.json"
    dest.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"subset={rep['subset']} n={rep['n']}")
    for b in rep["buckets"]:
        ex = b.get("example")
        print(
            f"  {b['bucket']:<10} summaries={b['n_summaries']:<4} score_lost={b['score_lost']:<8}"
            + (f" e.g. {ex['summary_id']} {json.dumps(ex['detail'], ensure_ascii=False)[:120]}" if ex else "")
        )
    print(f"written {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
