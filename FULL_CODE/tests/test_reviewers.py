"""Reviewer PINs, PIN only (sign-in, approve, save Hindi, edit); reviewers correcting machine Hindi."""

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


# ---- the reviewer PIN list itself (PIN only: no names anywhere)


def test_pin_is_stored_hashed_with_no_name():
    rid = reviewers.add("4821")
    raw = reviewers.REVIEWERS_PATH.read_text(encoding="utf-8")
    assert "4821" not in raw and '"name"' not in raw
    assert rid.startswith("R-") and rid in raw
    assert reviewers.check("4821") == (rid, "")
    assert reviewers.check("0000") == (None, "pin")
    assert reviewers.check("") == (None, "pin")


@pytest.mark.parametrize("pin", ["", "123", "abcd", "123456789", "12 34"])
def test_pin_must_be_4_to_8_digits(pin):
    with pytest.raises(ValueError):
        reviewers.add(pin)


def test_two_reviewers_never_share_a_pin():
    reviewers.add("4821")
    with pytest.raises(ValueError):
        reviewers.add("4821")


def test_five_wrong_pins_lock_pin_entry():
    reviewers.add("4821")
    for _ in range(reviewers.MAX_FAILS):
        assert reviewers.check("1111", "browser-1")[1] == "pin"
    assert reviewers.check("4821", "browser-1") == (None, "locked")  # even the right PIN, for now


def test_no_list_is_demo_mode():
    assert not reviewers.enabled()
    assert reviewers.check("") == ("demo", "")


def test_an_old_list_with_names_forgets_them_and_keeps_the_pins():
    reviewers.REVIEWERS_PATH.parent.mkdir(parents=True, exist_ok=True)
    salt = bytes(16)
    old = {
        "dr. a. sharma": {
            "name": "Dr. A. Sharma",
            "salt": salt.hex(),
            "iterations": 1000,
            "hash": reviewers._hash("4821", salt, 1000),
        }
    }
    reviewers.REVIEWERS_PATH.write_text(json.dumps(old), encoding="utf-8")
    assert reviewers.forget_names()
    raw = reviewers.REVIEWERS_PATH.read_text(encoding="utf-8")
    assert "Sharma" not in raw and "sharma" not in raw
    rid, why = reviewers.check("4821")
    assert why == "" and rid.startswith("R-")


def test_secret_takes_bare_pins_and_ignores_old_names():
    assert reviewers.from_env("2580; Dr. Meena=7391; bad; 12") == 2
    assert reviewers.from_env("2580; 7391") == 0  # already listed
    raw = reviewers.REVIEWERS_PATH.read_text(encoding="utf-8")
    assert "Meena" not in raw
    assert reviewers.check("7391")[1] == "" and reviewers.check("2580")[1] == ""


# ---- the app with a reviewer PIN list: sign in with the PIN, then the PIN again to sign an approval


def login(client, pin):
    return client.post("/login", data={"pin": pin, "next": "/"}, follow_redirects=False)


def test_staff_pages_need_the_pin_sign_in(client):
    reviewers.add("4821")
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    assert client.post("/paste", data={"text": TEXT}, follow_redirects=False).status_code == 401
    page = client.get("/login").text
    assert 'name="pin"' in page and 'name="reviewer"' not in page and "name is asked" in page
    r = login(client, "9999")
    assert "msg=pin" in r.headers["location"] and main.SESSION_COOKIE not in client.cookies
    r = login(client, "4821")
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert client.get("/").status_code == 200
    log = main.APPROVAL_LOG.read_text(encoding="utf-8")
    assert '"sign_in_refused"' in log and "9999" not in log and "4821" not in log


def test_a_forged_or_old_sign_in_cookie_is_refused(client):
    rid = reviewers.add("4821")
    client.cookies.set(main.SESSION_COOKIE, f"{rid}|9999999999|forged")
    assert client.get("/", follow_redirects=False).status_code == 303
    login(client, "4821")
    assert client.get("/").status_code == 200
    reviewers.remove("4821")  # a removed PIN signs that browser out
    reviewers.add("5555")
    assert client.get("/", follow_redirects=False).status_code == 303


def test_login_never_redirects_to_another_site(client):
    reviewers.add("4821")
    r = client.post("/login", data={"pin": "4821", "next": "//evil.example"}, follow_redirects=False)
    assert r.headers["location"] == "/"


def test_approval_needs_the_right_pin(client):
    rid = reviewers.add("4821")
    login(client, "4821")
    sid = paste(client)
    page = client.get(f"/review/{sid}").text
    assert 'name="pin"' in page and 'name="reviewer"' not in page and "Demo mode" not in page
    r = approve(client, sid, pin="9999")
    assert r.headers["location"].endswith("error=reviewer-pin")
    assert not main.is_approved(sid)
    approve(client, sid, pin="4821")
    assert main.is_approved(sid)
    assert main.APPROVAL_INFO[sid]["reviewer"] == rid  # a random id, never a name
    log = main.APPROVAL_LOG.read_text(encoding="utf-8")
    assert '"pin_refused"' in log and "9999" not in log  # refusals logged, never the PIN


def test_edit_and_hindi_need_the_pin_too(client):
    reviewers.add("4821")
    login(client, "4821")
    sid = paste(client)
    r = client.post(f"/review/{sid}/edit", data={"text": TEXT, "pin": "1"})
    assert r.status_code == 403
    r = client.post(
        f"/review/{sid}/hindi",
        data={"en_m0": NEW_ADVICE, "hi_m0": FIXED, "pin": "0000"},
        follow_redirects=False,
    )
    assert r.headers["location"].endswith("error=reviewer-pin")
    assert not P.LEARNED


def test_demo_mode_asks_no_pin(client):
    sid = paste(client)
    page = client.get(f"/review/{sid}").text
    assert "Demo mode" in page and 'name="pin"' not in page and 'name="reviewer"' not in page
    approve(client, sid)
    assert main.is_approved(sid)


def test_saved_names_are_dropped_from_approvals_and_links(client, tmp_path, monkeypatch):
    from app import share

    monkeypatch.setattr(share, "LINKS_PATH", tmp_path / "share_links.json")
    main.APPROVALS_PATH.write_text(json.dumps({"X": {"reviewer": "Dr. Old Name", "keys": ["plan"]}}))
    share._save({"secret": "00" * 32, "links": {"t": {"sid": "X", "reviewer": "Dr. Old Name", "code": None}}})
    main.forget_saved_names()
    assert "Old Name" not in main.APPROVALS_PATH.read_text(encoding="utf-8")
    assert "Old Name" not in share.LINKS_PATH.read_text(encoding="utf-8")
    assert json.loads(main.APPROVALS_PATH.read_text())["X"]["keys"] == ["plan"]  # the entry itself is kept


# ---- correcting a machine-made Hindi line


def test_reviewer_corrects_a_machine_line(client):
    sid = paste(client)
    assert main._result(sid).plan.machine_hi == {NEW_ADVICE: MACHINE}
    page = client.get(f"/review/{sid}").text
    assert f'value="{MACHINE}"' in page  # the box is filled with the machine Hindi
    approve(client, sid)
    client.post(f"/review/{sid}/hindi", data={"en_m0": NEW_ADVICE, "hi_m0": FIXED})
    res = main._result(sid)
    assert FIXED in res.line["translation"]["text"]
    assert MACHINE not in res.line["translation"]["text"]
    assert res.plan.machine_hi == {}  # the line is no longer machine Hindi
    assert not main.is_approved(sid)  # the Hindi changed: approve again
    saved = json.loads(main.HINDI_MEMORY_PATH.read_text(encoding="utf-8"))
    (rec,) = saved.values()
    assert rec["reviewer"] == "demo" and rec["replaces_machine"] == MACHINE  # demo mode: no PIN list
    assert '"hindi_correction"' in main.APPROVAL_LOG.read_text(encoding="utf-8")


def test_unchanged_machine_line_is_not_saved(client):
    sid = paste(client)
    client.post(f"/review/{sid}/hindi", data={"en_m0": NEW_ADVICE, "hi_m0": MACHINE})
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
        data={"en_m0": NEW_ADVICE, "hi_m0": hi},
        follow_redirects=False,
    )
    assert r.headers["location"].endswith(f"error={error}")
    assert not P.LEARNED


def test_a_line_not_in_this_plan_cannot_be_saved(client):
    sid = paste(client)
    client.post(f"/review/{sid}/hindi", data={"en_m0": "Take 10 tablets now", "hi_m0": FIXED})
    assert not P.LEARNED


def test_sign_in_ends_when_the_browser_closes_or_after_30_idle_minutes(client, monkeypatch):
    reviewers.add("4821")
    r = login(client, "4821")
    cookie = r.headers["set-cookie"]
    assert (
        main.SESSION_COOKIE in cookie and "max-age" not in cookie.lower() and "expires" not in cookie.lower()
    )
    assert client.get("/").status_code == 200
    now = main.time.time()
    monkeypatch.setattr(
        main.time, "time", lambda: now + 29 * 60
    )  # each page view starts the 30 minutes again
    assert client.get("/").status_code == 200
    monkeypatch.setattr(main.time, "time", lambda: now + 58 * 60)
    assert client.get("/").status_code == 200
    monkeypatch.setattr(main.time, "time", lambda: now + 90 * 60)  # 32 minutes with no click
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


def test_the_lock_button_goes_back_to_the_pin_page(client):
    reviewers.add("4821")
    login(client, "4821")
    page = client.get("/").text
    assert 'action="/logout"' in page and "Lock · PIN page" in page
    r = client.post("/logout", follow_redirects=False)
    assert r.headers["location"] == "/login?msg=out"
    assert "Type your PIN" in client.get("/login?msg=out").text
    assert client.get("/", follow_redirects=False).status_code == 303  # locked: the PIN again
    assert "Lock · PIN page" not in client.get("/login").text


def test_demo_mode_has_no_lock_button(client):
    assert "Lock · PIN page" not in client.get("/").text
