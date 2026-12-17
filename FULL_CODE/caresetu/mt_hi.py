"""Offline English -> Hindi machine translation, only for lines the Hindi phrase bank does not know.

The model is Meta's NLLB-200 (distilled 1.3B), in CTranslate2 int8 on the CPU: no internet, no API.
It lives outside git, in `<repo>/models/nllb_ct2` (or the folder named by CARESETU_MT_DIR); see
`scripts/get_mt_model.py`. Without it, everything works as before: unknown lines stay in English and are
flagged.

Machine translation can be wrong, so every Hindi line must pass a gate before it is used. If any check fails,
the line stays in English and is flagged for a human:
- numbers: exactly the same numbers as the English (Devanagari digits counted as digits);
- script: mostly Devanagari; a Latin word is allowed only if it is copied whole from the English (HbA1c,
  mg/dL), never glued into a Hindi word;
- negation: "not / no / avoid / never / without / stop" in the English needs a Hindi negation, and a Hindi
  negation needs one in the English (a flipped instruction is the worst error);
- back-translation: the Hindi is translated back to English, and nearly every content word of the original
  must come back (catches dropped clauses and invented meaning);
- glossary: words with a fixed Hindi (body parts, foods, symptoms, times; `mt_glossary.py`) must appear in
  it, which catches what back-translation cannot ("calf" of the leg -> a young cow comes back as "calf").
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from . import config
from .mt_glossary import missing_terms

SRC, TGT = "eng_Latn", "hin_Deva"
MIN_RECALL = 0.8  # share of the English content words that must come back from the Hindi

_NUM_RE = re.compile(r"\d+(?:[.,/]\d+)*")
_DEVA_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_NEG_EN = re.compile(r"\b(?:not|no|never|avoid|without|stop|don't|nothing|none)\b|n't\b", re.I)
_NEG_HI = re.compile(r"(?:^|[\s,;(])(?:न|नहीं|मत|ना)(?=$|[\s,;.।)])|बचें|बचना|बिना|बंद|परहेज")
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'/]*")
_STOP = set(
    """a an the and or of to in on at for from with by as is are be been was were this that these those it its
    your you yourself his her their them they he she we our my me i do does did will would should can could
    may
    might must shall per each every any some than then if so about""".split()
)
_SAME = {  # spelling and near-synonyms the back-translation may use
    "litre": "liter",
    "litres": "liter",
    "liters": "liter",
    "liquid": "fluid",
    "liquids": "fluid",
    "fluids": "fluid",
    "sugar": "sugar",
    "glucose": "sugar",
    "bed": "bedtime",
    "sleep": "bedtime",
    "sleeping": "bedtime",
    "load": "weight",
    "loads": "weight",
    "weights": "weight",
    "heavy": "heavy",
    "lifting": "lift",
    "unconsciousness": "faint",
    "unconscious": "faint",
    "fainting": "faint",
    "faint": "faint",
    "breath": "breathless",
    "breathing": "breathless",
    "breathlessness": "breathless",
    "shortness": "breathless",
    "swollen": "swelling",
    "swell": "swelling",
    "week": "week",
    "weeks": "week",
    "minute": "minute",
    "minutes": "minute",
    "hour": "hour",
    "hours": "hour",
    "month": "month",
    "months": "month",
    "walking": "walk",
    "walks": "walk",
    "check": "check",
    "test": "check",
    "measure": "check",
    "monitor": "check",
    "increase": "increase",
    "leg": "leg",
    "legs": "leg",
    "foot": "leg",
    "feet": "leg",  # Hindi पैर is both
    "diabetic": "diabet",
    "diabetes": "diabet",
    "diabetics": "diabet",
    "sick": "ill",
    "illness": "ill",
    "unwell": "ill",
    "below": "less",
    "under": "less",
    "lower": "less",
    "above": "more",
    "higher": "more",
    "exceed": "more",
    "gradually": "slowly",
    "slow": "slowly",
    "write": "write",
    "note": "write",
    "record": "write",
}


def model_dir() -> Path:
    return Path(os.environ.get("CARESETU_MT_DIR") or config.ROOT / "models" / "nllb_ct2")


@lru_cache(maxsize=1)
def _engine():
    """(translator, sentencepiece) or None when the model or the libraries are not installed."""
    d = model_dir()
    if not (d / "model.bin").exists():
        return None
    try:
        import ctranslate2
        import sentencepiece as spm
    except ImportError:
        return None
    sp = spm.SentencePieceProcessor(model_file=str(d / "sentencepiece.bpe.model"))
    return ctranslate2.Translator(str(d), device="cpu", compute_type="int8", inter_threads=1), sp


def available() -> bool:
    return _engine() is not None


def _run(sentences: list[str], src: str, tgt: str) -> list[str]:
    tr, sp = _engine()
    toks = [[src] + sp.encode(s, out_type=str) + ["</s>"] for s in sentences]
    out = tr.translate_batch(
        toks, target_prefix=[[tgt]] * len(sentences), beam_size=4, max_decoding_length=256
    )
    return [sp.decode(o.hypotheses[0][1:]).strip() for o in out]


def _norm(w: str) -> str:
    w = w.lower().strip("'/")
    if w in _SAME:
        return _SAME[w]
    for suf in ("ing", "ed", "es", "s", "ly"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            w = w[: -len(suf)]
            break
    return _SAME.get(w, w)


def _content(s: str) -> set[str]:
    return {_norm(w) for w in _WORD_RE.findall(s) if w.lower() not in _STOP and len(w) > 1}


def recall(en: str, back: str) -> float:
    want = _content(en)
    if not want:
        return 1.0
    return len(want & _content(back)) / len(want)


def problem(en: str, hi: str, back: str) -> str | None:
    """Why this machine Hindi must not be used (None if it passes every check)."""
    if sorted(_NUM_RE.findall(en)) != sorted(_NUM_RE.findall(hi.translate(_DEVA_DIGITS))):
        return "numbers"
    letters = [c for c in hi if c.isalpha()]
    deva = sum("ऀ" <= c <= "ॿ" for c in letters)
    if not letters or deva < 0.6 * len(letters):
        return "script"
    en_words = set(re.findall(r"[A-Za-z][\w/%.]*", en))
    for tok in re.findall(r"\S+", hi):
        if re.search(r"[A-Za-z]", tok):
            core = tok.strip(".,;:()।")
            if re.search(r"[ऀ-ॿ]", core) or core not in en_words:
                return "script"
    if bool(_NEG_EN.search(en)) != bool(_NEG_HI.search(hi)):
        return "negation"
    if missing_terms(en, hi):
        return "glossary"
    if recall(en, back) < MIN_RECALL:
        return "meaning"
    return None


_CACHE: dict[str, str | None] = {}  # English -> checked Hindi, or None if refused


def translate(sentences: list[str]) -> dict[str, str]:
    """English -> checked Hindi for the sentences that pass the gate; the others are left out. One batch."""
    if not sentences or not available():
        return {}
    todo = [s for s in dict.fromkeys(sentences) if s not in _CACHE]
    if todo:
        his = _run(todo, SRC, TGT)
        backs = _run(his, TGT, SRC)
        for en, hi, back in zip(todo, his, backs, strict=True):
            _CACHE[en] = None if problem(en, hi, back) else hi.rstrip("।. ")
    return {s: _CACHE[s] for s in sentences if _CACHE.get(s)}


def explain(en: str) -> dict:
    """For checks and the report: the Hindi, the back-translation and the gate's verdict."""
    hi = _run([en], SRC, TGT)[0]
    back = _run([hi], TGT, SRC)[0]
    return {
        "en": en,
        "hi": hi,
        "back": back,
        "recall": round(recall(en, back), 2),
        "problem": problem(en, hi, back),
    }
