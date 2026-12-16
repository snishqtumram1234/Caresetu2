"""Extra instructions written in brackets after a medicine ('via spacer', 'dose as per INR', 'both eyes',
'under the tongue for chest pain, may repeat every 5 min, max 3') -> one plain English and one Hindi sentence.

Each rule is a pattern over the whole instruction (case-insensitive). Numbers in the output come only from the
pattern's groups, i.e. from the source text. An instruction no rule knows is kept in plain English (glossary
rewording), shown in a Hindi frame, and flagged for clinician review: it is never dropped.
"""

from __future__ import annotations

import re

from . import plain_en

N = r"(\d+(?:\.\d+)?)"

# (pattern, English, Hindi). {a}, {b} = the pattern's groups 1, 2 (the first non-empty groups, in order).
EXTRA_RULES: list[tuple[str, str, str]] = [
    (r"(?:via|with) spacer", "Use it with the spacer.", "इसे स्पेसर के साथ लें।"),
    (r"(?:via|with) rotahaler(?: device)?", "Use it with the Rotahaler device.", "इसे रोटाहेलर डिवाइस से लें।"),
    (r"gargle after use", "Gargle after each use.", "हर बार लेने के बाद गरारे करें।"),
    (
        r"rinse (?:the )?mouth after use",
        "Rinse your mouth with water after each use.",
        "हर बार लेने के बाद पानी से कुल्ला करें।",
    ),
    (
        rf"(?:under the tongue|sl) for chest pain,? (?:may )?repeat (?:every {N} ?min|q{N} ?min),?"
        rf" max {N}(?: tabs?)?",
        "If the chest pain does not go, you may put 1 more tablet under the tongue every {a} minutes, "
        "up to {b} tablets in all.",
        "सीने का दर्द न जाए तो हर {a} मिनट पर 1 और गोली जीभ के नीचे रख सकते हैं, कुल {b} गोलियों तक।",
    ),
    (
        rf"to complete (?:{N} weeks of intensive phase|ip of {N} wks?)",
        "This is part of the first {a} weeks of TB treatment (intensive phase).",
        "यह TB इलाज के पहले {a} हफ़्तों (शुरुआती चरण) का हिस्सा है।",
    ),
    (
        r"(?:then )?review for (?:continuation phase|cp)(?: thereafter)?",
        "After that, the doctor will check you before the next phase of treatment (continuation phase).",
        "इसके बाद इलाज के अगले चरण से पहले डॉक्टर जाँच करेंगे।",
    ),
    (
        r"as per weight band|weight-band dose",
        "The dose is set by your body weight.",
        "खुराक आपके शरीर के वज़न के हिसाब से तय की गई है।",
    ),
    (
        r"sc over abdomen|in abdominal wall",
        "Inject under the skin of the belly.",
        "पेट की त्वचा के नीचे इंजेक्शन लगाएँ।",
    ),
    (
        r"(?:on )?the same day (?:each|every) week|same day every week",
        "Take it on the same day every week.",
        "इसे हर हफ़्ते एक ही दिन लें।",
    ),
    (r"with a glass of milk", "Take it with a glass of milk.", "इसे एक गिलास दूध के साथ लें।"),
    (r"with milk", "Take it with milk.", "इसे दूध के साथ लें।"),
    (
        r"no alcohol during (?:the )?course",
        "Do not drink alcohol while you take this medicine.",
        "यह दवा लेते समय शराब बिल्कुल न पिएँ।",
    ),
    (r"avoid alcohol", "Avoid alcohol.", "शराब न पिएँ।"),
    (
        r"(?:further )?dose as per inr",
        "The doctor will set your dose from your INR blood test (how thin the blood is).",
        "डॉक्टर आपकी खुराक INR खून की जाँच (खून कितना पतला है) के हिसाब से तय करेंगे।",
    ),
    (
        rf"(?:{N} ?hr? gap from|keep {N} ?h(?:rs?|ours?)? apart from)"
        r" calcium (?:&|and|/|or) iron(?: tablets)?",
        "Keep a gap of {a} hours between this medicine and calcium or iron tablets.",
        "इस दवा और कैल्शियम या आयरन की गोलियों के बीच {a} घंटे का अंतर रखें।",
    ),
    (r"be|both eyes", "Put the drops in both eyes.", "दोनों आँखों में डालें।"),
]

_COMPILED = [(re.compile(rf"\s*(?:{p})\s*\.?\s*", re.I), en, hi) for p, en, hi in EXTRA_RULES]


def translate(extra: str) -> tuple[str, str] | None:
    """(English, Hindi) for one known extra instruction, or None."""
    for rx, en, hi in _COMPILED:
        m = rx.fullmatch(extra)
        if m:
            g = [x for x in m.groups() if x]
            keys = dict(zip("ab", g, strict=False))
            return en.format(**keys), hi.format(**keys)
    return None


def english(extra: str) -> str:
    """Plain English for an extra instruction; unknown ones are glossary-reworded, never dropped."""
    t = translate(extra)
    if t:
        return t[0]
    s = plain_en.simplify(extra.strip())
    return s[:1].upper() + s[1:].rstrip(".") + "."
