"""The voice (Hindi + English, ElevenLabs) is made by the family-link button: approved plans only, the
reviewer PIN, consent before the cloud, each file made once, ElevenLabs only (no offline voice on the link).
No test calls ElevenLabs: conftest replaces it, and each test gives its own fake."""

import io
import json
import urllib.error

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import audio, main, share  # noqa: E402
from caresetu import config  # noqa: E402

FREE_FORM = (config.FULL_CODE / "docs" / "demo_new_summary.txt").read_text(encoding="utf-8")
# the same summary with a standard header, so that the engine reads the age (42) and the admission date (2026)
HEADER = (
    "Name       : Sunita Rao                     Age/Sex  : 42 Y / F\n"
    "DOA        : 08/06/2026                     DOD      : 12/06/2026"
)
TEXT = FREE_FORM.replace("DOA 08.06.2026  DOD 12.06.2026", HEADER)
FAMILY_PIN = "1206"  # discharged 12 June 2026
FAKE_KEY = "sk_test_not_a_real_key_0123456789"
MP3 = b"ID3" + b"\x00" * 4000


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "APPROVALS_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(main, "APPROVAL_LOG", tmp_path / "approvals_log.jsonl")
    monkeypatch.setattr(main.mt_hi, "translate", lambda lines: {})
    monkeypatch.setattr(share, "LINKS_PATH", tmp_path / "share_links.json")
    main.VOICE_NOTES.clear()
    main.APPROVED.clear()
    main.PASTED.clear()
    main._result_cached.cache_clear()
    yield TestClient(main.app)
    main._result_cached.cache_clear()


@pytest.fixture()
def cloud(monkeypatch):
    """A key is set and a fake ElevenLabs answers; returns the list of texts it was sent."""
    monkeypatch.setenv("ELEVENLABS_API_KEY", FAKE_KEY)
    sent = []

    def fake(text, lang="hi"):
        sent.append((lang, text))
        return MP3

    monkeypatch.setattr(audio, "_eleven", fake)
    return sent


def paste_and_approve(client, text=TEXT, lang="hi") -> str:
    """Upload as text with the patient's language (Hindi here: the voice is then Hindi and English)."""
    r = client.post("/paste", data={"text": text, "lang": lang}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    keys = {it.key: "on" for it in main.views.review_items(main._result(sid))}
    client.post(f"/review/{sid}/approve", data={**keys, "plan": "on"})
    assert main.is_approved(sid)
    return sid


def press(client, sid, action="create", **form):
    """The family-link button: makes (or changes) the link and makes the voice."""
    data = {"action": action, "lang": "hi", "consent": "yes", **form}
    r = client.post(f"/sheet/{sid}/share", data=data, follow_redirects=False)
    return r, client.get(r.headers["location"]).text


def log(tmp_path) -> list[dict]:
    p = tmp_path / "approvals_log.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def test_settings_come_from_env_first_then_dotenv(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# c\nELEVENLABS_API_KEY=from_file\nELEVENLABS_VOICE_ID=v1\n", encoding="utf-8")
    monkeypatch.setattr(audio, "ENV_PATH", env)
    assert audio.settings()["key"] == "from_file" and audio.settings()["voice"] == "v1"
    monkeypatch.setenv("ELEVENLABS_API_KEY", "from_env")
    assert audio.settings()["key"] == "from_env"
    assert audio.settings()["model"] == audio.DEFAULT_MODEL


def test_no_voice_before_approval(client, cloud):
    r = client.post("/paste", data={"text": TEXT}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    r = client.post(
        f"/sheet/{sid}/share", data={"action": "create", "consent": "yes"}, follow_redirects=False
    )
    assert r.headers["location"].endswith("share=not-approved")
    assert client.get(f"/audio/{sid}").status_code == 403
    assert cloud == []


def test_one_button_makes_the_link_and_the_voice_in_both_languages(client, cloud, tmp_path):
    sid = paste_and_approve(client)
    page = client.get(f"/sheet/{sid}?lang=hi").text
    assert "Audio for the family" not in page and "Family link, QR code and voice" in page  # one card
    assert 'name="year"' not in page and "sent to ElevenLabs" in page
    r, page = press(client, sid)
    assert r.headers["location"].endswith("share=made")
    assert "Voice made in Hindi and English" in page
    assert [lang for lang, _t in cloud] == ["hi", "en"]  # one call each
    hindi, english = cloud[0][1], cloud[1][1]
    assert "Sunita" not in hindi and "पाँच सौ मिलीग्राम" in hindi  # no name; 500 mg as words
    assert "Sunita" not in english and "Cefuroxime" in english and "500 mg" in english
    assert "Rao" not in english and "42" not in english  # no name, no age
    for lang, name in (("hi", "hindi"), ("en", "english")):
        d = client.get(f"/audio/{sid}?lang={lang}&download=1")
        assert (
            d.status_code == 200
            and d.content == MP3
            and f"care-plan-{name}.mp3" in d.headers["content-disposition"]
        )
    token = share.for_summary(sid, main._sha(main._text(sid)))[0]
    family = TestClient(main.app)
    family.post(f"/f/{token}/unlock", data={"code": FAMILY_PIN})
    assert family.get(f"/f/{token}/audio?lang=en").content == MP3  # the family hears it after the PIN
    press(client, sid, "change")
    assert len(cloud) == 2  # the same plan is never sent twice
    entries = [e for e in log(tmp_path) if e["action"] == "audio_made"]
    raw = (tmp_path / "approvals_log.jsonl").read_text(encoding="utf-8")
    assert [e["language"] for e in entries] == ["hi", "en"] and all(e["sent_to_elevenlabs"] for e in entries)
    assert FAKE_KEY not in raw and "मिलीग्राम" not in raw and FAMILY_PIN not in raw  # no key, text or PIN


def test_no_consent_tick_makes_the_link_but_sends_nothing(client, cloud):
    sid = paste_and_approve(client)
    r, page = press(client, sid, consent="")
    assert r.headers["location"].endswith("share=made") and "tick the box" in page
    assert cloud == []
    r, page = press(client, sid, "change")  # tick it and press again: now the voice is made
    assert "Voice made" in page and len(cloud) == 2


def test_used_up_credits_are_said_plainly_and_save_nothing(client, monkeypatch, tmp_path):
    monkeypatch.setenv("ELEVENLABS_API_KEY", FAKE_KEY)
    body = json.dumps(
        {
            "detail": {
                "status": "quota_exceeded",
                "message": "This request exceeds your quota of 10000. "
                "You have 1247 credits remaining, while 2711 credits are required for this request.",
            }
        }
    ).encode()
    err = urllib.error.HTTPError("u", 401, "Unauthorized", {}, io.BytesIO(body))
    message = audio._refusal(err)
    assert "credits are used up (1247 left, 2711 needed)" in message and FAKE_KEY not in message

    def used_up(text, lang="hi"):
        raise audio.AudioError(message)

    monkeypatch.setattr(audio, "_eleven", used_up)
    monkeypatch.setattr(audio, "offline_ready", lambda: True)  # even with the offline voice installed
    sid = paste_and_approve(client)
    r, page = press(client, sid)
    assert r.headers["location"].endswith("share=made")  # the link itself works
    assert "credits are used up (1247 left, 2711 needed)" in page
    assert client.get(f"/audio/{sid}?lang=hi").status_code == 404  # never the offline voice instead
    assert not (tmp_path / "audio").exists() or not list((tmp_path / "audio").iterdir())


def test_no_key_says_so_and_the_link_still_works(client):
    sid = paste_and_approve(client)
    page = client.get(f"/sheet/{sid}?lang=hi").text
    assert "No ElevenLabs key is set" in page and "sent to ElevenLabs" not in page
    r, page = press(client, sid)
    assert r.headers["location"].endswith("share=made") and "no ElevenLabs key" in page


def test_a_changed_plan_never_plays_the_old_audio(client, cloud, monkeypatch):
    sid = paste_and_approve(client)
    press(client, sid)
    real = main.speech_hi.build
    monkeypatch.setattr(main.speech_hi, "build", lambda ctx: (real(ctx)[0] + "\nनई पंक्ति।", []))
    assert client.get(f"/audio/{sid}?lang=hi").status_code == 404


def test_english_is_never_made_with_the_offline_voice():
    with pytest.raises(audio.AudioError):
        audio.make("Medicine 1: Paracetamol. 500 mg.", "offline", "en")


def test_the_staff_audio_route_is_gone(client, cloud):
    sid = paste_and_approve(client)
    assert client.post(f"/sheet/{sid}/audio", data={"consent": "yes"}).status_code in (404, 405)
    assert cloud == []
