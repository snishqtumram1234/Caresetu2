"""Download and unpack the official H2 pack into the repository root (pure Python: urllib + zipfile).

Usage (repo root):
    python FULL_CODE/scripts/get_pack.py                  # download from the official URL
    python FULL_CODE/scripts/get_pack.py --zip path.zip   # use a zip you already have

The zip holds one top folder; its contents go to the repo root so every path is the official one
(data/, evaluate.py, baseline/, sample_submission.jsonl). The pack's README.md is written as PACK_README.md
so it never replaces our README.md. Only these pack paths are written; nothing else in the repo is touched.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import urllib.request
import zipfile
from pathlib import PurePosixPath

import _bootstrap  # noqa: F401

from caresetu import config

URL = "https://www.zenith2k26.tech/packs/H2_Discharge_Summary_to_Care_Plan.zip"
ALLOWED_TOP = {"data", "baseline", "evaluate.py", "sample_submission.jsonl", "README.md"}


def target_for(member: str) -> PurePosixPath | None:
    """Repo-relative path for a zip member (top folder stripped), or None to skip it."""
    parts = PurePosixPath(member).parts
    if len(parts) < 2 or any(p in ("..", "") for p in parts):
        return None
    rel = PurePosixPath(*parts[1:])
    if rel.parts[0] not in ALLOWED_TOP:
        return None
    if rel == PurePosixPath("README.md"):
        return PurePosixPath("PACK_README.md")
    return rel


def unpack(zip_path) -> int:
    n = 0
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            rel = target_for(info.filename)
            if rel is None:
                continue
            dest = config.ROOT.joinpath(*rel.parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", help="local copy of the pack zip (skip the download)")
    a = ap.parse_args()
    zip_path = a.zip
    if not zip_path:
        config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
        zip_path = config.OUTPUTS_DIR / "pack.zip"
        print(f"downloading {URL}")
        urllib.request.urlretrieve(URL, zip_path)
    n = unpack(zip_path)
    print(f"unpacked {n} files into {config.ROOT}")
    ok = config.SUMMARIES_JSONL.exists() and config.EVALUATE_PY.exists()
    print("pack OK" if ok else "pack incomplete: data/summaries.jsonl or evaluate.py missing")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
