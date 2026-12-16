"""Run the pipeline on all 2,000 summaries: crashes, accounting alarms, section coverage, text checks.

Usage (repo root):  python FULL_CODE/scripts/check_all.py
Writes outputs/accounting_report.json.
"""

from __future__ import annotations

import collections
import json
import statistics
import sys

import _bootstrap  # noqa: F401

from caresetu import config, selfcheck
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
    text_rows = []
    check_text = config.EVALUATE_PY.exists()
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
        if check_text:
            c = selfcheck.text_checks(res.line, text)
            c["summary_id"] = sid
            c["fk_grade"] = res.line["readability"]["score"]
            c["format_errors"] = selfcheck.format_errors(res.line)
            c["translation"] = selfcheck.translation_details(res.line)
            c["hindi_fallbacks"] = sum(f.code == "hindi_fallback" for f in res.flags)
            text_rows.append(c)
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
    if text_rows:

        def stats(field):
            v = [r[field] for r in text_rows if r[field] is not None]
            return {"mean": round(statistics.mean(v), 3), "max": round(max(v), 3)}

        report["text"] = {
            "copy_en": stats("copy_en"),
            "copy_hi": stats("copy_hi"),
            "copy_over_0_35": [r["summary_id"] for r in text_rows if max(r["copy_en"], r["copy_hi"]) > 0.35],
            "foreign_drug_mentions": [
                {k: r[k] for k in ("summary_id", "foreign_en", "foreign_hi")}
                for r in text_rows
                if r["foreign_en"] or r["foreign_hi"]
            ],
            "fk_grade": stats("fk_grade"),
            "translation_failed": [r["summary_id"] for r in text_rows if not r["translation"]["ok"]],
            "translation_min_native_share": min(r["translation"]["native_share"] for r in text_rows),
            "translation_max_latin_word_share": max(r["translation"]["latin_word_share"] for r in text_rows),
            "translation_max_top_word_share": max(r["translation"]["top_word_share"] for r in text_rows),
            "translation_length_ratio_range": [
                min(r["translation"]["length_ratio"] for r in text_rows),
                max(r["translation"]["length_ratio"] for r in text_rows),
            ],
            "translation_min_function_words": min(
                r["translation"]["function_words_found"] for r in text_rows
            ),
            "texts_with_hindi_fallback": sum(1 for r in text_rows if r["hindi_fallbacks"]),
            "format_errors": [
                {"summary_id": r["summary_id"], "errors": r["format_errors"]}
                for r in text_rows
                if r["format_errors"]
            ],
        }
    config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    out = config.OUTPUTS_DIR / "accounting_report.json"
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"summaries: {n}   crashes: {len(crashes)}   alarms: {len(alarms)} {dict(alarm_types)}")
    print(f"templates: {dict(templates)}")
    print("sections found: " + ", ".join(f"{k} {sec_found[k]}/{n}" for k in KEY_SECTIONS))
    print(f"header missing: {dict(header_missing)}   dev DOA/DOD mismatches: {len(header_wrong)}")
    if text_rows:
        t = report["text"]
        print(
            f"text: copy_en {t['copy_en']}  copy_hi {t['copy_hi']}  over 0.35: {len(t['copy_over_0_35'])}  "
            f"foreign-drug texts: {len(t['foreign_drug_mentions'])}  FK {t['fk_grade']}  "
            f"format errors: {len(t['format_errors'])}"
        )
        print(
            f"hindi: failed {len(t['translation_failed'])}  min native {t['translation_min_native_share']}  "
            f"max latin {t['translation_max_latin_word_share']}  "
            f"max top-word {t['translation_max_top_word_share']}  "
            f"length ratio {t['translation_length_ratio_range']}  min function words "
            f"{t['translation_min_function_words']}  "
            f"texts with fallback lines {t['texts_with_hindi_fallback']}"
        )
    print(f"written {out}")
    return 1 if crashes else 0


if __name__ == "__main__":
    sys.exit(main())
