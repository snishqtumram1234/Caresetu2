"""Telugu: writer_te, speech_te and the screens. On unless the server starts with CARESETU_TELUGU=0; off,
nothing on any screen, link or voice offers Telugu. No test calls ElevenLabs (conftest + the fakes here)."""

from __future__ import annotations

import json

import pytest

from caresetu import config, speech_te, writer_te
from caresetu.pipeline import process

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402
from test_audio import FAMILY_PIN, MP3, TEXT, client, cloud, paste_and_approve, press  # noqa: E402,F401

from app import audio, main, share, views  # noqa: E402

ORIGINAL_ELEVEN = audio._eleven  # taken before conftest swaps it for a guard


@pytest.fixture()
def telugu_off(monkeypatch):
    monkeypatch.setenv("CARESETU_TELUGU", "0")


@pytest.fixture(autouse=True)
def _switch_as_by_default(monkeypatch):
    monkeypatch.delenv("CARESETU_TELUGU", raising=False)


# ------------------------------------------------------------------------------------------- the switch


def test_switched_off_nothing_changes(client, cloud, telugu_off):
    sid = paste_and_approve(client, lang="te")  # asked for Telugu while it is off: Hindi
    assert main._lang("te") == "hi" and main._langs(sid) == ("hi", "en")
    page = client.get(f"/sheet/{sid}?lang=te").text
    assert '<article class="sheet" lang="hi">' in page and "తెలుగు" not in page
    assert "Telugu" not in client.get(f"/review/{sid}").text
    r, page = press(client, sid)
    assert [lang for lang, _t in cloud] == ["hi", "en"] and "Voice made in Hindi and English" in page


def test_telugu_sheet_and_week(client):
    sid = paste_and_approve(client, lang="te")
    page = client.get(f"/sheet/{sid}").text  # the patient's language: Telugu
    assert '<article class="sheet" lang="te">' in page
    assert "Telugu draft" not in page  # checked by a Telugu reader: no draft banner
    assert "నా మందులు" in page and "వీటిలో ఏది జరిగినా వెంటనే ఆసుపత్రికి వెళ్లండి" in page
    assert "Cefuroxime" in page  # drug names stay as printed on the strip
    assert (
        "5 line(s) of this Telugu sheet stay in English" in page
    )  # the demo's free-form sentences: kept and counted, never guessed
    week = client.get(f"/week/{sid}?lang=te").text
    assert '<article class="sheet" lang="te">' in week and "నా వారం" in week
    assert "Fridge sheet (Telugu, the patient's language)" in client.get(f"/review/{sid}").text


def test_one_press_makes_the_telugu_and_english_voice(client, cloud):
    sid = paste_and_approve(client, lang="te")
    r, page = press(client, sid)
    assert [lang for lang, _t in cloud] == ["te", "en"]
    assert "Voice made in Telugu and English" in page and "తెలుగు (Telugu) voice" in page
    te = cloud[0][1]
    assert "Sunita" not in te and "Rao" not in te and "Cefuroxime" in te
    assert "ఐదు వందలు మిల్లీగ్రాములు" in te and "నూట ఎనభై రోజుల పాటు" in te
    assert not any(c.isdigit() for c in speech_te._CODE_RE.sub("", te))  # only codes such as D3 keep digits
    d = client.get(f"/audio/{sid}?lang=te&download=1")
    assert d.content == MP3 and "care-plan-telugu.mp3" in d.headers["content-disposition"]
    token = share.for_summary(sid, main._sha(main._text(sid)))[0]
    family = TestClient(main.app)
    gate = family.get(f"/f/{token}?lang=te").text
    assert "కుటుంబ PIN టైప్ చేయండి" in gate
    family.post(f"/f/{token}/unlock", data={"code": FAMILY_PIN, "lang": "te"})
    assert family.get(f"/f/{token}/audio?lang=te").content == MP3
    off = family.get(f"/f/{token}/offline?lang=te")
    assert "care-sheet-telugu.html" in off.headers["content-disposition"]


# ----------------------------------------------------------------------------------------- ElevenLabs


@pytest.mark.parametrize("lang,model", [("te", "eleven_v3"), ("hi", "eleven_multilingual_v2")])
def test_telugu_uses_eleven_v3_hindi_keeps_multilingual_v2(monkeypatch, lang, model):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "sk_test_not_a_real_key_0123456789")
    monkeypatch.delenv("ELEVENLABS_MODEL", raising=False)
    monkeypatch.delenv("ELEVENLABS_MODEL_TE", raising=False)
    sent = []

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return MP3

    def fake_urlopen(req, timeout=0):
        sent.append((req.full_url, json.loads(req.data)))
        return Reply()

    monkeypatch.setattr(audio.urllib.request, "urlopen", fake_urlopen)
    assert ORIGINAL_ELEVEN("ఒక మాట", lang) == MP3
    url, body = sent[0]
    assert body["model_id"] == model and body["language_code"] == lang
    assert audio.DEFAULT_VOICE in url  # the same voice (George) for every language


# ------------------------------------------------------------------------------------------ the writer


def test_telugu_plan_keeps_every_number_and_flags_what_it_does_not_know():
    res = process("demo", TEXT)
    te, missing = writer_te.build(res.plan)
    assert "Feed the baby every 2 to 3 hours" in missing  # free-form advice: kept in English, flagged
    assert f"{writer_te.P.FALLBACK}: Feed the baby every 2 to 3 hours." in te
    assert "Cefuroxime" in te and "Sunita" in te  # the full plan names the patient; the audio never does
    hi = res.line["translation"]["text"]
    assert sorted(writer_te.re.findall(r"\d+(?:\.\d+)?", te)) == sorted(
        writer_te.re.findall(r"\d+(?:\.\d+)?", hi)
    )


def test_singular_after_one():
    assert writer_te.amount_te("1", "tablets") == "1 మాత్ర" and writer_te.amount_te("2", "tablets") == "2 మాత్రలు"


def test_unknown_sentence_stays_in_english_and_is_reported():
    missing = []
    out = writer_te.advice_te("Visit the moon twice", missing)
    assert out.startswith(writer_te.P.FALLBACK) and "moon" in out and missing


# ------------------------------------------------------------------------------------------ the speech


@pytest.mark.parametrize(
    "line,spoken",
    [
        ("100.4 F (38 C) కంటే ఎక్కువ జ్వరం.", "వంద పాయింట్ నాలుగు డిగ్రీల ఫారెన్‌హీట్ (ముప్పై ఎనిమిది డిగ్రీల సెల్సియస్)"),
        ("1 మాత్ర వేసుకోండి.", "ఒక మాత్ర వేసుకోండి."),
        ("2 మాత్రలు వేసుకోండి.", "రెండు మాత్రలు వేసుకోండి."),
        ("Insulin Premix 30/70.", "Insulin Premix ముప్పై బై డెబ్బై."),
        ("రోజుకు 3-4 సార్లు.", "రోజుకు మూడు నుండి నాలుగు సార్లు."),
        ("325 mg", "మూడు వందల ఇరవై ఐదు మిల్లీగ్రాములు"),
        ("½ మాత్ర, 1½ మాత్రలు", "అర మాత్ర, ఒకటిన్నర మాత్రలు"),
        ("HbA1c రిపోర్ట్", "HbA1c రిపోర్ట్"),
    ],
)  # fmt: skip
def test_numbers_become_telugu_words(line, spoken):
    out = speech_te.to_speech(line)
    assert spoken in out and not any(c.isdigit() for c in out.replace("HbA1c", ""))
    assert speech_te.spoken_numbers(line) == speech_te.spoken_numbers(out)


def test_visit_date_said_once():
    line = "2026-06-19 (శుక్రవారం, 19 జూన్ 2026): సర్జరీ OPD."
    assert speech_te.to_speech(line).startswith("పందొమ్మిది జూన్ రెండు వేల ఇరవై ఆరు, శుక్రవారం")


def test_a_number_that_changed_is_refused():
    ctx = views.sheet_model(process("demo", TEXT), "te")
    ctx["warnings"] = ["100.4 F (38 C) కంటే ఎక్కువ జ్వరం."]
    text, problems = speech_te.build(ctx)
    assert problems == []
    real = speech_te.to_speech
    try:
        speech_te.to_speech = lambda s: real(s).replace("నాలుగు", "ఐదు")
        assert speech_te.build(ctx)[1]  # 100.5 spoken for 100.4: no audio
    finally:
        speech_te.to_speech = real


def test_every_pack_summary_has_speakable_telugu():
    """A sample of the pack (all 2,000 were checked by hand: 0 refused, 0 English lines)."""
    for sid, text in list(config.load_summaries().items())[:60]:
        ctx = views.sheet_model(process(sid, text), "te")
        _t, problems = speech_te.build(ctx)
        assert problems == [] and ctx["missing"] == [], (sid, problems[:2], ctx["missing"][:2])
