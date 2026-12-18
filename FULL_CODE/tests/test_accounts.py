"""Staff accounts: username + password sign-in, a personal approval PIN, the admin page, first-start setup;
reviewers correcting machine Hindi."""

import json

import pytest

pytest.importorskip("fastapi")
from _staff import PASSWORD, sign_in  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import accounts, main  # noqa: E402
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


# ---- the accounts themselves


def test_password_and_pin_are_stored_hashed():
    uid = accounts.add("Dr.Rao", "s3cret-pass", "doctor", "4821")
    raw = accounts.ACCOUNTS_PATH.read_text(encoding="utf-8")
    assert "s3cret-pass" not in raw and "4821" not in raw
    assert uid.startswith("U-") and accounts.get(uid)["username"] == "dr.rao"  # usernames are lower case
    assert accounts.sign_in("DR.RAO", "s3cret-pass") == (uid, "")
    assert accounts.sign_in("dr.rao", "wrong-pass") == (None, "password")
    assert accounts.sign_in("nobody", "s3cret-pass") == (
        None,
        "password",
    )  # the same answer: no username probing
    assert accounts.pin_ok(uid, "4821") == (True, "")
    assert accounts.pin_ok(uid, "0000") == (False, "pin")


@pytest.mark.parametrize(
    ("username", "password", "role", "pin"),
    [
        ("ab", "long-enough", "doctor", "4821"),  # username too short
        ("dr rao", "long-enough", "doctor", "4821"),  # space
        ("dr.rao", "short", "doctor", "4821"),  # password too short
        ("dr.rao", "long-enough", "surgeon", "4821"),  # no such role
        ("dr.rao", "long-enough", "nurse", "12"),  # PIN too short
        ("dr.rao", "long-enough", "nurse", "abcd"),  # PIN not digits
        ("dr.rao", "pass-4821-x", "nurse", "4821"),  # PIN inside the password
    ],
)
def test_bad_accounts_are_refused(username, password, role, pin):
    with pytest.raises(ValueError):
        accounts.add(username, password, role, pin)


def test_usernames_are_unique_and_the_last_admin_stays():
    admin = accounts.add("admin", "long-enough", "admin", "1111")
    with pytest.raises(ValueError):
        accounts.add("ADMIN", "other-pass", "nurse", "2222")
    assert not accounts.remove(admin)  # nobody could manage accounts then
    nurse = accounts.add("nurse.a", "long-enough", "nurse", "2222")
    assert accounts.remove(nurse) and accounts.get(nurse) is None


def test_five_wrong_passwords_lock_sign_in():
    accounts.add("dr.rao", "long-enough", "doctor", "4821")
    for _ in range(accounts.MAX_FAILS):
        assert accounts.sign_in("dr.rao", "nope", "browser-1")[1] == "password"
    assert accounts.sign_in("dr.rao", "long-enough", "browser-1") == (
        None,
        "locked",
    )  # even the right one, for now
    assert accounts.sign_in("dr.rao", "long-enough", "browser-2")[1] == ""  # another browser is not locked


def test_the_render_secret_round_trip_keeps_hashes_only():
    accounts.add("admin", "long-enough", "admin", "1111")
    accounts.add("nurse.a", "nurse-pass-1", "nurse", "2222")
    value = accounts.export()
    assert "long-enough" not in value and "nurse-pass-1" not in value
    accounts.ACCOUNTS_PATH.unlink()  # a restart on Render: the disk is empty again
    assert accounts.from_env(value) == 2
    assert accounts.from_env(value) == 0  # already there
    assert accounts.sign_in("nurse.a", "nurse-pass-1")[1] == ""
    assert accounts.from_env("not base64 at all!") == 0


# ---- the app: login is always the first page


@pytest.fixture()
def secured(monkeypatch):
    """No demo mode: the app as it runs with demo mode turned off."""
    monkeypatch.setenv("CARESETU_DEMO", "0")


def login(client, username="dr.test", password=PASSWORD, next="/"):
    return client.post(
        "/login", data={"username": username, "password": password, "next": next}, follow_redirects=False
    )


def test_staff_pages_need_a_sign_in(client):
    accounts.add("dr.test", PASSWORD, "doctor", "4821")
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    assert client.post("/paste", data={"text": TEXT}, follow_redirects=False).status_code == 401
    assert client.post("/upload", data={"text": TEXT}, follow_redirects=False).status_code == 401
    page = client.get("/login").text
    assert 'name="username"' in page and 'name="password"' in page
    r = login(client, password="wrong-password")
    assert "msg=password" in r.headers["location"] and main.SESSION_COOKIE not in client.cookies
    assert "Wrong username or password" in client.get(r.headers["location"]).text
    r = login(client)
    assert r.status_code == 303 and r.headers["location"] == "/"
    page = client.get("/").text
    assert "Upload a discharge summary" in page and "dr.test · doctor" in page
    log = main.APPROVAL_LOG.read_text(encoding="utf-8")
    assert '"sign_in_refused"' in log and "wrong-password" not in log and PASSWORD not in log
    review = client.post("/paste", data={"text": TEXT}).text  # signed in: the stepper names both steps
    assert "Signed in" in review and "Review &amp; approve (PIN)" in review


def test_fresh_copy_opens_with_no_sign_in_on_this_computer(client, monkeypatch):
    """A judge's fresh copy: no accounts and no CARESETU_DEMO set, so no login page and no PIN."""
    monkeypatch.delenv("CARESETU_DEMO", raising=False)
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 200 and "Upload a discharge summary" in r.text
    assert client.get("/login", follow_redirects=False).headers["location"] == "/"
    review = client.post("/paste", data={"text": TEXT}).text
    assert "Signed in" not in review and "(PIN)" not in review and "Review &amp; approve" in review
    accounts.add("dr.test", PASSWORD, "doctor", "4821")  # once an account exists, sign-in is back
    assert client.get("/", follow_redirects=False).headers["location"].startswith("/login")


def test_no_accounts_this_computer_goes_to_first_start_setup(client, secured):
    r = client.get("/", follow_redirects=False)
    assert r.headers["location"].startswith("/login")
    assert client.get("/login", follow_redirects=False).headers["location"] == "/setup"
    assert "make the admin account" in client.get("/setup").text
    r = client.post(
        "/setup",
        data={"username": "admin", "password": "admin-pass-1", "password2": "admin-pass-2", "pin": "1111"},
        follow_redirects=False,
    )
    assert "error=" in r.headers["location"] and not accounts.enabled()  # the passwords differ
    r = client.post(
        "/setup",
        data={"username": "admin", "password": "admin-pass-1", "password2": "admin-pass-1", "pin": "1111"},
        follow_redirects=False,
    )
    assert (
        r.headers["location"] == "/admin" and accounts.get(accounts.by_username("admin"))["role"] == "admin"
    )
    assert "Staff accounts" in client.get("/admin").text  # signed in as the admin
    assert client.get("/setup", follow_redirects=False).headers["location"] == "/login"  # gone once made


def test_no_accounts_a_server_is_closed_and_has_no_setup(client, secured):
    visitor = TestClient(main.app, client=("203.0.113.9", 50000))
    xff = {"X-Forwarded-For": "203.0.113.9"}
    assert visitor.get("/", headers=xff, follow_redirects=False).status_code == 403
    assert visitor.get("/setup", headers=xff, follow_redirects=False).headers["location"] == "/login"
    data = {"username": "x.admin", "password": "long-enough", "password2": "long-enough", "pin": "1111"}
    visitor.post("/setup", data=data, headers=xff)
    assert not accounts.enabled()  # nobody on the internet can claim the first admin
    assert "No staff accounts are set up" in visitor.get("/login", headers=xff).text


def test_a_forged_or_old_sign_in_cookie_is_refused(client):
    uid = accounts.add("dr.test", PASSWORD, "doctor", "4821")
    client.cookies.set(main.SESSION_COOKIE, f"{uid}|9999999999|forged")
    assert client.get("/", follow_redirects=False).status_code == 303
    login(client)
    assert client.get("/").status_code == 200
    accounts.add("admin", "long-enough", "admin", "1111")
    assert accounts.remove(uid)  # a removed account signs that browser out
    assert client.get("/", follow_redirects=False).status_code == 303


def test_login_never_redirects_to_another_site(client):
    accounts.add("dr.test", PASSWORD, "doctor", "4821")
    assert login(client, next="//evil.example").headers["location"] == "/"


def test_approval_needs_your_own_pin(client):
    uid = sign_in(client, pin="4821")
    accounts.add("nurse.b", "nurse-pass-1", "nurse", "7391")
    sid = paste(client)
    page = client.get(f"/review/{sid}").text
    assert 'name="pin"' in page and "Demo mode" not in page and "approval PIN" in page
    for wrong in ("9999", "7391"):  # a wrong PIN, and another person's PIN
        r = approve(client, sid, pin=wrong)
        assert r.headers["location"].endswith("error=reviewer-pin")
        assert not main.is_approved(sid)
    r = approve(client, sid, pin="4821")
    assert main.is_approved(sid)
    assert main.APPROVAL_INFO[sid]["reviewer"] == uid  # a random id, never the username
    log = main.APPROVAL_LOG.read_text(encoding="utf-8")
    assert '"pin_refused"' in log and "9999" not in log and "7391" not in log and "dr.test" not in log


def test_edit_and_hindi_need_the_pin_too(client):
    sign_in(client, pin="4821")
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


def test_sign_in_ends_when_the_browser_closes_or_after_30_idle_minutes(client, monkeypatch):
    accounts.add("dr.test", PASSWORD, "doctor", "4821")
    r = login(client)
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


def test_sign_out_goes_back_to_the_login_page(client):
    sign_in(client)
    page = client.get("/").text
    assert 'action="/logout"' in page and "Sign out" in page and 'href="/admin"' not in page  # not an admin
    r = client.post("/logout", follow_redirects=False)
    assert r.headers["location"] == "/login?msg=out"
    assert "Signed out" in client.get("/login?msg=out").text
    assert client.get("/", follow_redirects=False).status_code == 303
    assert "Sign out" not in client.get("/login").text


def test_demo_mode_has_no_sign_out_button(client):
    assert "Sign out" not in client.get("/").text


# ---- the admin page


def test_only_an_admin_opens_the_admin_page(client):
    sign_in(client, role="nurse")
    assert client.get("/admin").status_code == 403
    assert client.post("/admin/add", data={}).status_code == 403


def test_admin_adds_and_removes_accounts_with_their_pin(client):
    me = sign_in(client, username="admin", role="admin", pin="1111")
    page = client.get("/admin").text
    assert 'href="/admin"' in page and "CARESETU_ACCOUNTS" in page
    add = {"username": "dr.new", "password": "new-pass-1", "role": "doctor", "pin": "5555"}
    r = client.post("/admin/add", data={**add, "admin_pin": "9999"}, follow_redirects=False)
    assert r.headers["location"] == "/admin?msg=pin" and not accounts.by_username("dr.new")
    r = client.post("/admin/add", data={**add, "admin_pin": "1111"}, follow_redirects=False)
    assert r.headers["location"] == "/admin?msg=added"
    new = accounts.by_username("dr.new")
    assert accounts.sign_in("dr.new", "new-pass-1")[0] == new
    page = client.get("/admin").text
    assert "dr.new" in page and "new-pass-1" not in page and "5555" not in page
    r = client.post("/admin/add", data={**add, "admin_pin": "1111"}, follow_redirects=False)
    assert "taken" in client.get(r.headers["location"]).text
    r = client.post("/admin/remove", data={"account": me, "admin_pin": "1111"}, follow_redirects=False)
    assert r.headers["location"] == "/admin?msg=self" and accounts.get(me)
    r = client.post("/admin/remove", data={"account": new, "admin_pin": "1111"}, follow_redirects=False)
    assert r.headers["location"] == "/admin?msg=removed" and accounts.get(new) is None
    log = main.APPROVAL_LOG.read_text(encoding="utf-8")
    assert '"account_added"' in log and '"account_removed"' in log and "new-pass-1" not in log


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
