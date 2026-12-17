"""Hindi audio in the web app: approved plans only, consent before the cloud, PIN, cache, offline fallback.
No test calls ElevenLabs: conftest replaces it, and each test gives its own fake."""

import json
import wave

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import audio, main, reviewers  # noqa: E402
from caresetu import config  # noqa: E402

TEXT = (config.FULL_CODE / "docs" / "demo_new_summary.txt").read_text(encoding="utf-8")
FAKE_KEY = "sk_test_not_a_real_key_0123456789"
MP3 = b"ID3" + b"\x00" * 4000


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "APPROVALS_PATH", tmp_path / "approvals.json")
    monkeypatch.setattr(main, "APPROVAL_LOG", tmp_path / "approvals_log.jsonl")
    monkeypatch.setattr(main.mt_hi, "translate", lambda lines: {})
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

    def fake(text):
        sent.append(text)
        return MP3

    monkeypatch.setattr(audio, "_eleven", fake)
    return sent


def paste_and_approve(client) -> str:
    r = client.post("/paste", data={"text": TEXT}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    keys = {it.key: "on" for it in main.views.review_items(main._result(sid))}
    client.post(f"/review/{sid}/approve", data={**keys, "plan": "on", "reviewer": "Dr. T"})
    assert main.is_approved(sid)
    return sid


def make(client, sid, **form):
    data = {"reviewer": "Dr. T", "engine": "cloud", "consent": "yes", **form}
    return client.post(f"/sheet/{sid}/audio", data=data, follow_redirects=False)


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


def test_no_audio_before_approval(client, cloud):
    r = client.post("/paste", data={"text": TEXT}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    assert make(client, sid).headers["location"].endswith("audio=not-approved")
    assert client.get(f"/audio/{sid}").status_code == 403
    assert cloud == []


def test_cloud_needs_the_consent_tick(client, cloud):
    sid = paste_and_approve(client)
    r = make(client, sid, consent="")
    assert r.headers["location"].endswith("audio=consent")
    assert cloud == []


def test_wrong_pin_makes_nothing(client, cloud):
    sid = paste_and_approve(client)
    reviewers.add("Dr. T", "2580")
    r = make(client, sid, pin="1111")
    assert r.headers["location"].endswith("audio=reviewer-pin")
    assert cloud == []


def test_made_once_served_and_logged_without_key_or_text(client, cloud, tmp_path):
    sid = paste_and_approve(client)
    assert make(client, sid).headers["location"].endswith("audio=made")
    assert len(cloud) == 1
    spoken = cloud[0]
    assert "Sunita" not in spoken and "पाँच सौ मिलीग्राम" in spoken  # no name; 500 mg as words
    r = client.get(f"/audio/{sid}")
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.content == MP3
    d = client.get(f"/audio/{sid}?download=1")
    disposition = d.headers["content-disposition"]
    assert "attachment" in disposition and "care-plan-hindi.mp3" in disposition
    make(client, sid)
    assert len(cloud) == 1  # the same plan is never sent twice
    entry = [e for e in log(tmp_path) if e["action"] == "audio_made"][0]
    raw = (tmp_path / "approvals_log.jsonl").read_text(encoding="utf-8")
    assert entry["sent_to_elevenlabs"] is True and entry["reviewer"] == "Dr. T"
    assert FAKE_KEY not in raw and "मिलीग्राम" not in raw  # neither the key nor the spoken text is logged


def test_a_changed_plan_never_plays_the_old_audio(client, cloud, monkeypatch):
    sid = paste_and_approve(client)
    make(client, sid)
    real = main.speech_hi.build
    monkeypatch.setattr(main.speech_hi, "build", lambda ctx: (real(ctx)[0] + "\nनई पंक्ति।", []))
    assert client.get(f"/audio/{sid}").status_code == 404


def test_cloud_failure_falls_back_to_offline_voice(client, monkeypatch, tmp_path):
    monkeypatch.setenv("ELEVENLABS_API_KEY", FAKE_KEY)

    def down(text):
        raise audio.AudioError("ElevenLabs could not be reached (no internet?).")

    def fake_piper(text, out):
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            w.writeframes(b"\x00\x00" * 22050)

    monkeypatch.setattr(audio, "_eleven", down)
    monkeypatch.setattr(audio, "offline_ready", lambda: True)
    monkeypatch.setattr(audio, "_piper", fake_piper)
    sid = paste_and_approve(client)
    assert make(client, sid).headers["location"].endswith("audio=fallback")
    r = client.get(f"/audio/{sid}")
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    entry = [e for e in log(tmp_path) if e["action"] == "audio_made"][0]
    assert entry["sent_to_elevenlabs"] is False and "could not be reached" in entry["note"]


def test_cloud_failure_without_offline_voice_saves_nothing(client, monkeypatch, tmp_path):
    monkeypatch.setenv("ELEVENLABS_API_KEY", FAKE_KEY)

    def refused(text):
        raise audio.AudioError("ElevenLabs refused the request (HTTP 401).")

    monkeypatch.setattr(audio, "_eleven", refused)
    sid = paste_and_approve(client)
    assert make(client, sid).headers["location"].endswith("audio=failed")
    assert client.get(f"/audio/{sid}").status_code == 404
    assert not list((tmp_path / "audio").glob("*.mp3")) if (tmp_path / "audio").exists() else True


def test_sheet_shows_the_audio_box_only_on_the_approved_hindi_sheet(client, cloud):
    sid = paste_and_approve(client)
    hi = client.get(f"/sheet/{sid}?lang=hi").text
    assert "Hindi audio for the family" in hi and "sent to ElevenLabs" in hi and "What the audio says" in hi
    assert "Hindi audio for the family" not in client.get(f"/sheet/{sid}?lang=en").text
    make(client, sid)
    hi = client.get(f"/sheet/{sid}?lang=hi&audio=made").text
    assert f'src="/audio/{sid}"' in hi and "Download the audio" in hi


def test_no_key_and_no_offline_voice_says_how_to_set_it_up(client):
    sid = paste_and_approve(client)
    page = client.get(f"/sheet/{sid}?lang=hi").text
    assert "No voice is set up" in page and "consent" not in page
