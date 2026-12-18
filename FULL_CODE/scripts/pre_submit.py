"""Run every check before a submission; stop loudly if anything changed or got worse.

    python FULL_CODE/scripts/pre_submit.py            (about 6 minutes)
    python FULL_CODE/scripts/pre_submit.py --quick    (skips the tests and the 2,000-summary check)

Checks, all of them every time (a failure does not hide the later ones):
  1. lint            ruff finds nothing
  2. tests           pytest passes
  3. test file       the committed submission/H2_predictions.jsonl has one valid line per test id
  4. test same       the code makes exactly the committed 300 lines again, WITHOUT the optional translator
                     (judges will not have it); any change is listed by summary id and field
  5. dev score       official evaluate.py on dev 200: PRIMARY not below MIN_DEV_SCORE, 0 hard penalties,
                     0 translations failing
  6. all 2,000       check_all.py: 0 crashes, 0 alarms, 0 Hindi or format failures, no copy over 0.35,
                     no foreign drug names, no Hindi line left in English
  7. git + zip       no uncommitted changes (the zip is built from the last commit), only the allowed folders
                     at the top, submission/ not ignored, data/ models/ .env .venv/ node_modules/ ignored

Exit code 0 = READY TO SUBMIT, 1 = NOT READY. Work files go to outputs/pre_submit/ (git-ignored).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import _bootstrap  # noqa: F401

from caresetu import config

MIN_DEV_SCORE = 1.0  # the dev score must not drop below this (hard rule of the project)
ALLOWED_TOP = {"README.md", "submission", "FULL_CODE", ".gitignore", "LICENSE"}
MUST_IGNORE = ["data/", "models/", ".env", ".venv/", "node_modules/"]
PY = sys.executable
ROOT = config.ROOT
WORK = config.OUTPUTS_DIR / "pre_submit"

results: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}", flush=True)


def run(args: list[str], env: dict | None = None, log: str | None = None) -> subprocess.CompletedProcess:
    p = subprocess.run(
        args, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if log:
        (WORK / log).write_text(p.stdout + "\n--- stderr ---\n" + p.stderr, encoding="utf-8")
    return p


def git(*args: str) -> str:
    return run(["git", *args]).stdout


def no_translator_env() -> dict:
    """Environment in which the optional offline translator cannot be found (an empty folder)."""
    env = dict(os.environ)
    env["CARESETU_MT_DIR"] = tempfile.mkdtemp(prefix="no_mt_")
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def read_lines(path: Path) -> dict[str, dict]:
    out = {}
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if raw.strip():
            obj = json.loads(raw)
            if obj["summary_id"] in out:
                raise ValueError(f"line {n}: summary_id {obj['summary_id']} appears twice")
            out[obj["summary_id"]] = obj
    return out


def check_lint() -> None:
    p = run([PY, "-m", "ruff", "check", "FULL_CODE"], log="ruff.txt")
    record("lint", p.returncode == 0, "ruff clean" if p.returncode == 0 else p.stdout.strip()[-500:])


def check_tests() -> None:
    p = run(
        [PY, "-m", "pytest", "-q", "FULL_CODE/tests"], log="pytest.txt"
    )  # translator tests run if installed
    tail = (p.stdout.strip().splitlines() or ["no output"])[-1]
    record("tests", p.returncode == 0, tail + "  (log: outputs/pre_submit/pytest.txt)")


def check_test_file() -> dict[str, dict] | None:
    with open(config.DATA_DIR / "test_ids.csv", encoding="utf-8") as f:
        ids = [r[0] for r in csv.reader(f) if r and r[0] != "summary_id"]
    try:
        committed = git("show", "HEAD:submission/H2_predictions.jsonl")
        tmp = WORK / "committed_test.jsonl"
        tmp.write_text(committed, encoding="utf-8")
        lines = read_lines(tmp)
    except (ValueError, json.JSONDecodeError) as e:
        record("test file", False, f"committed predictions do not parse: {e}")
        return None
    missing = sorted(set(ids) - set(lines))
    extra = sorted(set(lines) - set(ids))
    ok = not missing and not extra
    record(
        "test file",
        ok,
        f"{len(lines)} lines for {len(ids)} test ids"
        + (f"; MISSING {missing[:5]}" if missing else "")
        + (f"; EXTRA {extra[:5]}" if extra else ""),
    )
    return lines


def check_test_same(committed: dict[str, dict] | None) -> None:
    out = WORK / "test_now.jsonl"
    p = run(
        [PY, "FULL_CODE/scripts/make_submission.py", "--split", "test", "--out", str(out)],
        env=no_translator_env(),
        log="make_test.txt",
    )
    if p.returncode != 0 or not out.exists():
        record("test same", False, "make_submission failed (log: outputs/pre_submit/make_test.txt)")
        return
    if committed is None:
        record("test same", False, "no committed predictions to compare with")
        return
    now = read_lines(out)
    changed: dict[str, list[str]] = {}
    for sid in sorted(set(now) | set(committed)):
        a, b = committed.get(sid), now.get(sid)
        if a != b:
            keys = sorted(k for k in set(a or {}) | set(b or {}) if (a or {}).get(k) != (b or {}).get(k))
            changed[sid] = keys
    if not changed:
        record("test same", True, f"all {len(now)} lines identical to the committed file (translator off)")
        return
    scored = [sid for sid, keys in changed.items() if "care_plan" in keys]
    detail = f"{len(changed)} of {len(now)} lines differ"
    if scored:
        detail += f"; SCORED FIELDS (care_plan) CHANGED in {len(scored)}: {scored[:5]}"
    detail += "; first: " + "; ".join(f"{sid} {keys}" for sid, keys in list(changed.items())[:5])
    detail += (
        ". If the change is intended: check it, run make_submission.py and commit the file "
        "(new file: outputs/pre_submit/test_now.jsonl)"
    )
    record("test same", False, detail)


def check_dev() -> None:
    preds = WORK / "dev_now.jsonl"
    score = WORK / "dev_score.json"
    p = run(
        [PY, "FULL_CODE/scripts/make_submission.py", "--split", "dev", "--out", str(preds)],
        env=no_translator_env(),
        log="make_dev.txt",
    )
    if p.returncode != 0:
        record("dev score", False, "make_submission failed (log: outputs/pre_submit/make_dev.txt)")
        return
    if not config.EVALUATE_PY.exists():
        record("dev score", False, "evaluate.py not found: put the official pack in the repository root")
        return
    p = run(
        [
            PY,
            str(config.EVALUATE_PY),
            "--submission",
            str(preds),
            "--truth",
            str(config.DEV_FACT_KEY),
            "--out",
            str(score),
        ],
        log="evaluate_dev.txt",
    )
    if p.returncode != 0 or not score.exists():
        record("dev score", False, "evaluate.py failed (log: outputs/pre_submit/evaluate_dev.txt)")
        return
    s = json.loads(score.read_text(encoding="utf-8"))
    pen = s["summaries_with_any_hard_penalty"]
    bad_hi = s["translations_failing_script_check"]
    ok = s["primary_score"] >= MIN_DEV_SCORE and pen == 0 and bad_hi == 0 and s["n_missing"] == 0
    record(
        "dev score",
        ok,
        f"PRIMARY {s['primary_score']:.4f} (must be >= {MIN_DEV_SCORE:.4f}), "
        f"summaries with a hard penalty {pen}, translations failing {bad_hi}, missing {s['n_missing']}",
    )


def check_all_2000() -> None:
    report_path = config.OUTPUTS_DIR / "accounting_report.json"
    report_path.unlink(missing_ok=True)
    p = run([PY, "FULL_CODE/scripts/check_all.py"], env=no_translator_env(), log="check_all.txt")
    if not report_path.exists():
        record("all 2,000", False, "check_all.py wrote no report (log: outputs/pre_submit/check_all.txt)")
        return
    r = json.loads(report_path.read_text(encoding="utf-8"))
    t = r.get("text", {})
    problems = {
        "crashes": len(r["crashes"]),
        "alarms": r["n_alarms"],
        "date mismatches": len(r["dev_doa_dod_mismatch"]),
        "Hindi failing": len(t.get("translation_failed", ["no text check"])),
        "format errors": len(t.get("format_errors", [])),
        "copy over 0.35": len(t.get("copy_over_0_35", [])),
        "foreign drug names": len(t.get("foreign_drug_mentions", [])),
        "Hindi with English lines": t.get("texts_with_hindi_fallback", 0),
    }
    ok = p.returncode == 0 and not any(problems.values())
    record(
        "all 2,000",
        ok,
        f"{r['n_summaries']} summaries; " + ", ".join(f"{k} {v}" for k, v in problems.items()),
    )


def check_git_zip() -> None:
    issues = []
    dirty = git("status", "--porcelain").strip()
    if dirty:
        issues.append(
            "uncommitted changes (the zip is built from the last commit): " + dirty.replace("\n", " | ")
        )
    top = {f.split("/")[0] for f in git("ls-tree", "-r", "--name-only", "HEAD").splitlines() if f}
    top -= {"Dockerfile", "render.yaml", ".dockerignore"}  # Render files: left out of the zip by make_zip.py
    if top - ALLOWED_TOP:
        issues.append(f"not allowed at the top: {sorted(top - ALLOWED_TOP)}")
    if run(["git", "check-ignore", "-q", "submission/H2_predictions.jsonl"]).returncode == 0:
        issues.append("submission/H2_predictions.jsonl is ignored by .gitignore")
    for name in MUST_IGNORE:
        probe = name.rstrip("/") + ("/probe.txt" if name.endswith("/") else "")
        if run(["git", "check-ignore", "-q", "--no-index", probe]).returncode != 0:
            issues.append(f"{name} is not in .gitignore")
    commit = git("rev-parse", "--short", "HEAD").strip()
    record("git + zip", not issues, "; ".join(issues) if issues else f"clean at commit {commit}, layout OK")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true", help="skip the tests and the 2,000-summary check")
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    start = time.time()
    print("Pre-submission checks (the optional translator is switched off, as for the judges)\n", flush=True)
    check_lint()
    if not args.quick:
        check_tests()
    committed = check_test_file()
    check_test_same(committed)
    check_dev()
    if not args.quick:
        check_all_2000()
    check_git_zip()
    failed = [name for name, ok, _ in results if not ok]
    mins = (time.time() - start) / 60
    print("\n" + "=" * 70)
    if failed:
        print(f"NOT READY: {len(failed)} check(s) failed: {', '.join(failed)}   ({mins:.1f} min)")
    else:
        what = "quick checks" if args.quick else "all checks"
        print(f"READY TO SUBMIT: {what} passed ({len(results)})   ({mins:.1f} min)")
        print("Next: python FULL_CODE/scripts/make_zip.py   (writes outputs/ZE2K26052_H2.zip)")
    print("=" * 70)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
