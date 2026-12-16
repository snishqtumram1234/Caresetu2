"""ML phase A: label every line of the 2,000 summaries and build generated format variants.

Usage (repo root):  python FULL_CODE/scripts/ml_build_data.py [--variants 3]
Writes outputs/ml/lines.jsonl (one record per summary or variant; outputs/ is git-ignored because the
records hold pack text) and prints:
- label counts and any line the rule engine left without a label;
- for each variant operation, how many medicines the CURRENT rules still find on the rewritten text
  (the baseline the line model has to improve on). A medicine counts as found when its generic name is
  among the plan's medicines; a found medicine is not checked for dose here.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys

import _bootstrap  # noqa: F401

from caresetu import config, linedata
from caresetu.pipeline import process


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", type=int, default=3)
    args = ap.parse_args()
    texts = config.load_summaries()
    split_of = {sid: s for s in ("test", "dev", "unlabelled") for sid in config.load_split_ids(s)}
    out_dir = config.OUTPUTS_DIR / "ml"
    out_dir.mkdir(parents=True, exist_ok=True)
    labels = collections.Counter()
    unlabelled = []
    per_op = collections.defaultdict(lambda: [0, 0, 0])  # variants, expected meds, meds the rules found
    all_found = [0, 0]
    with open(out_dir / "lines.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for n, sid in enumerate(sorted(texts)):
            res = process(sid, texts[sid])
            meds = [m.generic for m in res.plan.medicines]
            stops = [s.generic for s in res.plan.stops]
            rows = linedata.label_lines(texts[sid])
            labels.update(lab for _, lab in rows)
            unlabelled += [(sid, t) for t, lab in rows if lab == "UNLABELLED"]
            base = {
                "summary_id": sid,
                "split": split_of[sid],
                "style": res.plan.template,
                "meds": meds,
                "stops": stops,
            }
            f.write(json.dumps({**base, "variant": 0, "ops": [], "rows": rows}, ensure_ascii=False) + "\n")
            for k in range(1, args.variants + 1):
                var = linedata.make_variant(rows, seed=n * 101 + k)
                text = "\n".join(t for t, _ in var.rows) + "\n"
                got = {m.generic for m in process(sid, text).plan.medicines}
                found = sum(1 for g in meds if g in got)
                for op in var.ops:
                    per_op[op][0] += 1
                    per_op[op][1] += len(meds)
                    per_op[op][2] += found
                all_found[0] += len(meds)
                all_found[1] += found
                f.write(
                    json.dumps({**base, "variant": k, "ops": var.ops, "rows": var.rows}, ensure_ascii=False)
                    + "\n"
                )
    print("summaries:", len(texts), "| records:", len(texts) * (args.variants + 1))
    print("line labels:", dict(labels.most_common()))
    print("lines the rules left unlabelled:", len(unlabelled), unlabelled[:5])
    share = all_found[1] / all_found[0]
    print(f"variants: rules still find {all_found[1]}/{all_found[0]} medicines ({share:.1%})")
    print("by operation (variants / medicines found by the current rules):")
    for op, (nv, exp, fnd) in sorted(per_op.items()):
        print(f"  {op:16s} {nv:5d} variants   {fnd:5d}/{exp:5d} = {fnd / exp:6.1%}")
    return 0 if not unlabelled else 1


if __name__ == "__main__":
    sys.exit(main())
