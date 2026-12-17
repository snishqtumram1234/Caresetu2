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

import hashlib
import json
import os
import re
import threading
import time
from functools import lru_cache
from pathlib import Path

from . import config
from .mt_glossary import covered_words, missing_terms, with_hints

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
    "daily": "day",
    "everyday": "day",
    "inside": "indoor",
    "indoors": "indoor",
    "house": "indoor",
    "home": "indoor",
    "common": "normal",
    "regular": "normal",
    "usual": "normal",
    "alone": "only",
    "just": "only",
    "solely": "only",
}
N_BEST = 4  # translations tried per line; the first that passes every check is used
# Hindi says 'until X' as 'जब तक X नहीं': that नहीं is not a negation of the instruction
_UNTIL_EN = re.compile(r"\b(?:until|till)\b", re.I)
_UNTIL_HI = re.compile(r"जब तक[^,;।]*?नहीं")


def model_dir() -> Path:
    return Path(os.environ.get("CARESETU_MT_DIR") or config.ROOT / "models" / "nllb_ct2")


_LOCK = threading.RLock()  # one translation at a time (the app's warm-up thread and its requests)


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
    return [h[0] for h in _run_n(sentences, src, tgt, 1)]


def _run_n(sentences: list[str], src: str, tgt: str, n: int) -> list[list[str]]:
    """The n best translations of each sentence, best first, without repeats."""
    tr, sp = _engine()
    toks = [[src] + sp.encode(s, out_type=str) + ["</s>"] for s in sentences]
    out = tr.translate_batch(
        toks,
        target_prefix=[[tgt]] * len(sentences),
        beam_size=max(4, n),
        num_hypotheses=n,
        max_decoding_length=256,
    )
    return [list(dict.fromkeys(sp.decode(h[1:]).strip() for h in o.hypotheses)) for o in out]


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


def recall(en: str, back: str, hi: str = "") -> float:
    """Share of the English content words that come back. A glossary word whose fixed Hindi is in `hi` counts
    as back: its Hindi is known right, whatever word the back-translation picks (दाल -> 'cereals')."""
    known = {_norm(w) for w in covered_words(en, hi)} if hi else set()
    want = _content(en)
    if not want:
        return 1.0
    return len(want & (_content(back) | known)) / len(want)


def problem(en: str, hi: str, back: str) -> str | None:
    """Why this machine Hindi must not be used (None if it passes every check)."""
    p = quick_problem(en, hi)
    if p:
        return p
    if recall(en, back, hi) < MIN_RECALL:
        return "meaning"
    return None


def quick_problem(en: str, hi: str) -> str | None:
    """The checks that need no back-translation: numbers, script, negation, glossary."""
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
    hi_neg = _UNTIL_HI.sub("जब तक", hi) if _UNTIL_EN.search(en) else hi
    if bool(_NEG_EN.search(en)) != bool(_NEG_HI.search(hi_neg)):
        return "negation"
    if missing_terms(en, hi):
        return "glossary"
    return None


_CACHE: dict[str, str | None] = {}  # English -> checked Hindi, or None if refused
_DISK: Path | None = None  # set by the web app only; the command-line runs never read or write it


def _cache_version() -> str:
    """Changes with the gate code, the glossary or the model, so an old saved result is never reused."""
    h = hashlib.sha256()
    here = Path(__file__).resolve().parent
    for name in ("mt_hi.py", "mt_glossary.py"):
        h.update((here / name).read_bytes())
    m = model_dir() / "model.bin"
    h.update(str(m.stat().st_size if m.exists() else 0).encode())
    return h.hexdigest()[:16]


def use_disk_cache(path: Path) -> int:
    """Keep checked results in `path` across restarts (web app). Returns how many were loaded."""
    global _DISK
    with _LOCK:
        _DISK = path
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0
        if saved.get("version") != _cache_version():
            return 0  # made by another gate, glossary or model: translate again
        _CACHE.update({en: hi for en, hi in saved.get("lines", {}).items() if en not in _CACHE})
        return len(saved.get("lines", {}))


def _save_disk() -> None:
    if _DISK is None:
        return
    _DISK.parent.mkdir(parents=True, exist_ok=True)
    tmp = _DISK.with_suffix(".tmp")
    data = {"version": _cache_version(), "lines": _CACHE}
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    tmp.replace(_DISK)


def warm_up() -> float | None:
    """Load the model and run one line, so the first real summary does not wait for it. Seconds, or None."""
    t = time.time()
    with _LOCK:
        if not available():
            return None
        _run_n(["Keep the wound clean and dry"], SRC, TGT, 1)
    return time.time() - t


def translate(sentences: list[str]) -> dict[str, str]:
    """English -> checked Hindi for the sentences that pass the gate; the others are left out. One batch."""
    if not sentences or not available():
        return {}
    with _LOCK:
        return _translate(sentences)


def _translate(sentences: list[str]) -> dict[str, str]:
    todo = [s for s in dict.fromkeys(sentences) if s not in _CACHE]
    if todo:
        cands = dict(zip(todo, _run_n(todo, SRC, TGT, N_BEST), strict=True))
        # a second try with hints, for lines whose hard words the translator is known to get wrong
        hinted = {en: h for en in todo if (h := with_hints(en))}
        if hinted:
            for en, hs in zip(hinted, _run_n(list(hinted.values()), SRC, TGT, N_BEST), strict=True):
                cands[en] = cands[en] + [h for h in hs if h not in cands[en]]
        for en in todo:
            _CACHE[en] = None
        # try candidates in order (the best plain translation first); back-translate only those that pass the
        # quick checks, one batch per round
        for rnd in range(max(len(hs) for hs in cands.values())):
            pairs = [
                (en, hs[rnd])
                for en, hs in cands.items()
                if _CACHE[en] is None and rnd < len(hs) and not quick_problem(en, hs[rnd])
            ]
            if not pairs:
                continue
            for (en, hi), back in zip(pairs, _run([hi for _, hi in pairs], TGT, SRC), strict=True):
                if recall(en, back, hi) >= MIN_RECALL:
                    _CACHE[en] = hi.rstrip("।. ")
        _save_disk()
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
