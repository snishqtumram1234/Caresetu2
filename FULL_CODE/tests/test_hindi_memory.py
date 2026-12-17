"""Hindi the reviewer teaches once is kept, so the same sentence is never flagged again."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from caresetu import phrases_hi as P  # noqa: E402
from caresetu.pipeline import process  # noqa: E402

NEW_ADVICE = "Check blood sugar before breakfast and at bedtime daily"
TEXT = f"""DISCHARGE MEDICATIONS:
1. Tab. Metformin 500 mg BD after food x 1/12

ADVICE:
- {NEW_ADVICE}
- Drink not more than 1.5 litres of fluid in a day

FOLLOW UP:
- Medicine OPD on 2026-04-10
"""


@pytest.fixture(autouse=True)
def no_machine_translation(monkeypatch, tmp_path):
    """These tests are about Hindi a reviewer types; the offline translator is switched off."""
    from caresetu import mt_hi

    monkeypatch.setenv("CARESETU_MT_DIR", str(tmp_path / "no-model"))
    mt_hi._engine.cache_clear()
    yield
    mt_hi._engine.cache_clear()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "APPROVALS_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(main, "APPROVAL_LOG", tmp_path / "approvals_log.jsonl")
    monkeypatch.setattr(main, "HINDI_MEMORY_PATH", tmp_path / "hindi_memory.json")
    monkeypatch.setattr(P, "LEARNED", {})
    main.APPROVED.clear()
    main.PASTED.clear()
    main._result_cached.cache_clear()
    yield TestClient(main.app)
    main._result_cached.cache_clear()


def paste(client, text=TEXT) -> str:
    r = client.post("/paste", data={"text": text}, follow_redirects=False)
    return r.headers["location"].rsplit("/", 1)[1]


def hindi_flags(sid):
    return [f for f in main._result(sid).flags if f.code == "hindi_fallback"]


def test_all_untranslated_lines_make_one_flag_not_one_each():
    res = process("X", TEXT)
    flags = [f for f in res.flags if f.code == "hindi_fallback"]
    assert len(flags) == 1
    assert NEW_ADVICE in flags[0].message and "1.5 litres" in flags[0].message


def test_teaching_the_hindi_removes_the_flag_and_puts_it_on_the_sheet(client):
    sid = paste(client)
    lines = main.untranslated(sid)
    assert NEW_ADVICE in lines
    data = {"reviewer": "Dr. R", "en_0": NEW_ADVICE, "hi_0": "रोज़ नाश्ते से पहले और सोते समय ब्लड शुगर जाँचें"}
    r = client.post(f"/review/{sid}/hindi", data=data, follow_redirects=True)
    assert r.status_code == 200
    assert NEW_ADVICE not in main.untranslated(sid)
    items = main.views.review_items(main._result(sid))
    client.post(
        f"/review/{sid}/approve", data={it.key: "on" for it in items} | {"plan": "on", "reviewer": "Dr. R"}
    )
    assert "रोज़ नाश्ते से पहले और सोते समय ब्लड शुगर जाँचें" in client.get(f"/sheet/{sid}?lang=hi").text
    saved = json.loads(main.HINDI_MEMORY_PATH.read_text(encoding="utf-8"))
    assert saved[P.key(NEW_ADVICE)]["hi"] == "रोज़ नाश्ते से पहले और सोते समय ब्लड शुगर जाँचें"
    assert saved[P.key(NEW_ADVICE)]["reviewer"] == "Dr. R"
    # a different summary with the same sentence is not flagged for it either
    other = paste(client, TEXT.replace("1. Tab. Metformin 500 mg", "1. Tab. Pan 40 mg"))
    assert NEW_ADVICE not in main.untranslated(other)


def test_hindi_with_different_numbers_is_refused(client):
    sid = paste(client)
    en = "Drink not more than 1.5 litres of fluid in a day"
    data = {"reviewer": "Dr. R", "en_0": en, "hi_0": "दिन में 2 लीटर से ज़्यादा पानी न पिएँ"}
    r = client.post(f"/review/{sid}/hindi", data=data, follow_redirects=True)
    assert "numbers" in r.text
    assert en in main.untranslated(sid)


def test_hindi_must_be_in_hindi_script_and_needs_a_name(client):
    sid = paste(client)
    r = client.post(
        f"/review/{sid}/hindi", data={"reviewer": "Dr. R", "en_0": NEW_ADVICE, "hi_0": "weigh daily"}
    )
    assert NEW_ADVICE in main.untranslated(sid)
    r = client.post(f"/review/{sid}/hindi", data={"reviewer": " ", "en_0": NEW_ADVICE, "hi_0": "रोज़ शुगर जाँचें"})
    assert NEW_ADVICE in main.untranslated(sid)
    assert r.status_code == 200


def test_memory_is_loaded_again_after_a_restart(client):
    sid = paste(client)
    client.post(
        f"/review/{sid}/hindi",
        data={"reviewer": "Dr. R", "en_0": NEW_ADVICE, "hi_0": "रोज़ नाश्ते से पहले शुगर जाँचें"},
    )
    P.LEARNED.clear()
    main._result_cached.cache_clear()
    main.load_hindi_memory()
    assert NEW_ADVICE not in main.untranslated(sid)


def test_no_duplicate_alarm_when_the_model_found_the_medicines():
    text = TEXT.replace("DISCHARGE MEDICATIONS:", "Medicines to continue at home")
    res = process("X", text)
    assert any(f.code == "model_found_lines" for f in res.flags)
    assert not [a for a in res.accounting.get("alarms", []) if a["type"] == "no_medication_section"]
