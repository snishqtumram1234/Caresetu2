"""Web app routes (FastAPI TestClient): every page answers, shows the medicines, approval gate works."""

from __future__ import annotations

import pytest

from caresetu import config

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402

PASTE = """Rx on discharge:
1. T. Pan 40 OD x 5/7 (BBF)
2. T. Dolo 650 SOS for fever (max 3 doses/day)

Follow up -
  • Review with reports - Surgery OPD on 10/04/2026
"""


R: dict = {}  # demo mode (no accounts): an approval needs only the ticks; sign-in and PINs: test_accounts


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "APPROVALS_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(main, "APPROVAL_LOG", tmp_path / "approvals_log.jsonl")
    main.APPROVED.clear()
    return TestClient(main.app)


def _paste(client) -> str:
    r = client.post("/paste", data={"text": PASTE}, follow_redirects=False)
    assert r.status_code == 303
    return r.headers["location"].rsplit("/", 1)[1]


def _approve_all(client, sid: str) -> None:
    """Tick every review item and the final box, as a clinician would."""
    items = main.views.review_items(main._result(sid))
    client.post(f"/review/{sid}/approve", data={it.key: "on" for it in items} | {"plan": "on"} | R)


def test_unknown_bracket_instruction_is_flagged_not_dropped(client):
    sid = _paste(client)
    texts = [it.text for it in main.views.review_items(main._result(sid))]
    assert any("BBF" in t for t in texts)


def test_index_is_the_upload_page(client):
    r = client.get("/")
    assert r.status_code == 200 and "Upload a discharge summary" in r.text
    assert 'action="/upload"' in r.text and 'enctype="multipart/form-data"' in r.text
    assert 'accept=".pdf,.txt,.md,.json"' in r.text
    # English is always included (not a choice); the patient's language is Hindi (default) or Telugu
    assert 'value="en"' not in r.text and "always included" in r.text
    assert 'value="hi" checked' in r.text and 'value="te"' in r.text


def test_review_shows_medicines_and_source(client):
    sid = _paste(client)
    r = client.get(f"/review/{sid}")
    assert r.status_code == 200
    assert "Pantoprazole" in r.text and "Paracetamol" in r.text
    assert "T. Pan 40" in r.text  # the source line is shown


def test_sheet_locked_until_approved(client):
    sid = _paste(client)
    r = client.get(f"/sheet/{sid}?lang=en")
    assert r.status_code == 200 and "NOT YET APPROVED" in r.text and "Pantoprazole" not in r.text
    client.post(f"/review/{sid}/approve", data={"plan": "on"} | R)  # final box only: flagged item not ticked
    assert "NOT YET APPROVED" in client.get(f"/sheet/{sid}?lang=en").text
    _approve_all(client, sid)
    for lang in ("en", "hi"):
        r = client.get(f"/sheet/{sid}?lang={lang}")
        assert r.status_code == 200 and "Pantoprazole" in r.text and "40 mg" in r.text
    assert "speechSynthesis" in r.text and "hi-IN" in r.text
    assert "तुरंत अस्पताल जाएँ" in r.text


def test_week_page(client):
    sid = _paste(client)
    _approve_all(client, sid)
    r = client.get(f"/week/{sid}?lang=en")
    assert r.status_code == 200 and "Pantoprazole" in r.text
    assert "Take only when needed" in r.text and "Paracetamol" in r.text  # SOS listed separately


def test_unknown_id_is_404(client):
    assert client.get("/review/H2S-DOESNOTEXIST").status_code == 404


@pytest.mark.skipif(not config.SUMMARIES_JSONL.exists(), reason="official pack not present")
def test_pack_summary_end_to_end(client):
    sid = config.load_split_ids("dev")[0]
    assert client.get(f"/review/{sid}").status_code == 200
    client.post(f"/review/{sid}/approve", data={"plan": "on"} | R)
    res = main._result(sid)
    keys = {it.key: "on" for it in main.views.review_items(res)} | {"plan": "on"} | R
    client.post(f"/review/{sid}/approve", data=keys)
    r = client.get(f"/sheet/{sid}?lang=hi")
    assert r.status_code == 200
    for m in res.plan.medicines:
        assert main.views.cp.display_name(m) in r.text


def test_flagged_items_must_all_be_ticked(client):
    r = client.post(
        "/paste",
        data={"text": "Rx on discharge:\n1. T. Nonexistentium 10 mg OD x 5/7\n2. T. Pan 40 OD\n"},
        follow_redirects=False,
    )
    sid = r.headers["location"].rsplit("/", 1)[1]
    items = main.views.review_items(main._result(sid))
    assert any(it.kind == "alarm" for it in items) and any(it.kind == "flag" for it in items)
    client.post(f"/review/{sid}/approve", data={"plan": "on"} | R)  # sign-off without ticking the items
    assert "NOT YET APPROVED" in client.get(f"/sheet/{sid}?lang=en").text
    client.post(f"/review/{sid}/approve", data={it.key: "on" for it in items} | {"plan": "on"} | R)
    assert "Pantoprazole" in client.get(f"/sheet/{sid}?lang=en").text


SL_PASTE = """Medications at Discharge:
- Tab. Isosorbide Dinitrate 5 mg SL SOS for chest pain (SL for chest pain, repeat q5min, max 3 tabs)

Advice on Discharge:
  Diet:
    * Low salt diet
  Activity:
    * No driving for 1 week
"""


def test_sheet_shows_route_extra_instructions_and_advice(client):
    r = client.post("/paste", data={"text": SL_PASTE}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    _approve_all(client, sid)
    en = client.get(f"/sheet/{sid}?lang=en").text
    assert "under the tongue" in en and "every 5 minutes, up to 3 tablets" in en
    assert "Food" in en and "salt" in en.lower() and "Activity" in en and "do not drive" in en.lower()
    hi = client.get(f"/sheet/{sid}?lang=hi").text
    assert "जीभ के नीचे" in hi and "5 मिनट" in hi and "खाना" in hi


def test_samples_slider_shows_ten_random_summaries(client):
    if not config.load_summaries():
        pytest.skip("pack not present")
    r = client.get("/samples?n=10&seed=7")
    assert r.status_code == 200
    assert r.text.count('class="slide"') == 10
    assert "Plain-English plan" in r.text and "Hindi plan" in r.text
    assert r.text == client.get("/samples?n=10&seed=7").text  # same seed, same set
    assert "/samples?n=10" not in client.get("/").text  # page 2 is the upload page only


NOTES_PASTE = """Investigations:
  * Hb 12 g/dl; HPE: awaited
Rx on discharge:
1. Tab. Prednisolone 40 mg OD x 5 days, then 20 mg OD x 3 days, then stop
2. Inh. Salbutamol (100 mcg) 2 puffs SOS for wheeze (max 8 puffs/day)
"""


def test_sheet_shows_taper_steps_strength_and_pending_result(client):
    r = client.post("/paste", data={"text": NOTES_PASTE}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    texts = [it.text for it in main.views.review_items(main._result(sid))]
    assert not any("HPE" in t for t in texts)  # a remark, not an item to tick
    assert "Remarks" in client.get(f"/review/{sid}").text
    client.post(f"/review/{sid}/approve", data={"plan": "on"} | R)  # final box only is enough
    en = client.get(f"/sheet/{sid}?lang=en").text
    assert "40 mg for 5 days → 20 mg for 3 days → then stop" in en
    assert "Strength on the pack: 100 mcg" in en and "not ready when you left hospital" in en
    hi = client.get(f"/sheet/{sid}?lang=hi").text
    assert "40 mg 5 दिन → 20 mg 3 दिन" in hi and "100 mcg" in hi and "रिपोर्ट नहीं आई" in hi


def test_paste_refuses_empty_and_overlong_text(client):
    """An empty paste, or one far longer than any discharge summary, is refused and nothing is stored."""
    before = len(main.PASTED)
    r = client.post("/paste", data={"text": "   \n "}, follow_redirects=False)
    assert r.status_code == 400 and "empty" in r.text
    r = client.post("/paste", data={"text": "x" * (main.MAX_SUMMARY_CHARS + 1)}, follow_redirects=False)
    assert r.status_code == 413 and "too long" in r.text
    assert len(main.PASTED) == before
    # the limit is well above every real summary: exactly the limit is still accepted
    r = client.post("/paste", data={"text": PASTE.ljust(main.MAX_SUMMARY_CHARS)}, follow_redirects=False)
    assert r.status_code == 303


def test_edit_refuses_overlong_text(client):
    sid = _paste(client)
    before = len(main.PASTED)
    data = {"text": "x" * (main.MAX_SUMMARY_CHARS + 1), **R}
    r = client.post(f"/review/{sid}/edit", data=data, follow_redirects=False)
    assert r.status_code == 413
    assert len(main.PASTED) == before
