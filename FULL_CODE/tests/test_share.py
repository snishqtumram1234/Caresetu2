"""Family link + QR on the fridge sheet: random token, approved plans only, optional 4-digit code, no preview
for chat robots, staff pages closed to other devices or behind the PIN sign-in, the ElevenLabs voice only
after the patient's year of birth, offline copy with the audio inside."""

from __future__ import annotations

import json
import re

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import audio, main, reviewers, share  # noqa: E402
from caresetu import config  # noqa: E402

# the demo summary with a standard header, so that the engine reads the age (42) and the admission year (2026)
TEXT = (
    (config.FULL_CODE / "docs" / "demo_new_summary.txt")
    .read_text(encoding="utf-8")
    .replace(
        "DOA 08.06.2026  DOD 12.06.2026",
        "Name       : Sunita Rao                     Age/Sex  : 42 Y / F\n"
        "DOA        : 08/06/2026                     DOD      : 12/06/2026",
    )
)
YEAR = "1984"  # year of birth: 2026 - 42 (1983 is right too)
MP3 = b"ID3" + b"\x00" * 4000


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "APPROVALS_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(main, "APPROVAL_LOG", tmp_path / "approvals_log.jsonl")
    monkeypatch.setattr(share, "LINKS_PATH", tmp_path / "share_links.json")
    monkeypatch.setattr(main.mt_hi, "translate", lambda lines: {})
    monkeypatch.delenv("CARESETU_PUBLIC_URL", raising=False)
    share._FAILS.clear()
    main.APPROVED.clear()
    main.PASTED.clear()
    main._result_cached.cache_clear()
    yield TestClient(main.app)
    main._result_cached.cache_clear()


def approved_sid(client) -> str:
    r = client.post("/paste", data={"text": TEXT}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    keys = {it.key: "on" for it in main.views.review_items(main._result(sid))}
    client.post(f"/review/{sid}/approve", data={**keys, "plan": "on"})
    assert main.is_approved(sid)
    return sid


def act(client, sid, action, **form):
    data = {"action": action, "lang": "hi", **form}
    return client.post(f"/sheet/{sid}/share", data=data, follow_redirects=False)


def token_of(sid) -> str:
    return share.for_summary(sid, main._sha(main._text(sid)))[0]


def test_link_needs_an_approved_plan_and_the_reviewer_pin(client):
    r = client.post("/paste", data={"text": TEXT}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    assert act(client, sid, "create").headers["location"].endswith("share=not-approved")
    sid = approved_sid(client)
    reviewers.add("2580")
    client.post("/login", data={"pin": "2580"})
    assert act(client, sid, "create", pin="1111").headers["location"].endswith("share=reviewer-pin")
    assert act(client, sid, "create", pin="").headers["location"].endswith("share=reviewer-pin")
    assert share.for_summary(sid, main._sha(main._text(sid))) is None


def test_token_is_random_and_holds_no_id_or_name(client):
    sid = approved_sid(client)
    act(client, sid, "create")
    t1 = token_of(sid)
    act(client, sid, "create")
    t2 = token_of(sid)
    assert t1 != t2 and len(t1) >= 22 and re.fullmatch(r"[A-Za-z0-9_-]+", t1)
    assert sid not in t1 and "Sunita" not in t1
    assert client.get(f"/f/{t1}").status_code == 404  # a new link stops the old one
    assert client.get(f"/f/{t2}").status_code == 200


def test_qr_is_printed_on_the_sheet_and_opens_the_family_view(client):
    sid = approved_sid(client)
    act(client, sid, "create")
    token = token_of(sid)
    sheet = client.get(f"/sheet/{sid}?lang=hi").text
    page = sheet.split('<article class="sheet"')[1].split("</article>")[0]
    assert 'class="qr"' in page and "<svg" in page.split('class="qr"')[1]
    assert f"/f/{token}" in sheet
    fam = client.get(f"/f/{token}")
    assert fam.status_code == 200 and "Cefuroxime" in fam.text
    assert "Review &amp; tick" not in fam.text and 'href="/"' not in fam.text  # no way into the staff app
    assert (
        'name="robots" content="noindex' in fam.text and 'name="referrer" content="no-referrer"' in fam.text
    )
    assert "noindex" in fam.headers["x-robots-tag"] and fam.headers["cache-control"] == "no-store"
    assert "og:" not in fam.text and "Sunita" not in fam.text.split("<title>")[1].split("</title>")[0]


def test_chat_preview_robots_get_no_plan(client):
    sid = approved_sid(client)
    act(client, sid, "create")
    token = token_of(sid)
    for ua in (
        "WhatsApp/2.23.20.0",
        "facebookexternalhit/1.1 Facebot Twitterbot/1.0",
        "TelegramBot (like TwitterBot)",
    ):
        r = client.get(f"/f/{token}", headers={"user-agent": ua})
        assert r.status_code == 200 and "Cefuroxime" not in r.text and "Sunita" not in r.text


def test_code_gate_lockout_and_toggle(client):
    sid = approved_sid(client)
    act(client, sid, "create", code="1958")
    token = token_of(sid)
    gate = client.get(f"/f/{token}")
    assert "Cefuroxime" not in gate.text and 'name="code"' in gate.text
    assert client.get(f"/f/{token}/audio").status_code == 404
    assert client.get(f"/f/{token}/offline").status_code == 404
    bad = client.post(f"/f/{token}/unlock", data={"code": "1111"})
    assert bad.status_code == 403 and "Cefuroxime" not in bad.text
    ok = client.post(f"/f/{token}/unlock", data={"code": "1958"}, follow_redirects=False)
    assert ok.status_code == 303
    assert "Cefuroxime" in client.get(f"/f/{token}").text  # the cookie now opens it
    raw = json.dumps(json.loads(share.LINKS_PATH.read_text(encoding="utf-8")))
    assert "1958" not in raw  # only a salted hash is kept
    assert "1958" not in (main.APPROVAL_LOG.read_text(encoding="utf-8"))
    act(client, sid, "code", code="2468")  # a new code: the old cookie no longer opens it
    assert "Cefuroxime" not in client.get(f"/f/{token}").text
    act(client, sid, "nocode")
    assert "Cefuroxime" in TestClient(main.app).get(f"/f/{token}").text  # code off: opens for anyone
    assert act(client, sid, "code", code="12a4").headers["location"].endswith("share=code-bad")


def test_five_wrong_codes_lock_the_link(client):
    sid = approved_sid(client)
    act(client, sid, "create", code="4321")
    token = token_of(sid)
    for _ in range(share.MAX_FAILS):
        client.post(f"/f/{token}/unlock", data={"code": "0000"})
    r = client.post(f"/f/{token}/unlock", data={"code": "4321"}, follow_redirects=False)
    assert r.status_code == 403  # locked even with the right code


def test_link_stops_when_the_plan_is_no_longer_approved_or_revoked(client):
    sid = approved_sid(client)
    act(client, sid, "create")
    token = token_of(sid)
    main.APPROVED[sid].discard("plan")  # e.g. a Hindi correction took the approval away
    gone = client.get(f"/f/{token}")
    assert gone.status_code == 404 and "Cefuroxime" not in gone.text
    main.APPROVED[sid].add("plan")
    assert client.get(f"/f/{token}").status_code == 200
    act(client, sid, "revoke")
    assert client.get(f"/f/{token}").status_code == 404


def test_staff_pages_answer_only_on_this_computer(client):
    sid = approved_sid(client)
    act(client, sid, "create")
    token = token_of(sid)
    phone = TestClient(main.app, client=("192.168.1.23", 50000))
    for path in (
        "/",
        f"/review/{sid}",
        f"/sheet/{sid}",
        f"/sheet/{sid}/offline",
        f"/audio/{sid}",
        "/samples",
    ):
        assert phone.get(path).status_code == 403
    assert phone.get(f"/f/{token}").status_code == 200
    assert phone.get("/static/style.css").status_code == 200


def test_offline_copy_has_everything_inside_with_the_audio(client):
    sid = approved_sid(client)
    text, problems = main.speech_hi.build(main.views.sheet_model(main._result(sid), "hi"))
    assert not problems
    p = audio.path_for(text, "cloud")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(MP3)
    r = client.get(f"/sheet/{sid}/offline?lang=hi")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    html = r.text
    assert "data:font/woff2;base64," in html and "data:audio/mpeg;base64," in html
    assert '<link rel="stylesheet"' not in html and 'src="/static' not in html and 'href="/' not in html
    assert "Cefuroxime" in html and 'name="robots" content="noindex' in html
    act(client, sid, "create")
    token = token_of(sid)
    fam = client.get(f"/f/{token}").text
    assert 'name="year"' in fam and f"/f/{token}/audio" not in fam  # the year of birth first
    assert client.get(f"/f/{token}/audio").status_code == 404
    assert "data:audio" not in client.get(f"/f/{token}/offline").text  # no audio in the copy either
    client.post(f"/f/{token}/listen", data={"year": YEAR, "lang": "hi"})
    fam = client.get(f"/f/{token}").text
    assert f"/f/{token}/audio?lang=hi" in fam  # the family hears the same audio
    assert client.get(f"/f/{token}/audio?lang=hi").content == MP3
    assert "data:audio/mpeg;base64," in client.get(f"/f/{token}/offline").text


def test_the_family_link_plays_the_elevenlabs_voice_only_after_the_year_of_birth(client):
    sid = approved_sid(client)
    act(client, sid, "create")
    token = token_of(sid)
    res = main._result(sid)
    for lang in ("hi", "en"):
        page = client.get(f"/f/{token}?lang={lang}").text
        assert 'id="speak"' not in page and "speechSynthesis.speak" not in page.split("speakBtn")[0]
        assert 'name="year"' not in page  # no voice made yet: no box to type into
    offline = audio.path_for(main._speech(res, "hi")[0], "offline")  # an offline (Piper) file is not played
    offline.parent.mkdir(parents=True, exist_ok=True)
    offline.write_bytes(b"RIFF" + b"\x00" * 4000)
    assert 'name="year"' not in client.get(f"/f/{token}?lang=hi").text
    for lang in ("hi", "en"):
        audio.path_for(main._speech(res, lang)[0], "cloud").write_bytes(MP3)
    page = client.get(f"/f/{token}?lang=en").text
    assert 'name="year"' in page and "year of birth" in page
    r = client.post(f"/f/{token}/listen", data={"year": "1990", "lang": "en"}, follow_redirects=True)
    assert (
        "यह मरीज़ के जन्म का साल नहीं है" in r.text and client.get(f"/f/{token}/audio?lang=en").status_code == 404
    )
    client.post(f"/f/{token}/listen", data={"year": "1983", "lang": "en"})  # either possible year works
    page = client.get(f"/f/{token}?lang=en").text
    assert f'src="/f/{token}/audio?lang=en"' in page and 'name="year"' not in page
    assert client.get(f"/f/{token}/audio?lang=en").content == MP3
    assert client.get(f"/f/{token}/audio?lang=hi").content == MP3
    other = TestClient(main.app)  # another phone with the same link must type the year itself
    assert other.get(f"/f/{token}/audio?lang=en").status_code == 404


def test_five_wrong_years_lock_the_family_audio(client):
    sid = approved_sid(client)
    act(client, sid, "create")
    token = token_of(sid)
    audio.AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    for lang in ("hi", "en"):
        audio.path_for(main._speech(main._result(sid), lang)[0], "cloud").write_bytes(MP3)
    for _ in range(5):
        client.post(f"/f/{token}/listen", data={"year": "1900", "lang": "hi"})
    r = client.post(f"/f/{token}/listen", data={"year": YEAR, "lang": "hi"}, follow_redirects=True)
    assert "wait 5 minutes" in r.text and client.get(f"/f/{token}/audio?lang=hi").status_code == 404


def test_listen_reads_the_checked_speech_text_not_the_display_text(client):
    sid = approved_sid(client)
    sheet = client.get(f"/sheet/{sid}?lang=hi").text
    text, _ = main.speech_hi.build(main.views.sheet_model(main._result(sid), "hi"))
    said = json.loads(sheet.split("const text = ")[1].split(";\n")[0])
    assert said == text  # exactly the checked speech text
    assert "पाँच सौ मिलीग्राम" in said and "Sunita" not in said  # numbers as words, no name


def test_qr_address_uses_the_wifi_address_not_localhost(monkeypatch):
    monkeypatch.delenv("CARESETU_PUBLIC_URL", raising=False)
    monkeypatch.setattr(share, "lan_ip", lambda: "192.168.1.5")
    assert share.base_url("http://localhost:8765/") == ("http://192.168.1.5:8765", "lan")
    monkeypatch.setenv("CARESETU_PUBLIC_URL", "http://10.0.0.2:9000/")
    assert share.base_url("http://localhost:8765/") == ("http://10.0.0.2:9000", "set")


def test_one_page_fit_never_prints_smaller_than_82_percent(client):
    """Long sheets print a little smaller to stay on one A4 page; the smallest step is 82 % (about 9 pt).
    If even that is too long the sheet prints on 2 pages: nothing is ever cut."""
    sid = approved_sid(client)
    sheet = client.get(f"/sheet/{sid}?lang=hi").text
    steps = json.loads(sheet.split("const STEPS = ")[1].split(";")[0])
    assert steps[0] == 1 and min(steps) == 0.82 and steps == sorted(steps, reverse=True)
    css = client.get("/static/style.css").text
    assert ".sheet { zoom: var(--fit, 1); }" in css
    assert "@media screen and (max-width: 767px)" in css  # phone rules never reach the printed A4 page


def test_a_tunnel_or_proxy_is_never_this_computer(client):
    """A tunnel delivers outside visitors from 127.0.0.1; its forwarding header marks them as outside."""
    assert client.get("/").status_code == 200
    for header in ("X-Forwarded-For", "Forwarded", "CF-Connecting-IP", "X-Real-IP"):
        r = client.get("/", headers={header: "203.0.113.9"})
        assert r.status_code == 403, header


def test_hosted_server_staff_pages_need_the_pin_sign_in(client, monkeypatch):
    sid = approved_sid(client)
    act(client, sid, "create")
    token = token_of(sid)
    reviewers.from_env("2580")  # the CARESETU_REVIEWERS secret on Render
    visitor = TestClient(main.app, client=("203.0.113.9", 50000))
    xff = {"X-Forwarded-For": "203.0.113.9"}
    for path in ("/", f"/review/{sid}", f"/sheet/{sid}", "/samples", f"/audio/{sid}"):
        r = visitor.get(path, headers=xff, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"].startswith("/login"), path
    visitor.post("/login", data={"pin": "1111"}, headers=xff)
    assert visitor.get("/", headers=xff, follow_redirects=False).status_code == 303
    visitor.post("/login", data={"pin": "2580"}, headers=xff)
    for path in ("/", f"/review/{sid}", f"/sheet/{sid}", "/samples"):
        assert visitor.get(path, headers=xff).status_code == 200, path
    # the family link and the style files need no staff password
    assert visitor.get(f"/f/{token}").status_code == 200
    assert visitor.get("/static/style.css").status_code == 200


def test_reviewers_from_the_server_secret(client):
    assert reviewers.from_env("Dr. Rao=2580; 7391; bad entry; Dr. X=12") == 2  # names are ignored
    assert reviewers.check("2580")[1] == "" and reviewers.check("7391")[1] == ""
    assert reviewers.check("12")[0] is None  # a PIN must be 4-8 digits
    text = reviewers.REVIEWERS_PATH.read_text(encoding="utf-8")
    assert "2580" not in text and "7391" not in text and "Rao" not in text  # only hashes, no names
    assert reviewers.from_env("Dr. Rao=2580") == 0  # restart: nothing changes
    assert reviewers.from_env("1111") == 1  # a new PIN in the secret
    assert reviewers.check("1111")[1] == ""


def test_guessing_pins_from_many_addresses_is_capped(client):
    reviewers.add("2580")
    for i in range(reviewers.MAX_FAILS_ALL):
        reviewers.check("0000", f"10.0.0.{i}")
    assert reviewers.check("2580", "10.9.9.9") == (None, "locked")


def test_a_faked_forwarded_address_does_not_dodge_the_lock(client):
    reviewers.from_env("2580")
    for i in range(reviewers.MAX_FAILS):
        client.post("/login", data={"pin": "0000"}, headers={"X-Forwarded-For": f"1.1.1.{i}, 203.0.113.9"})
    r = client.post(
        "/login",
        data={"pin": "2580"},
        headers={"X-Forwarded-For": "9.9.9.9, 203.0.113.9"},
        follow_redirects=False,
    )
    assert "msg=locked" in r.headers["location"]


def test_render_address_is_used_for_the_qr(monkeypatch):
    monkeypatch.delenv("CARESETU_PUBLIC_URL", raising=False)
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://caresetu.onrender.com/")
    assert share.base_url("http://localhost:8765") == ("https://caresetu.onrender.com", "set")


def test_the_english_sheet_qr_opens_the_english_family_view(client):
    sid = approved_sid(client)
    act(client, sid, "create")
    token = token_of(sid)
    en = client.get(f"/sheet/{sid}?lang=en").text
    hi = client.get(f"/sheet/{sid}?lang=hi").text
    assert f"/f/{token}?lang=en" in en  # the printed QR and the link both carry the language
    assert f"/f/{token}?lang=en" not in hi and f"/f/{token}" in hi
    family_en = client.get(f"/f/{token}?lang=en").text
    assert '<article class="sheet" lang="en"' in family_en
    assert 'id="speak"' not in family_en  # the family link plays the ElevenLabs voice only


def test_listen_speaks_inside_the_tap(client):
    """Phones speak only when speak() runs in the tap itself: the click must not wait for the voice list."""
    sid = approved_sid(client)
    page = client.get(f"/sheet/{sid}?lang=en").text
    handler = page.split('speakBtn.addEventListener("click"')[1].split("});")[0]
    assert "speakNow();" in handler and "setTimeout" not in handler and "voiceschanged" not in page
