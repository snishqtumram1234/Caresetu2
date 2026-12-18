"""Make the caresetu package importable when pytest runs from the repo root."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_real_accounts(monkeypatch, tmp_path):
    """Tests never read the real outputs/accounts.json. Demo mode (CARESETU_DEMO=1: this computer, no sign-in)
    unless a test makes an account (tests/_staff.py) or turns demo mode off (test_accounts.py)."""
    try:
        from app import accounts
    except ImportError:  # fastapi not installed: the app tests are skipped anyway
        return
    monkeypatch.setattr(accounts, "ACCOUNTS_PATH", tmp_path / "accounts.json")
    monkeypatch.setenv("CARESETU_DEMO", "1")
    monkeypatch.delenv("CARESETU_ACCOUNTS", raising=False)
    accounts._FAILS.clear()


@pytest.fixture(autouse=True)
def _no_real_audio(monkeypatch, tmp_path):
    """Tests never call ElevenLabs, never read the real .env or key, and write audio only to a temp folder."""
    try:
        from app import audio
    except ImportError:
        return
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.setattr(audio, "ENV_PATH", tmp_path / "no.env")
    monkeypatch.setattr(audio, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(audio, "VOICE_DIR", tmp_path / "voices")

    def no_network(text, lang="hi"):
        raise AssertionError("a test tried to call ElevenLabs")

    monkeypatch.setattr(audio, "_eleven", no_network)
