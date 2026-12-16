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


@pytest.fixture()
def client():
    main.APPROVED.clear()
    return TestClient(main.app)


def _paste(client) -> str:
    r = client.post("/paste", data={"text": PASTE}, follow_redirects=False)
    assert r.status_code == 303
    return r.headers["location"].rsplit("/", 1)[1]


def test_index(client):
    r = client.get("/")
    assert r.status_code == 200 and "Paste a summary" in r.text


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
    client.post(f"/review/{sid}/approve", data={"plan": "on"})
    for lang in ("en", "hi"):
        r = client.get(f"/sheet/{sid}?lang={lang}")
        assert r.status_code == 200 and "Pantoprazole" in r.text and "40 mg" in r.text
    assert "speechSynthesis" in r.text and "hi-IN" in r.text
    assert "तुरंत अस्पताल जाएँ" in r.text


def test_week_page(client):
    sid = _paste(client)
    client.post(f"/review/{sid}/approve", data={"plan": "on"})
    r = client.get(f"/week/{sid}?lang=en")
    assert r.status_code == 200 and "Pantoprazole" in r.text
    assert "Take only when needed" in r.text and "Paracetamol" in r.text  # SOS listed separately


def test_unknown_id_is_404(client):
    assert client.get("/review/H2S-DOESNOTEXIST").status_code == 404


@pytest.mark.skipif(not config.SUMMARIES_JSONL.exists(), reason="official pack not present")
def test_pack_summary_end_to_end(client):
    sid = config.load_split_ids("dev")[0]
    assert client.get(f"/review/{sid}").status_code == 200
    client.post(f"/review/{sid}/approve", data={"plan": "on"})
    res = main._result(sid)
    keys = {it.key: "on" for it in main.views.review_items(res)} | {"plan": "on"}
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
    client.post(f"/review/{sid}/approve", data={"plan": "on"})  # sign-off without ticking the items
    assert "NOT YET APPROVED" in client.get(f"/sheet/{sid}?lang=en").text
    client.post(f"/review/{sid}/approve", data={it.key: "on" for it in items} | {"plan": "on"})
    assert "Pantoprazole" in client.get(f"/sheet/{sid}?lang=en").text
