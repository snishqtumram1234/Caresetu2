"""Phase C: reviewer PIN (no names), approvals kept on disk, edit-and-rerun, Hindi voice message."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import main, reviewers  # noqa: E402

TEXT = """DISCHARGE MEDICATIONS:
1. Tab. Metformin 500 mg BD after food x 1/12

FOLLOW UP:
- Medicine OPD on 2026-04-10
"""


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "APPROVALS_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(main, "APPROVAL_LOG", tmp_path / "approvals_log.jsonl")
    main.APPROVED.clear()
    main.PASTED.clear()
    return TestClient(main.app)


def paste(client, text=TEXT) -> str:
    r = client.post("/paste", data={"text": text}, follow_redirects=False)
    return r.headers["location"].rsplit("/", 1)[1]


def approve(client, sid, pin=""):
    items = main.views.review_items(main._result(sid))
    data = {it.key: "on" for it in items} | {"plan": "on", "pin": pin}
    return client.post(f"/review/{sid}/approve", data=data, follow_redirects=True)


def test_approval_needs_the_reviewer_pin(client):
    reviewers.add("4821")
    client.post("/login", data={"pin": "4821"})
    sid = paste(client)
    for pin in ("  ", "1111"):
        r = approve(client, sid, pin=pin)
        assert not main.is_approved(sid)
        assert "Wrong PIN" in r.text
    approve(client, sid, pin="4821")
    assert main.is_approved(sid)


def test_sheet_shows_approved_and_when_with_no_name(client):
    sid = paste(client)
    approve(client, sid)
    s = client.get(f"/sheet/{sid}?lang=en").text
    day = main.APPROVAL_INFO[sid]["time"][:10]
    assert f'<div class="who-ok">{day}</div>' in s and 'name="reviewer"' not in s


def test_approval_survives_a_restart(client):
    sid = paste(client)
    approve(client, sid)
    main.APPROVED.clear()  # the process restarts: memory is empty
    main.load_approvals()
    assert main.is_approved(sid)


def test_changed_summary_text_loses_its_approval(client):
    sid = paste(client)
    approve(client, sid)
    main.PASTED[sid] = TEXT.replace("500 mg", "1000 mg")
    main.APPROVED.clear()
    main.load_approvals()
    assert not main.is_approved(sid)


def test_every_approval_is_logged(client):
    sid = paste(client)
    approve(client, sid)
    rows = [json.loads(x) for x in main.APPROVAL_LOG.read_text(encoding="utf-8").splitlines()]
    assert rows[-1]["summary_id"] == sid and rows[-1]["reviewer"] == "demo"  # demo mode: no PIN list
    assert rows[-1]["approved"] is True


def test_edit_and_rerun_makes_a_new_plan_from_the_corrected_text(client):
    sid = paste(client)
    fixed = TEXT.replace("x 1/12", "x 2/12")
    r = client.post(f"/review/{sid}/edit", data={"text": fixed}, follow_redirects=False)
    new = r.headers["location"].rsplit("/", 1)[1]
    assert new != sid
    assert main._result(new).plan.medicines[0].duration_days == 60
    assert not main.is_approved(new)  # an edited plan is reviewed again
    page = client.get(f"/review/{new}").text
    assert f"Edited from {sid}" in page
    log = [json.loads(x) for x in main.APPROVAL_LOG.read_text(encoding="utf-8").splitlines()]
    assert log[-1]["action"] == "edit" and log[-1]["from"] == sid


def test_edit_needs_the_reviewer_pin(client):
    reviewers.add("4821")
    client.post("/login", data={"pin": "4821"})
    sid = paste(client)
    for pin in ("", "1111"):
        r = client.post(f"/review/{sid}/edit", data={"text": TEXT, "pin": pin}, follow_redirects=False)
        assert r.status_code == 403
    r = client.post(f"/review/{sid}/edit", data={"text": TEXT, "pin": "4821"}, follow_redirects=False)
    assert r.status_code == 303


def test_hindi_sheet_explains_when_no_hindi_voice_is_installed(client):
    sid = paste(client)
    approve(client, sid)
    s = client.get(f"/sheet/{sid}?lang=hi").text
    assert 'id="novoice"' in s and "Hindi voice" in s


ADVICE_TEXT = (
    TEXT
    + """
ADVICE:
  Diet: Diabetic diet, no sweets
  Activity: Walk 30 minutes daily
REVIEW SOS IF:
- Sugar below 70 mg/dL
"""
)


def test_the_sheet_is_one_page_with_the_safety_parts_and_the_advice(client):
    """2026-12-18, user: the fridge sheet is one page. Everything is on it: nothing moved to a back page."""
    sid = paste(client, ADVICE_TEXT)
    approve(client, sid)
    for lang in ("en", "hi"):
        s = client.get(f"/sheet/{sid}?lang={lang}").text
        assert s.count('<article class="sheet') == 1 and '<div class="back">' not in s
        page = s.split('<article class="sheet')[1].split("</article>")[0]
        assert "Metformin" in page and 'class="homeadvice"' in page
        if lang == "en":
            for part in (
                "Sugar below 70",
                "10 April 2026",
                "Walk 30 minutes",
            ):  # visit date as people write it
                assert part in page


def test_the_sheet_has_morning_afternoon_and_night_columns(client):
    sid = paste(client, ADVICE_TEXT)
    approve(client, sid)
    en = client.get(f"/sheet/{sid}?lang=en").text
    hi = client.get(f"/sheet/{sid}?lang=hi").text
    for word in ("Morning", "Afternoon", "Night"):
        assert f"<div>{word}</div>" in en
    for word in ("सुबह", "दोपहर", "रात"):
        assert f"<div>{word}</div>" in hi


def test_readability_score_is_shown_on_the_review_page_and_the_sheet(client):
    sid = paste(client, ADVICE_TEXT)
    review = client.get(f"/review/{sid}").text
    assert (
        "Readability score:" in review and "Flesch-Kincaid grade" in review and "Class 8 or below" in review
    )
    approve(client, sid)
    for lang in ("hi", "en"):
        sheet = client.get(f"/sheet/{sid}?lang={lang}").text
        assert "Readability score:" in sheet
        front = sheet.split('<article class="sheet"')[1]
        assert "Readability score:" not in front  # staff information: never printed on the patient's sheet


def test_hindi_font_is_bundled_and_served_offline(client):
    font = client.get("/static/fonts/NotoSansDevanagari.woff2")
    assert font.status_code == 200 and font.content[:4] == b"wOF2"
    css = client.get("/static/style.css").text
    assert "/static/fonts/NotoSansDevanagari.woff2" in css and "fonts.googleapis" not in css
    assert (
        "font-style: italic" not in css.split(".whenwords", 1)[1].split("}", 1)[0]
    )  # Hindi is never slanted
