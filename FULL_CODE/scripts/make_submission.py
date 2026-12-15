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
    return 0


if __name__ == "__main__":
    sys.exit(main())
