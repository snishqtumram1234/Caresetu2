"""get_pack: zip members map to the official repo-root paths; our README is never overwritten."""

from __future__ import annotations

import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import get_pack  # noqa: E402


def test_members_map_to_official_paths():
    top = "H2_Discharge_Summary_to_Care_Plan"
    assert get_pack.target_for(f"{top}/evaluate.py") == PurePosixPath("evaluate.py")
    assert get_pack.target_for(f"{top}/data/summaries/H2S-X.txt") == PurePosixPath("data/summaries/H2S-X.txt")
    assert get_pack.target_for(f"{top}/README.md") == PurePosixPath("PACK_README.md")


def test_unsafe_or_foreign_members_are_skipped():
    top = "H2_Discharge_Summary_to_Care_Plan"
    assert get_pack.target_for(f"{top}/../evil.py") is None
    assert get_pack.target_for(f"{top}/FULL_CODE/x.py") is None
    assert get_pack.target_for("evaluate.py") is None  # no top folder
