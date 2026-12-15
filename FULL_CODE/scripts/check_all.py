"""Run the pipeline on all 2,000 summaries: crashes, accounting alarms, section coverage.

Usage (repo root):  python FULL_CODE/scripts/check_all.py
Writes outputs/accounting_report.json.
"""

from __future__ import annotations

import collections
import json
import sys

import _bootstrap  # noqa: F401

from caresetu import config
from caresetu.pipeline import process

KEY_SECTIONS = ["medications", "advice", "warning_signs", "follow_up", "diagnosis", "course"]


def main() -> int:
    texts = config.load_summaries()
    key = config.load_fact_key()
    crashes, alarms = [], []
    sec_found = collections.Counter()
    templates = collections.Counter()
    header_missing = collections.Counter()
    header_wrong = []
    alarm_types = collections.Counter()
    for sid, text in texts.items():
        res = process(sid, text)
        if res.error:
            crashes.append({"summary_id": sid, "error": res.error})
        for a in res.accounting.get("alarms", []):
            alarms.append({"summary_id": sid, **a})
            alarm_types[a["type"]] += 1
        sec = res.sections
        templates[res.plan.template] += 1
        for k in KEY_SECTIONS:
            sec_found[k] += k in sec.headings
        for f in ["patient_name", "age", "sex", "doa", "dod"]:
            header_missing[f] += getattr(res.plan, f) is None
        if sid in key:
            k = key[sid]
            if (res.plan.doa, res.plan.dod) != (k["admission_date"], k["discharge_date"]):
                header_wrong.append(sid)
    n = len(texts)
    report = {
        "n_summaries": n,
        "crashes": crashes,
        "n_alarms": len(alarms),
        "alarm_types": dict(alarm_types.most_common()),
        "alarms": alarms,
        "templates": dict(templates.most_common()),
        "sections_found": {k: sec_found[k] for k in KEY_SECTIONS},
        "header_missing": dict(header_missing),
        "dev_doa_dod_mismatch": header_wrong,
    }
    config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    out = config.OUTPUTS_DIR / "accounting_report.json"
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"summaries: {n}   crashes: {len(crashes)}   alarms: {len(alarms)} {dict(alarm_types)}")
    print(f"templates: {dict(templates)}")
    print("sections found: " + ", ".join(f"{k} {sec_found[k]}/{n}" for k in KEY_SECTIONS))
    print(f"header missing: {dict(header_missing)}   dev DOA/DOD mismatches: {len(header_wrong)}")
    print(f"written {out}")
    return 1 if crashes else 0


if __name__ == "__main__":
    sys.exit(main())
