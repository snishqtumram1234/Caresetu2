"""Audio of an approved plan, Hindi and English: ElevenLabs (cloud, chosen in our listening test) or Piper
(offline, Hindi only).

- Hindi speaks caresetu.speech_hi.build(): the approved Hindi sheet, every number as words, no name or ids.
- English speaks caresetu.speech_en.build(): the approved English sheet, no name or ids (ElevenLabs only).
- Cloud: only after the reviewer ticks consent. Settings come from the environment or the repository's .env
  (ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, ELEVENLABS_MODEL). The key is never logged or shown.
- Offline: Piper with a Hindi voice in models/voices/ (scripts/get_voice_model.py). Used when there is no key,
  or when the cloud call fails (no internet on stage).
- Files: outputs/audio/<fingerprint>.<mp3|wav>. The fingerprint covers the spoken text, the engine and the
  voice, so a changed plan never plays an old file.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
import wave
from pathlib import Path

from caresetu import config

AUDIO_DIR = config.OUTPUTS_DIR / "audio"
ENV_PATH = config.ROOT / ".env"
VOICE_DIR = config.ROOT / "models" / "voices"
PIPER_VOICE = "hi_IN-pratham-medium"
ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128"
DEFAULT_VOICE = "JBFqnCBsd6RMkjVDRZzb"  # George
DEFAULT_MODEL = "eleven_multilingual_v2"
DEFAULT_MODEL_TE = "eleven_v3"  # Telugu is not in eleven_multilingual_v2's languages; same voice (George)
MAX_CHARS = 4500  # one request; longer text is sent in parts at sentence ends and joined


class AudioError(Exception):
    """A reason the audio could not be made, safe to show (never contains the key)."""


def settings() -> dict:
    """ElevenLabs settings: the environment first, then the repository's .env."""
    file_values: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                file_values[k.strip()] = v.strip().strip('"').strip("'")

    def get(name: str, default: str = "") -> str:
        return os.environ.get(name) or file_values.get(name) or default

    return {
        "key": get("ELEVENLABS_API_KEY"),
        "voice": get("ELEVENLABS_VOICE_ID", DEFAULT_VOICE),
        "model": get("ELEVENLABS_MODEL", DEFAULT_MODEL),
        "model_te": get("ELEVENLABS_MODEL_TE", DEFAULT_MODEL_TE),
    }


def cloud_ready() -> bool:
    return bool(settings()["key"])


def offline_ready() -> bool:
    if not (VOICE_DIR / f"{PIPER_VOICE}.onnx").exists():
        return False
    try:
        import piper  # noqa: F401
    except ImportError:
        return False
    return True


def fingerprint(text: str, engine: str) -> str:
    voice = f"{settings()['voice']}|{settings()['model']}" if engine == "cloud" else PIPER_VOICE
    return hashlib.sha256(f"{engine}|{voice}|{text}".encode("utf-8")).hexdigest()[:24]


def path_for(text: str, engine: str) -> Path:
    return AUDIO_DIR / (fingerprint(text, engine) + (".mp3" if engine == "cloud" else ".wav"))


def existing(text: str) -> tuple[Path, str] | None:
    """The audio already made for exactly this text, cloud first."""
    for engine in ("cloud", "offline"):
        p = path_for(text, engine)
        if p.exists() and p.stat().st_size > 0:
            return p, engine
    return None


def _parts(text: str) -> list[str]:
    out, cur = [], ""
    for sentence in re.split(r"(?<=[।.!?\n])\s*", text):
        if cur and len(cur) + len(sentence) + 1 > MAX_CHARS:
            out.append(cur)
            cur = ""
        cur = f"{cur} {sentence}".strip()
    return out + ([cur] if cur else [])


def _eleven(text: str, lang: str = "hi") -> bytes:
    s = settings()
    if not s["key"]:
        raise AudioError("No ElevenLabs key is set (ELEVENLABS_API_KEY in the environment or .env).")
    audio = b""
    for part in _parts(text):
        model = s["model_te"] if lang == "te" else s["model"]
        body = json.dumps({"text": part, "model_id": model, "language_code": lang}).encode("utf-8")
        req = urllib.request.Request(
            ELEVEN_URL.format(voice=s["voice"]),
            data=body,
            headers={"xi-api-key": s["key"], "Content-Type": "application/json", "Accept": "audio/mpeg"},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                audio += r.read()
        except urllib.error.HTTPError as e:
            raise AudioError(_refusal(e)) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise AudioError("ElevenLabs could not be reached (no internet?).") from None
    if len(audio) < 1000:
        raise AudioError("ElevenLabs returned no audio.")
    return audio


def _refusal(e: urllib.error.HTTPError) -> str:
    """Why ElevenLabs refused, in words (credits used up, bad key...). Never contains the key."""
    try:
        detail = json.loads(e.read().decode("utf-8", "replace")).get("detail", {})
    except (ValueError, OSError, AttributeError):
        detail = {}
    status = detail.get("status") if isinstance(detail, dict) else None
    if status == "quota_exceeded":
        m = re.search(r"(\d+) credits remaining, while (\d+) credits are required", detail.get("message", ""))
        left = f" ({m.group(1)} left, {m.group(2)} needed)" if m else ""
        return f"ElevenLabs credits are used up{left}. Add credits on elevenlabs.io, then press again."
    if status in ("invalid_api_key", "missing_permissions"):
        return f"The ElevenLabs key was refused ({status}). Check ELEVENLABS_API_KEY."
    return f"ElevenLabs refused the request (HTTP {e.code})."


def _piper(text: str, out: Path) -> None:
    if not offline_ready():
        raise AudioError("The offline voice is not installed (scripts/get_voice_model.py).")
    from piper import PiperVoice

    voice = PiperVoice.load(str(VOICE_DIR / f"{PIPER_VOICE}.onnx"))
    with wave.open(str(out), "wb") as w:
        voice.synthesize_wav(text, w)


def make(text: str, engine: str, lang: str = "hi", fallback: bool = True) -> tuple[Path, str, str | None]:
    """Make (or reuse) the audio. -> (file, engine used, note). Hindi: cloud falls back to offline when it
    fails and the offline voice is installed; the note then says why. English: cloud only (the offline voice
    speaks Hindi only). fallback=False: cloud only, never the offline voice (what a family link plays)."""
    if lang != "hi" and engine != "cloud":
        raise AudioError(f"{'Telugu' if lang == 'te' else 'English'} audio is made with ElevenLabs only.")
    found = existing(text)
    if found and (fallback or found[1] == "cloud"):
        return found[0], found[1], None
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    note = None
    if engine == "cloud":
        try:
            audio = _eleven(text, lang)
            out = path_for(text, "cloud")
            tmp = out.with_suffix(".part")
            tmp.write_bytes(audio)
            tmp.replace(out)
            return out, "cloud", None
        except AudioError as e:
            if lang != "hi" or not fallback or not offline_ready():
                raise
            note = f"{e} Made with the offline voice instead."
    out = path_for(text, "offline")
    tmp = out.with_suffix(".part")
    _piper(text, tmp)
    tmp.replace(out)
    return out, "offline", note
