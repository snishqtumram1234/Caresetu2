"""Build the team zip from the last commit only, as a fresh git clone would have it.

    python FULL_CODE/scripts/make_zip.py --out outputs/ZEN042_H2.zip

Only committed files go in (never data/, models/, outputs/, .env or .venv/). Uncommitted changes are left
out, and the script says so. It stops if anything other than README.md, submission/, FULL_CODE/, .gitignore
or LICENSE sits at the top of the project, or if submission/H2_predictions.jsonl is missing.
"""

from __future__ import annotations

import argparse
import subprocess
import zipfile
from pathlib import Path

import _bootstrap  # noqa: F401

from caresetu import config

ALLOWED_TOP = {"README.md", "submission", "FULL_CODE", ".gitignore", "LICENSE"}
# Render needs these at the repository root (FULL_CODE/docs/DEPLOY.md); they are not part of the submission
DEPLOY_ONLY = {"Dockerfile", "render.yaml", ".dockerignore"}
REQUIRED = "submission/H2_predictions.jsonl"


def git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(config.ROOT), *args], capture_output=True, check=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(config.ROOT / "outputs" / "ZE2K26052_H2.zip"))
    args = ap.parse_args()
    files = [f for f in git("ls-tree", "-r", "--name-only", "-z", "HEAD").decode("utf-8").split("\0") if f]
    files = [f for f in files if f not in DEPLOY_ONLY]
    bad = sorted({f.split("/")[0] for f in files} - ALLOWED_TOP)
    if bad:
        raise SystemExit(f"not allowed at the top of the project: {bad}")
    if REQUIRED not in files:
        raise SystemExit(f"{REQUIRED} is not committed")
    dirty = git("status", "--porcelain").decode("utf-8").strip()
    if dirty:
        print("note: uncommitted changes are NOT in the zip:\n" + dirty)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files):
            z.writestr(f, git("show", f"HEAD:{f}"))
    commit = git("rev-parse", "--short", "HEAD").decode().strip()
    print(f"{len(files)} files from commit {commit} -> {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
