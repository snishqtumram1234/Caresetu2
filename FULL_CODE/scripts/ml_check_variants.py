"""ML phase B: end-to-end check on generated formats.

Usage (repo root):  python FULL_CODE/scripts/ml_check_variants.py [--split dev]
For every variant of the chosen split in outputs/ml/lines.jsonl, run the whole pipeline and compare its plan
with the plan from the original summary: each medicine's generic name, dose, unit, frequency, duration type
and days; the stops; the follow-up dates. A variant plan that differs and carries no flag and no alarm is a
SILENT error: the one kind that must be 0.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys

import _bootstrap  # noqa: F401

from caresetu import config
from caresetu.pipeline import process

FIELDS = ("dose_value", "dose_unit", "frequency_code", "duration_type", "duration_days")


def key(res):
    meds = {m.generic: tuple(getattr(m, f) for f in FIELDS) for m in res.plan.medicines}
    return meds, sorted(s.generic for s in res.plan.stops), sorted(f.date for f in res.plan.follow_ups)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    args = ap.parse_args()
    texts = config.load_summaries()
    recs = [json.loads(x) for x in open(config.OUTPUTS_DIR / "ml" / "lines.jsonl", encoding="utf-8")]
    recs = [r for r in recs if r["split"] == args.split and r["variant"] > 0]
    base = {}
    c = collections.Counter()
    by_op = collections.defaultdict(collections.Counter)
    silent = []
    for r in recs:
        sid = r["summary_id"]
        if sid not in base:
            base[sid] = key(process(sid, texts[sid]))
        res = process(sid, "\n".join(t for t, _ in r["rows"]) + "\n")
        meds, stops, fus = key(res)
        bm, bs, bf = base[sid]
        flagged = bool(res.flags or res.accounting.get("alarms") or any(m.flags for m in res.plan.medicines))
        c["variants"] += 1
        c["medicines"] += len(bm)
        c["found"] += sum(g in meds for g in bm)
        c["exact"] += sum(meds.get(g) == v for g, v in bm.items())
        c["invented"] += sum(g not in bm for g in meds)
        c["stops_expected"] += len(bs)
        c["stops_found"] += len(set(bs) & set(stops))
        c["dates_expected"] += len(bf)
        c["dates_found"] += len(set(bf) & set(fus))
        same = (meds, stops, fus) == (bm, bs, bf)
        c["plans_identical"] += same
        c["flagged"] += flagged
        c["model_used"] += any(f.code == "model_found_lines" for f in res.flags)
        if not same and not flagged:
            silent.append((sid, r["ops"]))
        for op in r["ops"]:
            by_op[op]["n"] += 1
            by_op[op]["same"] += same
    n = c["medicines"]
    print(f"{args.split} variants: {c['variants']}  (model used in {c['model_used']})")
    print(f"  medicines found        {c['found']}/{n} = {c['found'] / n:.1%}")
    print(
        f"  medicines exact        {c['exact']}/{n} = {c['exact'] / n:.1%}  (dose, unit, frequency, duration)"
    )
    print(f"  medicines invented     {c['invented']}")
    print(f"  stops found            {c['stops_found']}/{c['stops_expected']}")
    print(f"  follow-up dates found  {c['dates_found']}/{c['dates_expected']}")
    print(f"  plans identical        {c['plans_identical']}/{c['variants']}")
    print(f"  plans flagged          {c['flagged']}/{c['variants']}")
    print(f"  SILENT errors (plan differs, no flag, no alarm): {len(silent)}  {silent[:5]}")
    print("  identical plans by operation:")
    for op, v in sorted(by_op.items()):
        print(f"    {op:16s} {v['same']:4d}/{v['n']:4d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
