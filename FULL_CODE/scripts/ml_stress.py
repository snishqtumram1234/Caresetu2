"""Stress check: hand-written summaries in formats unlike the pack (tests/fixtures/stress/).

Usage (repo root):  python FULL_CODE/scripts/ml_stress.py
Each summary's expected medicines, stops and follow-up dates are in expected.json (written by hand from the
summary text). A summary is CORRECT (plan matches), FLAGGED (plan differs, but a flag or alarm locks it) or
SILENT (plan differs and nothing locks it: the one result that must never happen).
"""

from __future__ import annotations

import json
import sys

import _bootstrap  # noqa: F401

from caresetu.pipeline import process

DIR = _bootstrap.FULL_CODE / "tests" / "fixtures" / "stress"
FIELDS = ("dose_value", "dose_unit", "frequency_code", "duration_type", "duration_days")


def main() -> int:
    expected = json.loads((DIR / "expected.json").read_text(encoding="utf-8"))
    silent = 0
    for name, exp in expected.items():
        res = process(name, (DIR / name).read_text(encoding="utf-8"))
        got = {m.generic: [getattr(m, f) for f in FIELDS] for m in res.plan.medicines}
        want = {g: v for g, v in exp["meds"].items() if v is not None}
        stops = sorted(s.generic for s in res.plan.stops)
        dates = sorted(f.date for f in res.plan.follow_ups)
        ok = got == want and stops == sorted(exp["stops"]) and dates == sorted(exp["dates"])
        locks = [f.code for f in res.flags] + [a["type"] for a in res.accounting.get("alarms", [])]
        status = (
            "CORRECT"
            if ok and not [g for g, v in exp["meds"].items() if v is None]
            else ("FLAGGED" if locks else "SILENT")
        )
        if ok and locks:
            status = "CORRECT (locked for review)"
        silent += status == "SILENT"
        print(f"== {name}: {status}")
        for g in sorted(set(got) | set(want)):
            if got.get(g) != want.get(g):
                print(f"   {g}: expected {want.get(g)} got {got.get(g)}")
        if stops != sorted(exp["stops"]):
            print(f"   stops: expected {exp['stops']} got {stops}")
        if dates != sorted(exp["dates"]):
            print(f"   dates: expected {exp['dates']} got {dates}")
        print(f"   flags/alarms: {sorted(set(locks))}")
    print(f"SILENT: {silent} of {len(expected)}")
    return 1 if silent else 0


if __name__ == "__main__":
    sys.exit(main())
