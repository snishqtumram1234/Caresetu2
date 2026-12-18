"""Audio in the web app (Hindi + English): approved plans only, the patient's year of birth as the PIN,
consent before the cloud, cache, offline fallback (Hindi only).
No test calls ElevenLabs: conftest replaces it, and each test gives its own fake."""

import json
import wave

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from app import audio, birthyear, main  # noqa: E402
from caresetu import config  # noqa: E402

FREE_FORM = (config.FULL_CODE / "docs" / "demo_new_summary.txt").read_text(encoding="utf-8")
# the same summary with a standard header, so that the engine reads the age (42) and the admission date (2026)
HEADER = (
    "Name       : Sunita Rao                     Age/Sex  : 42 Y / F\n"
    "DOA        : 08/06/2026                     DOD      : 12/06/2026"
)
TEXT = FREE_FORM.replace("DOA 08.06.2026  DOD 12.06.2026", HEADER)
YEAR = "1984"  # 2026 - 42; 1983 is right too (the birthday is not in the summary)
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

    def fake(text, lang="hi"):
        sent.append((lang, text))
        return MP3

    monkeypatch.setattr(audio, "_eleven", fake)
    return sent


def paste_and_approve(client, text=TEXT) -> str:
    r = client.post("/paste", data={"text": text}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    keys = {it.key: "on" for it in main.views.review_items(main._result(sid))}
    client.post(f"/review/{sid}/approve", data={**keys, "plan": "on"})
    assert main.is_approved(sid)
    return sid


def make(client, sid, **form):
    data = {"year": YEAR, "engine": "cloud", "consent": "yes", **form}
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


def test_the_pin_is_the_patients_year_of_birth(client, cloud):
    sid = paste_and_approve(client)
    assert birthyear.years(main._result(sid).plan) == (1983, 1984)
    for wrong in ("1985", "1982", "42", "abcd"):  # 4: a 5th wrong year would lock the PIN
        assert make(client, sid, year=wrong).headers["location"].endswith("audio=year-wrong")
    assert cloud == []
    assert make(client, sid, year="1983").headers["location"].endswith("audio=made")
    raw = main.APPROVAL_LOG.read_text(encoding="utf-8")
    assert (
        '"audio_pin_refused"' in raw and "1985" not in raw and "1983" not in raw
    )  # the year is never logged


def test_five_wrong_years_lock_the_audio_pin(client, cloud):
    sid = paste_and_approve(client)
    for _ in range(birthyear.MAX_FAILS):
        make(client, sid, year="1900")
    assert make(client, sid).headers["location"].endswith("audio=year-locked")  # even the right year
    assert cloud == []


def test_no_age_or_no_date_means_no_audio_never_a_guess(client, cloud):
    sid = paste_and_approve(client, FREE_FORM)  # "Pt: Sunita Rao 42 F": the engine reads no age here
    assert birthyear.years(main._result(sid).plan) == ()
    assert make(client, sid).headers["location"].endswith("audio=year-none")
    assert "no year-of-birth PIN" in client.get(f"/sheet/{sid}?lang=hi").text
    assert cloud == []


def test_made_once_served_and_logged_without_key_or_text(client, cloud, tmp_path):
    sid = paste_and_approve(client)
    assert make(client, sid).headers["location"].endswith("audio=made")
    assert [lang for lang, _t in cloud] == ["hi", "en"]  # both languages, one call each
    spoken = cloud[0][1]
    assert "Sunita" not in spoken and "पाँच सौ मिलीग्राम" in spoken  # no name; 500 mg as words
    english = cloud[1][1]
    assert "Sunita" not in english and "Cefuroxime" in english and "500 mg" in english
    assert "42" not in english and "Rao" not in english  # no name, no age
    r = client.get(f"/audio/{sid}")
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.content == MP3
    d = client.get(f"/audio/{sid}?download=1")
    disposition = d.headers["content-disposition"]
    assert "attachment" in disposition and "care-plan-hindi.mp3" in disposition
    en = client.get(f"/audio/{sid}?lang=en&download=1")
    assert en.status_code == 200 and "care-plan-english.mp3" in en.headers["content-disposition"]
    make(client, sid)
    assert len(cloud) == 2  # the same plan is never sent twice
    entry = [e for e in log(tmp_path) if e["action"] == "audio_made"][0]
    raw = (tmp_path / "approvals_log.jsonl").read_text(encoding="utf-8")
    assert entry["sent_to_elevenlabs"] is True and entry["reviewer"] == "demo"  # demo mode: no PIN list
    assert FAKE_KEY not in raw and "मिलीग्राम" not in raw  # neither the key nor the spoken text is logged


def test_a_changed_plan_never_plays_the_old_audio(client, cloud, monkeypatch):
    sid = paste_and_approve(client)
    make(client, sid)
    real = main.speech_hi.build
    monkeypatch.setattr(main.speech_hi, "build", lambda ctx: (real(ctx)[0] + "\nनई पंक्ति।", []))
    assert client.get(f"/audio/{sid}").status_code == 404


def test_cloud_failure_falls_back_to_offline_voice(client, monkeypatch, tmp_path):
    monkeypatch.setenv("ELEVENLABS_API_KEY", FAKE_KEY)

    def down(text, lang="hi"):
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
    assert client.get(f"/audio/{sid}?lang=en").status_code == 404  # the offline voice never speaks English


def test_cloud_failure_without_offline_voice_saves_nothing(client, monkeypatch, tmp_path):
    monkeypatch.setenv("ELEVENLABS_API_KEY", FAKE_KEY)

    def refused(text, lang="hi"):
        raise audio.AudioError("ElevenLabs refused the request (HTTP 401).")

    monkeypatch.setattr(audio, "_eleven", refused)
    sid = paste_and_approve(client)
    assert make(client, sid).headers["location"].endswith("audio=failed")
    assert client.get(f"/audio/{sid}").status_code == 404
    assert not list((tmp_path / "audio").glob("*.mp3")) if (tmp_path / "audio").exists() else True


def test_sheet_shows_the_audio_box_on_both_approved_sheets(client, cloud):
    r = client.post("/paste", data={"text": TEXT}, follow_redirects=False)
    sid = r.headers["location"].rsplit("/", 1)[1]
    assert "Audio for the family" not in client.get(f"/sheet/{sid}?lang=hi").text  # not before approval
    sid = paste_and_approve(client)
    for lang in ("hi", "en"):
        page = client.get(f"/sheet/{sid}?lang={lang}").text
        assert "Audio for the family (Hindi + English)" in page and "sent to ElevenLabs" in page
        assert 'name="year"' in page and "year of birth" in page and 'name="reviewer"' not in page
        assert "What the Hindi audio says" in page and "What the English audio says" in page
    make(client, sid)
    page = client.get(f"/sheet/{sid}?lang=hi&audio=made").text
    assert f'src="/audio/{sid}?lang=hi"' in page and f'src="/audio/{sid}?lang=en"' in page
    assert 'name="year"' not in page  # both made: nothing left to make


def test_english_is_never_made_with_the_offline_voice():
    with pytest.raises(audio.AudioError):
        audio.make("Medicine 1: Paracetamol. 500 mg.", "offline", "en")


def test_no_key_and_no_offline_voice_says_how_to_set_it_up(client):
    sid = paste_and_approve(client)
    page = client.get(f"/sheet/{sid}?lang=hi").text
    assert "No voice is set up" in page and "consent" not in page
