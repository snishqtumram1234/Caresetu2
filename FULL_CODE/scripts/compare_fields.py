"""Compare our parsed plan with the dev fact key, field by field; rank mismatch types.

Usage (repo root):
    python FULL_CODE/scripts/compare_fields.py                    # build subset
    python FULL_CODE/scripts/compare_fields.py --subset holdout --summary-only
Prints per-field match rates and (unless --summary-only) the mismatches with one example each.
"""

from __future__ import annotations

import argparse
import collections
import sys

import _bootstrap  # noqa: F401

from caresetu import config
from caresetu.pipeline import process

MED_FIELDS = [
    "dose_value",
    "dose_unit",
    "strength",
    "dose_quantity",
    "slot_doses",
    "frequency_code",
    "slot_pattern",
    "timing",
    "duration_type",
    "duration_days",
    "is_sos",
    "taper",
]


ADVICE_FIELDS = ["warning_signs", "diet", "activity", "wound_care", "other_advice"]


def norm_val(field: str, v):
    if field == "taper" and v:
        return [(s["dose_value"], s["dose_unit"], s["frequency_code"], s["duration_days"]) for s in v]
    return v


def ours(field: str, m):
    v = getattr(m, field, None)
    if field == "taper" and v:
        return [(s.dose_value, s.dose_unit, s.frequency_code, s.duration_days) for s in v]
    return v


def compare(ids: list[str], fields: list[str]) -> dict:
    texts = config.load_summaries()
    key = config.load_fact_key()
    stats = collections.Counter()
    examples: dict[str, list] = collections.defaultdict(list)
    for sid in ids:
        res = process(sid, texts[sid])
        k = key[sid]
        our_meds = [m.generic for m in res.plan.medicines]
        key_meds = [m["generic_name"] for m in k["medicines"]]
        stats["summaries"] += 1
        if our_meds == key_meds:
            stats["med_list_exact"] += 1
        else:
            missing = [g for g in key_meds if g not in our_meds]
            extra = [g for g in our_meds if g not in key_meds]
            kind = "missing" if missing and not extra else "extra" if extra and not missing else "order/dup"
            if missing and extra:
                kind = "missing+extra"
            examples[f"medlist:{kind}"].append((sid, f"ours={our_meds} key={key_meds}"))
        our_stops = sorted(s.generic for s in res.plan.stops)
        key_stops = sorted(s["generic_name"] for s in k["stopped_medicines"])
        if our_stops == key_stops:
            stats["stop_list_exact"] += 1
        else:
            examples["stoplist"].append((sid, f"ours={our_stops} key={key_stops}"))
        cp_ok = bool(res.plan.continue_previous) == bool(k["continue_previous_medications"])
        stats["continue_prev_ok"] += cp_ok
        if not cp_ok:
            examples["continue_previous"].append((sid, f"ours={res.plan.continue_previous!r}"))
        for f in ADVICE_FIELDS:
            ok = getattr(res.plan, f) == k[f]
            stats[f"advice:{f}"] += ok
            if not ok:
                examples[f"advice:{f}"].append((sid, f"ours={getattr(res.plan, f)} key={k[f]}"))
        our_fu = [(x.date, x.with_whom, x.purpose, x.tests_to_bring) for x in res.plan.follow_ups]
        key_fu = [(x["date"], x["with_whom"], x["purpose"], x["tests_to_bring"]) for x in k["follow_ups"]]
        stats["follow_up_dates"] += [x[0] for x in our_fu] == [x[0] for x in key_fu]
        stats["follow_up_all"] += our_fu == key_fu
        if our_fu != key_fu:
            examples["follow_up"].append((sid, f"ours={our_fu} key={key_fu}"))
        if our_meds != key_meds:
            continue
        for m, km in zip(res.plan.medicines, k["medicines"], strict=True):
            for f in fields:
                stats[f"n:{f}"] += 1
                a, b = ours(f, m), norm_val(f, km.get(f))
                if a == b:
                    stats[f"ok:{f}"] += 1
                else:
                    examples[f"field:{f}"].append(
                        (sid, f"{m.generic}: ours={a!r} key={b!r} | {m.source_line}")
                    )
    return {"stats": stats, "examples": examples}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--subset", choices=["build", "holdout", "gold", "all"], default="build")
    ap.add_argument("--fields", default=",".join(MED_FIELDS))
    ap.add_argument("--summary-only", action="store_true", help="numbers only (use for the holdout)")
    ap.add_argument("--max-examples", type=int, default=3)
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    ids = config.load_dev_subset(a.subset)
    fields = [f for f in a.fields.split(",") if f]
    r = compare(ids, fields)
    s, ex = r["stats"], r["examples"]
    n = s["summaries"]
    print(f"subset={a.subset} summaries={n}")
    print(f"  medicine list exact : {s['med_list_exact']}/{n}")
    print(f"  stop list exact     : {s['stop_list_exact']}/{n}")
    print(f"  continue-previous   : {s['continue_prev_ok']}/{n}")
    print(
        f"  follow-up dates     : {s['follow_up_dates']}/{n}   (whom/purpose/tests: {s['follow_up_all']})"
    )
    for f in ADVICE_FIELDS:
        print(f"  {f:<20}: {s['advice:' + f]}/{n}")
    for f in fields:
        if s[f"n:{f}"]:
            print(f"  {f:<16}: {s[f'ok:{f}']}/{s[f'n:{f}']} = {s[f'ok:{f}'] / s[f'n:{f}']:.3f}")
    if not a.summary_only:
        print("\nmismatch types (most frequent first):")
        for k, v in sorted(ex.items(), key=lambda kv: -len(kv[1])):
            print(f"[{len(v)}] {k}")
            for sid, msg in v[: a.max_examples]:
                print(f"     {sid}: {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
