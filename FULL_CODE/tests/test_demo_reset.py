"""demo_reset moves the saved approvals and reviewer Hindi aside; it never deletes, and keeps the rest."""

import importlib.util
from pathlib import Path

from caresetu import config

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "demo_reset.py"


def load():
    spec = importlib.util.spec_from_file_location("demo_reset", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_moves_approvals_and_hindi_keeps_the_rest(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUTS_DIR", tmp_path)
    files = {
        "approvals.json": "{}",
        "hindi_memory.json": '{"a": 1}',
        "reviewers.json": "{}",
        "approvals_log.jsonl": "x\n",
        "mt_cache.json": "{}",
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    assert load().main() == 0
    for kept in ("reviewers.json", "approvals_log.jsonl", "mt_cache.json"):
        assert (tmp_path / kept).read_text(encoding="utf-8") == files[kept]
    assert not (tmp_path / "approvals.json").exists()
    assert not (tmp_path / "hindi_memory.json").exists()
    (backup,) = (tmp_path / "demo_backup").iterdir()
    assert (backup / "hindi_memory.json").read_text(encoding="utf-8") == '{"a": 1}'
    assert (backup / "approvals.json").read_text(encoding="utf-8") == "{}"


def test_clean_start_does_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "OUTPUTS_DIR", tmp_path)
    assert load().main() == 0
    assert "Already clean" in capsys.readouterr().out
    assert not (tmp_path / "demo_backup").exists()
