"""Reviewer list with PINs (who may approve, save Hindi or edit); reviewers correcting machine Hindi."""

import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import main, reviewers  # noqa: E402
from caresetu import mt_hi  # noqa: E402
from caresetu import phrases_hi as P  # noqa: E402

NEW_ADVICE = "Check blood sugar before breakfast and at bedtime daily"
MACHINE = "हर दिन नाश्ते से पहले और सोने से पहले ब्लड शुगर जांचें"
FIXED = "रोज़ नाश्ते से पहले और रात को सोने से पहले खून में शुगर जाँचें"
TEXT = f"""DISCHARGE MEDICATIONS:
1. Tab. Metformin 500 mg BD after food x 1/12

ADVICE:
- {NEW_ADVICE}

FOLLOW UP:
- Medicine OPD on 2026-04-10
"""


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "APPROVALS_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(main, "APPROVAL_LOG", tmp_path / "approvals_log.jsonl")
    monkeypatch.setattr(main, "HINDI_MEMORY_PATH", tmp_path / "hindi_memory.json")
    monkeypatch.setattr(P, "LEARNED", {})
    # a fake offline translator: the line with no known Hindi gets machine Hindi
    monkeypatch.setattr(mt_hi, "translate", lambda lines: {s: MACHINE for s in lines if s == NEW_ADVICE})
    main.APPROVED.clear()
    main.PASTED.clear()
    main._result_cached.cache_clear()
    yield TestClient(main.app)
    main._result_cached.cache_clear()


def paste(client) -> str:
    r = client.post("/paste", data={"text": TEXT}, follow_redirects=False)
    return r.headers["location"].rsplit("/", 1)[1]


def approve(client, sid, **form):
    keys = {it.key: "on" for it in main.views.review_items(main._result(sid))}
    return client.post(f"/review/{sid}/approve", data={**keys, "plan": "on", **form}, follow_redirects=False)


# ---- the reviewer list itself


def test_pin_is_stored_hashed_and_checked():
    reviewers.add("Dr. A. Sharma", "4821")
    raw = reviewers.REVIEWERS_PATH.read_text(encoding="utf-8")
    assert "4821" not in raw
    assert reviewers.check("dr. a.  sharma", "4821") == ("Dr. A. Sharma", "")  # name as listed
    assert reviewers.check("Dr. A. Sharma", "0000") == (None, "pin")
    assert reviewers.check("Somebody Else", "4821") == (None, "unknown")
    assert reviewers.check("", "4821") == (None, "name")


@pytest.mark.parametrize("pin", ["", "123", "abcd", "123456789", "12 34"])
def test_pin_must_be_4_to_8_digits(pin):
    with pytest.raises(ValueError):
        reviewers.add("Dr. B", pin)


def test_five_wrong_pins_lock_the_name():
    reviewers.add("Dr. A. Sharma", "4821")
    for _ in range(reviewers.MAX_FAILS):
        assert reviewers.check("Dr. A. Sharma", "1111")[1] == "pin"
    assert reviewers.check("Dr. A. Sharma", "4821") == (None, "locked")  # even the right PIN, for now


def test_no_list_is_demo_mode():
    assert not reviewers.enabled()
    assert reviewers.check("Anyone", "") == ("Anyone", "")


# ---- the app with a reviewer list


def test_approval_needs_the_right_pin(client):
    reviewers.add("Dr. A. Sharma", "4821")
    sid = paste(client)
    page = client.get(f"/review/{sid}").text
    assert 'name="pin"' in page and "Demo mode" not in page
    r = approve(client, sid, reviewer="Dr. A. Sharma", pin="9999")
    assert r.headers["location"].endswith("error=reviewer-pin")
    assert not main.is_approved(sid)
    r = approve(client, sid, reviewer="Nobody", pin="4821")
    assert r.headers["location"].endswith("error=reviewer-unknown")
    approve(client, sid, reviewer="dr. a. sharma", pin="4821")
    assert main.is_approved(sid)
    assert main.APPROVAL_INFO[sid]["reviewer"] == "Dr. A. Sharma"
    log = main.APPROVAL_LOG.read_text(encoding="utf-8")
    assert '"reviewer_refused"' in log and "9999" not in log  # refusals logged, never the PIN


def test_edit_and_hindi_need_the_pin_too(client):
    reviewers.add("Dr. A. Sharma", "4821")
    sid = paste(client)
    r = client.post(f"/review/{sid}/edit", data={"text": TEXT, "reviewer": "Dr. A. Sharma", "pin": "1"})
    assert r.status_code == 403
    r = client.post(
        f"/review/{sid}/hindi",
        data={"en_m0": NEW_ADVICE, "hi_m0": FIXED, "reviewer": "Dr. A. Sharma", "pin": "0000"},
        follow_redirects=False,
    )
    assert r.headers["location"].endswith("error=reviewer-pin")
    assert not P.LEARNED


def test_demo_mode_says_names_are_not_checked(client):
    sid = paste(client)
    page = client.get(f"/review/{sid}").text
    assert "Demo mode" in page and 'name="pin"' not in page
    approve(client, sid, reviewer="Any Name")
    assert main.is_approved(sid)


# ---- correcting a machine-made Hindi line


def test_reviewer_corrects_a_machine_line(client):
    sid = paste(client)
    assert main._result(sid).plan.machine_hi == {NEW_ADVICE: MACHINE}
    page = client.get(f"/review/{sid}").text
    assert f'value="{MACHINE}"' in page  # the box is filled with the machine Hindi
    approve(client, sid, reviewer="Dr. X")
    client.post(f"/review/{sid}/hindi", data={"en_m0": NEW_ADVICE, "hi_m0": FIXED, "reviewer": "Dr. X"})
    res = main._result(sid)
    assert FIXED in res.line["translation"]["text"]
    assert MACHINE not in res.line["translation"]["text"]
    assert res.plan.machine_hi == {}  # the line is no longer machine Hindi
    assert not main.is_approved(sid)  # the Hindi changed: approve again
    saved = json.loads(main.HINDI_MEMORY_PATH.read_text(encoding="utf-8"))
    (rec,) = saved.values()
    assert rec["reviewer"] == "Dr. X" and rec["replaces_machine"] == MACHINE
    assert '"hindi_correction"' in main.APPROVAL_LOG.read_text(encoding="utf-8")


def test_unchanged_machine_line_is_not_saved(client):
    sid = paste(client)
    client.post(f"/review/{sid}/hindi", data={"en_m0": NEW_ADVICE, "hi_m0": MACHINE, "reviewer": "Dr. X"})
    assert not main.HINDI_MEMORY_PATH.exists()
    assert main._result(sid).plan.machine_hi == {NEW_ADVICE: MACHINE}


@pytest.mark.parametrize(
    ("hi", "error"),
    [("Check sugar daily", "hindi-script"), ("दिन में 2 बार शुगर जाँचें", "hindi-numbers")],
)
def test_a_wrong_correction_is_refused(client, hi, error):
    sid = paste(client)
    r = client.post(
        f"/review/{sid}/hindi",
        data={"en_m0": NEW_ADVICE, "hi_m0": hi, "reviewer": "Dr. X"},
        follow_redirects=False,
    )
    assert r.headers["location"].endswith(f"error={error}")
    assert not P.LEARNED


def test_a_line_not_in_this_plan_cannot_be_saved(client):
    sid = paste(client)
    client.post(
        f"/review/{sid}/hindi", data={"en_m0": "Take 10 tablets now", "hi_m0": FIXED, "reviewer": "Dr. X"}
    )
    assert not P.LEARNED
