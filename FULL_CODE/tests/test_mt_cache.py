"""Translator warm-up and saved cache: checked Hindi is reused after a restart, never across gate or model
changes, and only the web app reads or writes the file (no model needed: the translator is faked)."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from app import main
from caresetu import mt_hi

EN = "Keep the wound clean and dry"
HI = "घाव को साफ और सूखा रखें"


@pytest.fixture
def fresh(monkeypatch, tmp_path):
    monkeypatch.setattr(mt_hi, "_CACHE", {})
    monkeypatch.setattr(mt_hi, "_DISK", None)
    return tmp_path / "mt_cache.json"


def no_engine(*_a, **_k):
    raise AssertionError("the translator ran, but the line was saved")


def test_saved_line_is_reused_without_running_the_translator(fresh, monkeypatch):
    mt_hi.use_disk_cache(fresh)
    mt_hi._CACHE[EN] = HI
    mt_hi._CACHE["Some refused line"] = None
    mt_hi._save_disk()
    monkeypatch.setattr(mt_hi, "_CACHE", {})  # as after a restart
    assert mt_hi.use_disk_cache(fresh) == 2
    monkeypatch.setattr(mt_hi, "available", lambda: True)
    monkeypatch.setattr(mt_hi, "_run_n", no_engine)
    assert mt_hi.translate([EN, "Some refused line"]) == {EN: HI}  # a refused line stays refused


def test_saved_lines_from_another_gate_or_model_are_not_used(fresh, monkeypatch):
    fresh.write_text(json.dumps({"version": "old", "lines": {EN: "पुरानी गलत हिंदी"}}), encoding="utf-8")
    assert mt_hi.use_disk_cache(fresh) == 0
    assert EN not in mt_hi._CACHE


def test_broken_cache_file_is_ignored(fresh):
    fresh.write_text("{not json", encoding="utf-8")
    assert mt_hi.use_disk_cache(fresh) == 0


def test_command_line_never_writes_a_cache_file(fresh):
    mt_hi._CACHE[EN] = HI
    mt_hi._save_disk()  # _DISK is None outside the web app
    assert not fresh.exists()


def test_app_start_warms_the_translator_in_the_background(fresh, monkeypatch):
    monkeypatch.setattr(main, "MT_CACHE_PATH", fresh)
    monkeypatch.setattr(main, "MT_STATUS", {"state": "not started", "saved": 0, "seconds": None})
    monkeypatch.setattr(mt_hi, "warm_up", lambda: 0.5)
    with TestClient(main.app) as client:  # runs the start-up hook
        for _ in range(50):
            if main.MT_STATUS["state"] == "ready":
                break
            time.sleep(0.1)
        assert main.MT_STATUS["state"] == "ready"
        page = client.get("/").text
    assert "Offline translator: ready" in page
    assert "this can take up to 30 seconds" in page


def test_app_says_when_the_translator_is_not_installed(fresh, monkeypatch):
    monkeypatch.setattr(main, "MT_CACHE_PATH", fresh)
    monkeypatch.setattr(main, "MT_STATUS", {"state": "not started", "saved": 0, "seconds": None})
    monkeypatch.setattr(mt_hi, "warm_up", lambda: None)
    with TestClient(main.app) as client:
        for _ in range(50):
            if main.MT_STATUS["state"] == "not installed":
                break
            time.sleep(0.1)
        assert "Offline translator: not installed" in client.get("/").text
