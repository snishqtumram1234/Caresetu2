"""Write one submission line per summary of a split.

Usage (repo root):
    python FULL_CODE/scripts/make_submission.py        # test -> submission/H2_predictions.jsonl
    python FULL_CODE/scripts/make_submission.py --split dev --out outputs/dev_pred.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import _bootstrap  # noqa: F401

from caresetu import config
from caresetu.pipeline import process


def write_predictions(ids: list[str], out: Path) -> int:
    texts = config.load_summaries()
    out.parent.mkdir(parents=True, exist_ok=True)
    errors = 0
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for sid in ids:
            res = process(sid, texts[sid])
            errors += res.error is not None
            f.write(json.dumps(res.line, ensure_ascii=False) + "\n")
    return errors


def validate(out: Path, ids: list[str]) -> list[str]:
    """Problems with a written submission file ([] = valid): one UTF-8 JSON object per line,
    exactly the split's ids once each, the official format validator and translation check on every line."""
    problems: list[str] = []
    raw = out.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        return [f"not UTF-8: {e}"]
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    rows = []
    for n, ln in enumerate(lines, 1):
        try:
            rows.append(json.loads(ln))
        except json.JSONDecodeError as e:
            problems.append(f"line {n}: not JSON ({e})")
    got = [r.get("summary_id") for r in rows]
    if len(got) != len(set(got)):
        problems.append("duplicate summary_id")
    if sorted(got) != sorted(ids):
        problems.append(f"ids differ from the split: {len(set(got) ^ set(ids))} mismatches")
    if config.EVALUATE_PY.exists():
        from caresetu import selfcheck

        for r in rows:
            problems += [f"{r.get('summary_id')}: {e}" for e in selfcheck.format_errors(r)]
            if not selfcheck.translation_details(r)["ok"]:
                problems.append(f"{r.get('summary_id')}: translation check fails")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=["test", "dev", "unlabelled", "all"], default="test")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    out = a.out or (
        config.SUBMISSION if a.split == "test" else config.OUTPUTS_DIR / f"{a.split}_predictions.jsonl"
    )
    ids = config.load_split_ids(a.split)
    errors = write_predictions(ids, out)
    print(f"wrote {len(ids)} lines to {out} ({errors} engine errors, see outputs/errors.log)")
    problems = validate(out, ids)
    print("validation: OK" if not problems else "validation FAILED:\n  " + "\n  ".join(problems[:20]))
    return 1 if problems or errors else 0


if __name__ == "__main__":
    sys.exit(main())
