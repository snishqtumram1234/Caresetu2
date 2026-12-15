"""process() never raises and always yields a format-valid line."""

from caresetu import pipeline, selfcheck
from caresetu.pipeline import process


def test_process_empty_text_is_valid() -> None:
    res = process("H2S-TEST0001", "")
    assert res.line["summary_id"] == "H2S-TEST0001"
    assert selfcheck.format_errors(res.line) == []


def test_process_never_raises(monkeypatch) -> None:
    def boom(*_a, **_k):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(pipeline, "_parse", boom)
    res = process("H2S-TEST0002", "garbage")
    assert res.error and "synthetic failure" in res.error
    assert any(f.code == "engine_error" for f in res.flags)
    assert selfcheck.format_errors(res.line) == []


def test_selfcheck_reports_format_errors() -> None:
    res = process("H2S-TEST0003", "")
    bad = dict(res.line)
    bad["translation"] = {"language_code": "xx", "text": ""}
    assert selfcheck.format_errors(bad)
