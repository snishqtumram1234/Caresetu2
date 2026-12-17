"""Make the caresetu package importable when pytest runs from the repo root."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_real_reviewer_list(monkeypatch, tmp_path):
    """Tests never read the real outputs/reviewers.json: demo mode unless a test writes its own list."""
    try:
        from app import reviewers
    except ImportError:  # fastapi not installed: the app tests are skipped anyway
        return
    monkeypatch.setattr(reviewers, "REVIEWERS_PATH", tmp_path / "reviewers.json")
    reviewers._FAILS.clear()
