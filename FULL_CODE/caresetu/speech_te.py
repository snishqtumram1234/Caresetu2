"""The words the Telugu audio speaks (DRAFT, behind the CARESETU_TELUGU switch): the Telugu fridge sheet with
every number written as Telugu words, the same rules and the same check as speech_hi.

A voice reading digits can change them ("100.4" became "1004" in our Hindi test), so the audio never reads
digits. check() proves the numbers spoken are exactly the numbers on the sheet; any problem means no audio.
Never spoken: the patient's name, age, hospital, ids. Drug names and letter-digit codes (HbA1c, D3, 2D) stay
as printed.
"""

from __future__ import annotations

import re

from . import phrases_te as P

ONES = P.ONES  # 0-19
TENS = P.TENS  # 20-90
HUNDRED_ALONE, HUNDRED_AND, HUNDREDS, HUNDREDS_OF = "వంద", "నూట", "వందలు", "వందల"
THOUSAND_ALONE, THOUSANDS, THOUSANDS_OF = "వెయ్యి", "వేలు", "వేల"
POINT, OVER, TO = P.POINT, "బై", "నుండి"
ONE_BEFORE_NOUN = "ఒక"  # "1 మాత్ర" is said "ఒక మాత్ర"
_ONES_VALUE = {w: i for i, w in enumerate(ONES)} | {ONE_BEFORE_NOUN: 1}
_TENS_VALUE = {w: t * 10 for t, w in TENS.items()}
_HALVES = ["అర", "ఒకటిన్నర", "రెండున్నర", "మూడున్నర", "నాలుగున్నర", "ఐదున్నర", "ఆరున్నర", "ఏడున్నర",
           "ఎనిమిదిన్నర", "తొమ్మిదిన్నర"]  # fmt: skip
HALF_WORDS = {w: i + 0.5 for i, w in enumerate(_HALVES)}

MONTHS = P.MONTHS

UNITS = [
    ("mg/dl", "మిల్లీగ్రాములు పర్ డెసిలీటర్"),
    ("mcg", "మైక్రోగ్రాములు"),
    ("mg", "మిల్లీగ్రాములు"),
    ("ml", "మిల్లీలీటర్లు"),
    ("kg", "కిలోలు"),
    ("IU", "ఇంటర్నేషనల్ యూనిట్లు"),
    ("units", "యూనిట్లు"),
    ("unit", "యూనిట్"),
    ("puffs", "పఫ్‌లు"),
    ("puff", "పఫ్"),
    ("g", "గ్రాములు"),
]
_UNIT_RE = re.compile(r"(?<![A-Za-z0-9/])(" + "|".join(re.escape(u) for u, _ in UNITS) + r")(?![A-Za-z0-9/])")
_UNIT_WORD = dict(UNITS)
_TEMP_RE = re.compile(r"(\d)\s*([FC])(?![A-Za-z])")
_PERCENT_RE = re.compile(r"(\d)\s*%")
_CODE_RE = re.compile(r"(?<![\w-])(?=[\w-]*[A-Za-z])(?=[\w-]*\d)[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*(?![\w-])")
_ISO_TE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2}) \(([^,()]+), (\d{1,2}) (\S+) (\d{4})\)")
_ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
_RANGE_RE = re.compile(rf"({_NUM})-({_NUM})(?!\d|\.\d)")  # a full stop may follow (Telugu ends with ".")
_FRACTION_RE = re.compile(rf"({_NUM})/({_NUM})(?!\d|\.\d)")
_HALF_RE = re.compile(r"(\d*)½")
_ONE_NOUN_RE = re.compile(r"(?<![\d.,])1(?![\d.,½])(?= [^\d\s])")  # '1 మాత్ర', not '1.5' or '1 2'
_PLAIN_RE = re.compile(_NUM)
_MARK = 0xE000


def int_words(n: int) -> str:
    return P.int_words(n)


def number_words(token: str) -> str:
    """'100.4' -> 'వంద పాయింట్ నాలుగు'; '8,200' -> 'ఎనిమిది వేల రెండు వందలు'."""
    token = token.replace(",", "")
    whole, _, frac = token.partition(".")
    out = int_words(int(whole))
    if frac:
        out += f" {POINT} " + " ".join(ONES[int(d)] for d in frac)
    return out


def _half(m: re.Match) -> str:
    whole = int(m.group(1) or 0)
    return _HALVES[whole] if whole < len(_HALVES) else f"{int_words(whole)} {_HALVES[0]}"


def _iso_te(m: re.Match) -> str:
    y, mo, d, weekday, d2, month, y2 = m.groups()
    if (int(y), int(mo), int(d)) != (int(y2), MONTHS.index(month) + 1 if month in MONTHS else -1, int(d2)):
        raise ValueError(f"date written two ways that do not agree: {m.group(0)}")
    return f"{int(d)} {month} {y}, {weekday}"


def _iso(m: re.Match) -> str:
    y, mo, d = (int(x) for x in m.groups())
    return f"{d} {MONTHS[mo - 1]} {y}"


def dedupe_dates(text: str) -> str:
    return _ISO_RE.sub(_iso, _ISO_TE_RE.sub(_iso_te, text))


def to_speech(text: str) -> str:
    """One sheet line -> the words to speak. Raises ValueError if a digit would still be read aloud."""
    text = dedupe_dates(text).replace("✔", "1").replace(" → ", ", ")
    codes: list[str] = []

    def keep(m: re.Match) -> str:
        codes.append(m.group(0))
        return chr(_MARK + len(codes) - 1)

    text = _CODE_RE.sub(keep, text)
    temp = {"F": "డిగ్రీల ఫారెన్‌హీట్", "C": "డిగ్రీల సెల్సియస్"}
    text = _TEMP_RE.sub(lambda m: f"{m.group(1)} {temp[m.group(2)]}", text)
    text = _PERCENT_RE.sub(r"\1 శాతం", text)
    text = _UNIT_RE.sub(lambda m: _UNIT_WORD[m.group(1)], text)
    text = _RANGE_RE.sub(
        lambda m: (
            number_words(m.group(1))
            + (" " if m.group(1) == m.group(2) else f" {TO} ")
            + number_words(m.group(2))
        ),
        text,
    )
    text = _FRACTION_RE.sub(lambda m: f"{number_words(m.group(1))} {OVER} {number_words(m.group(2))}", text)
    text = _HALF_RE.sub(_half, text)
    text = _ONE_NOUN_RE.sub(ONE_BEFORE_NOUN, text)
    text = _PLAIN_RE.sub(lambda m: number_words(m.group(0)), text)
    if re.search(r"[0-9½]", text):
        raise ValueError(f"a digit would be read aloud: {text}")
    text = re.sub(f"[{chr(_MARK)}-{chr(_MARK + 4095)}]", lambda m: codes[ord(m.group(0)) - _MARK], text)
    if re.search(r"[\x00-\x08\x0b-\x1f\ue000-\uf8ff]", text):
        raise ValueError(f"an internal marker was left in the speech: {text!r}")
    return text


def spoken_numbers(text: str) -> list[float]:
    """Every number in a line, in order: digits and Telugu number words alike (both sides of check())."""
    text = dedupe_dates(text).replace("✔", "1")
    text = _CODE_RE.sub(" ", text)
    text = _HALF_RE.sub(lambda m: f" {int(m.group(1) or 0) + 0.5} ", text)
    tokens = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?|[^\s\d,.;:()/!?\-–—]+", text)
    out: list[float] = []
    total, current, last, decimals = 0, None, None, None

    def flush():
        nonlocal total, current, last, decimals
        if current is not None or total:
            value = total + (current or 0)
            if decimals:
                value = float(f"{value}.{''.join(str(d) for d in decimals)}")
            out.append(float(value))
        total, current, last, decimals = 0, None, None, None

    for tok in tokens:
        if decimals is not None:
            if tok in _ONES_VALUE and tok != ONE_BEFORE_NOUN and _ONES_VALUE[tok] < 10:
                decimals.append(_ONES_VALUE[tok])
                continue
            flush()
        if re.fullmatch(r"[\d,]+(?:\.\d+)?", tok):
            flush()
            out.append(float(tok.replace(",", "")))
        elif tok in HALF_WORDS:
            flush()
            out.append(HALF_WORDS[tok])
        elif tok in _ONES_VALUE:
            if last in ("ones",):  # two ones-words in a row are two numbers
                flush()
            current = (current or 0) + _ONES_VALUE[tok]
            last = "ones"
        elif tok in _TENS_VALUE:
            if last in ("ones", "tens"):
                flush()
            current = (current or 0) + _TENS_VALUE[tok]
            last = "tens"
        elif tok == HUNDRED_ALONE:
            if last in ("ones", "tens"):
                flush()
            current = (current or 0) + 100
            last = "mult"
        elif tok == HUNDRED_AND:
            if last in ("ones", "tens"):
                flush()
            current = (current or 0) + 100
            last = "mult"
        elif tok in (HUNDREDS, HUNDREDS_OF):
            current = (current or 1) * 100
            last = "mult"
        elif tok == THOUSAND_ALONE:
            if last in ("ones", "tens"):
                flush()
            total += 1000
            current, last = None, "mult"
        elif tok in (THOUSANDS, THOUSANDS_OF):
            total += (current or 1) * 1000
            current, last = None, "mult"
        elif tok == POINT and (current is not None or total):
            decimals = []
        else:
            flush()
    flush()
    return out


INTRO = P.SPEECH_INTRO
OUTRO = P.UNCLEAR


def sheet_lines(ctx: dict) -> list[str]:
    """The Telugu sheet (views.sheet_model(res, 'te')) as lines to speak, in the sheet's order."""
    ui = ctx["ui"]
    lines = [INTRO]
    if ctx["warnings"]:
        lines.append(ui["warning"] + ".")
        lines += ctx["warnings"]
    rows = ctx["rows"]
    if rows:
        lines.append(f"{ui['medicines']}. మొత్తం {len(rows)} మందులు.")
        if ui.get("packet"):
            lines.append(ui["packet"])
        labels = ctx["slot_header"]
        for i, r in enumerate(rows, 1):
            parts = [f"{ui['medicine']} {i}: {r.name}"]
            if r.dose:
                parts.append(r.dose)
            if r.slots:
                labs = list(labels) + [""] * (len(r.slots) - len(labels))
                parts.append(
                    ", ".join(
                        f"{lab}: {amt}" if lab else amt
                        for lab, amt in zip(labs, r.slots, strict=False)
                        if amt
                    )
                )
            if r.when:
                parts.append(r.when)
            if getattr(r, "time_missing", False) and ui.get("ask_time"):
                parts.append(ui["ask_time"].strip("()"))
            if r.food:
                parts.append(r.food)
            if r.how_long:
                parts.append(r.how_long)
            parts += r.notes
            lines.append(". ".join(p.rstrip("।. ") for p in parts if p) + ".")
    if ctx["continue_previous"]:
        lines.append(ctx["continue_previous"])
    if ctx["stops"]:
        lines.append(ui["stop"] + ".")
        lines += ctx["stops"]
    if ctx["pending"]:
        lines.append(ui["pending"] + ".")
        lines += ctx["pending"]
    if ctx["visits"]:
        lines.append(ui["visits"] + ".")
        lines += ctx["visits"]
    for title, items in ctx["advice"]:
        lines.append(title + ".")
        lines += items
    lines.append(OUTRO)
    return lines


def build(ctx: dict) -> tuple[str, list[str]]:
    """-> (speech text, problems). The speech is used only if problems is empty."""
    lines = sheet_lines(ctx)
    spoken, problems = [], []
    for line in lines:
        try:
            s = to_speech(line)
        except Exception as e:  # any failure means: no audio for this plan (never a guess)
            problems.append(f"{type(e).__name__}: {e}")
            continue
        if spoken_numbers(line) != spoken_numbers(s):
            problems.append(f"numbers differ: {line!r} -> {s!r}")
        if [c for c in _CODE_RE.findall(dedupe_dates(line)) if c not in s]:
            problems.append(f"a code was not kept as written: {line!r} -> {s!r}")
        spoken.append(s)
    text = "\n".join(spoken)
    for r in ctx["rows"]:
        if to_speech(r.name) not in text:
            problems.append(f"medicine not spoken: {r.name}")
    for private in (ctx.get("patient"), ctx.get("hospital")):
        if private and private != "the hospital" and private in text:
            problems.append("the speech would contain the patient's name or hospital")
    return text, problems
