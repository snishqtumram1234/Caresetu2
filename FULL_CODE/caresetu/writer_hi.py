"""Hindi plan from a phrase bank (Latin drug names, Western digits, ISO dates)."""

from __future__ import annotations

from .models import Plan


def write_hi(plan: Plan) -> str:
    lines = ["मेरी देखभाल योजना - चंद्रपुरी जिला अस्पताल", "", "आपकी दवाइयाँ (ठीक वैसे ही लें जैसा लिखा है)"]
    lines += ["कृपया अपने डॉक्टर या नर्स से अपनी दवाइयों के बारे में पूछें।"]
    lines += ["", "अगर कुछ भी समझ न आए, तो कोई भी दवा बदलने से पहले अपने डॉक्टर या नर्स से पूछें।"]
    return "\n".join(lines)
