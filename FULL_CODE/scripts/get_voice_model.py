"""Download the optional offline Hindi voice (Piper 'pratham', medium, about 64 MB) into models/voices/.

The web app uses it to make the Hindi audio without internet, and when ElevenLabs cannot be reached.
Licence of the voice: CC-BY-NC-SA 4.0 (non-commercial), see its MODEL_CARD.
Needs: pip install -r FULL_CODE/requirements-audio.txt

    python FULL_CODE/scripts/get_voice_model.py
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import audio  # noqa: E402

BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/hi/hi_IN/pratham/medium/"


def main() -> int:
    audio.VOICE_DIR.mkdir(parents=True, exist_ok=True)
    for name in (f"{audio.PIPER_VOICE}.onnx", f"{audio.PIPER_VOICE}.onnx.json", "MODEL_CARD"):
        out = audio.VOICE_DIR / name
        if out.exists() and out.stat().st_size > 0:
            print("already here:", out)
            continue
        print("downloading", name, "...")
        tmp = out.with_suffix(out.suffix + ".part")
        urllib.request.urlretrieve(BASE + name, tmp)
        tmp.replace(out)
    print("offline voice ready:", audio.offline_ready())
    if not audio.offline_ready():
        print("then run: pip install -r FULL_CODE/requirements-audio.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
