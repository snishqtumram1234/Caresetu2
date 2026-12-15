"""Score our pipeline on a dev subset with the official evaluate.py.

Usage (repo root):
    python FULL_CODE/scripts/score_dev.py                     # build subset (150)
    python FULL_CODE/scripts/score_dev.py --subset holdout    # build | holdout | gold | all
Writes outputs/pred_<subset>.jsonl, truth_<subset>.jsonl, score_<subset>.json and appends a row
to FULL_CODE/docs/SCORES.md (unless --no-record).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date

import _bootstrap  # noqa: F401
from make_submission import write_predictions

from caresetu import config

PENALTY_KEYS = [
    "total_dropped_medicines",
    "total_altered_doses",
    "total_invented_medicines",
    "total_wrong_stops",
    "total_invented_followups",
]


def run(subset: str, record: bool, chunk: str, note: str) -> dict:
    ids = config.load_dev_subset(subset)
    out = config.OUTPUTS_DIR
    pred, truth, score = (
        out / f"pred_{subset}.jsonl",
        out / f"truth_{subset}.jsonl",
        out / f"score_{subset}.json",
    )
    errors = write_predictions(ids, pred)
    key = config.load_fact_key()
    with open(truth, "w", encoding="utf-8", newline="\n") as f:
        for sid in ids:
            f.write(json.dumps(key[sid], ensure_ascii=False) + "\n")
    proc = subprocess.run(
        [
            sys.executable,
            str(config.EVALUATE_PY),
            "--submission",
            str(pred),
            "--truth",
            str(truth),
            "--out",
            str(score),
        ],
        cwd=config.ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        print(proc.stdout, proc.stderr)
        raise SystemExit(f"evaluate.py failed with exit code {proc.returncode}")
    res = json.loads(score.read_text(encoding="utf-8"))
    pens = {k: res[k] for k in PENALTY_KEYS}
    n_pen = res["summaries_with_any_hard_penalty"]
    print(f"subset={subset} n={len(ids)} engine_errors={errors}")
    print(f"PRIMARY SCORE: {res['primary_score']:.4f}")
    print(
        f"structured before/after penalty: {res['mean_structured_before_penalty']:.4f} / "
        f"{res['mean_structured_after_penalty']:.4f}   text: {res['mean_text_score']:.4f}"
    )
    for k in [
        "med_recall",
        "dose_accuracy",
        "frequency_accuracy",
        "duration_accuracy",
        "followup_date_recall",
        "stop_recall",
        "text_en_coverage",
        "text_translation_coverage",
        "translations_failing_script_check",
        "readability_reported_mean",
    ]:
        print(f"  {k}: {res[k]}")
    print(f"penalties: {pens}  summaries_with_any_hard_penalty={n_pen}")
    if record:
        pen_txt = f"{sum(pens.values())} ({n_pen} summaries)"
        row = (
            f"| {date.today().isoformat()} | {chunk} | {subset}-{len(ids)} | {res['primary_score']:.4f} | "
            f"{res['mean_structured_before_penalty']:.4f} / {res['mean_structured_after_penalty']:.4f} | "
            f"{res['mean_text_score']:.4f} | {pen_txt} | {note} |\n"
        )
        with open(config.DOCS_DIR / "SCORES.md", "a", encoding="utf-8") as f:
            f.write(row)
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--subset", choices=["build", "holdout", "gold", "all"], default="build")
    ap.add_argument("--no-record", action="store_true", help="do not append to docs/SCORES.md")
    ap.add_argument("--chunk", default="-", help="chunk label for the SCORES.md row")
    ap.add_argument("--note", default="", help="note for the SCORES.md row")
    a = ap.parse_args(argv)
    run(a.subset, not a.no_record, a.chunk, a.note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
