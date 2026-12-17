"""The words the Hindi audio speaks: the approved Hindi fridge sheet, every number written as Hindi words.

Why: a voice reading digits can change them. In our listening test (2026-12-17) one offline voice read
"100.4" as "1004" and "19 जून 2026" as "1 जून 202". So the audio never reads digits: each number becomes
words by fixed rules here, and check() proves the numbers spoken are exactly the numbers on the sheet.

What is spoken: the sheet's own lines, in the sheet's order (danger signs, medicines, stops, visits, advice).
Never spoken: the patient's name, age, hospital, ids. Drug names stay as printed (Latin letters, as on the
packet). Codes that mix letters and digits (HbA1c, D3, 2D) stay as written.
"""

from __future__ import annotations

import re

from . import phrases_hi as P

# 0-99: each Hindi number has its own word. Checked against the Hindustani numerals table (en.wikipedia.org,
# fetched 2026-12-17; transliterated there); the three spelling variants follow that table (31, 79, 6).
_WORDS = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ "
    "दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
    "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस "
    "तीस इकत्तीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
    "चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास "
    "पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ "
    "साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर "
    "सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी "
    "अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी "
    "नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()
assert len(_WORDS) == 100
_VALUE = {w: i for i, w in enumerate(_WORDS)}
HUNDRED, THOUSAND, LAKH, POINT, OVER = "सौ", "हज़ार", "लाख", "दशमलव", "बटा"
HALF_WORDS = {"आधा": 0.5, "आधी": 0.5, "आधे": 0.5, "डेढ़": 1.5, "ढाई": 2.5}

MONTHS = P.MONTHS  # the same spellings the Hindi writer prints

# units, spoken in full. F and C only right after a number (temperature).
UNITS = [
    ("mg/dl", "मिलीग्राम प्रति डेसीलीटर"),
    ("mcg", "माइक्रोग्राम"),
    ("mg", "मिलीग्राम"),
    ("ml", "मिलीलीटर"),
    ("kg", "किलो"),
    ("IU", "इंटरनेशनल यूनिट"),
    ("units", "यूनिट"),
    ("unit", "यूनिट"),
    ("puffs", "पफ"),
    ("puff", "पफ"),
    ("g", "ग्राम"),
]
_UNIT_RE = re.compile(r"(?<![A-Za-z0-9/])(" + "|".join(re.escape(u) for u, _ in UNITS) + r")(?![A-Za-z0-9/])")
_UNIT_WORD = dict(UNITS)
_TEMP_RE = re.compile(r"(\d)\s*([FC])(?![A-Za-z])")
_PERCENT_RE = re.compile(r"(\d)\s*%")
# a token with both letters and digits is a name or a code: kept as written (HbA1c, D3, 2D, Uprise-D3)
_CODE_RE = re.compile(r"(?<![\w-])(?=[\w-]*[A-Za-z])(?=[\w-]*\d)[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*(?![\w-])")
_ISO_HI_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2}) \(([^,()]+), (\d{1,2}) (\S+) (\d{4})\)")
_ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
_RANGE_RE = re.compile(rf"({_NUM})-({_NUM})(?![\d.])")
_FRACTION_RE = re.compile(rf"({_NUM})/({_NUM})(?![\d.])")
_HALF_RE = re.compile(r"(\d*)½")
_PLAIN_RE = re.compile(_NUM)
_MARK = 0xE000  # Unicode private-use characters: never in sheet text, never digits


def int_words(n: int) -> str:
    if n < 0:
        raise ValueError(n)
    if n < 100:
        return _WORDS[n]
    parts = []
    for size, word in ((100000, LAKH), (1000, THOUSAND), (100, HUNDRED)):
        if n >= size:
            parts.append(f"{int_words(n // size)} {word}")
            n %= size
    if n:
        parts.append(_WORDS[n])
    return " ".join(parts)


def number_words(token: str) -> str:
    """'100.4' -> 'एक सौ दशमलव चार'; '3.125' -> 'तीन दशमलव एक दो पाँच'; '8,200' -> 'आठ हज़ार दो सौ'."""
    token = token.replace(",", "")
    whole, _, frac = token.partition(".")
    out = int_words(int(whole))
    if frac:
        out += f" {POINT} " + " ".join(_WORDS[int(d)] for d in frac)
    return out


def _half(m: re.Match) -> str:
    whole = m.group(1)
    if not whole:
        return "आधी"
    return {"1": "डेढ़", "2": "ढाई"}.get(whole, f"{int_words(int(whole))} और आधी")


def _iso_hi(m: re.Match) -> str:
    """'2026-06-05 (शुक्रवार, 5 जून 2026)' -> '5 जून 2026, शुक्रवार': the same date said once, in Hindi."""
    y, mo, d, weekday, d2, month, y2 = m.groups()
    if (int(y), int(mo), int(d)) != (int(y2), MONTHS.index(month) + 1 if month in MONTHS else -1, int(d2)):
        raise ValueError(f"date written two ways that do not agree: {m.group(0)}")
    return f"{int(d)} {month} {y}, {weekday}"


def _iso(m: re.Match) -> str:
    y, mo, d = (int(x) for x in m.groups())
    return f"{d} {MONTHS[mo - 1]} {y}"


def dedupe_dates(text: str) -> str:
    """The sheet writes each visit date twice (2026-06-05 and 5 जून 2026). Speak it once."""
    return _ISO_RE.sub(_iso, _ISO_HI_RE.sub(_iso_hi, text))


def to_speech(text: str) -> str:
    """One sheet line -> the words to speak. Raises ValueError if a digit would still be read aloud."""
    text = dedupe_dates(text).replace("✔", "1").replace(" → ", ", ")  # taper arrows: a pause, not a symbol
    codes: list[str] = []

    def keep(m: re.Match) -> str:  # a placeholder with no digit in it, so the number rules cannot touch it
        codes.append(m.group(0))
        return chr(_MARK + len(codes) - 1)

    text = _CODE_RE.sub(keep, text)
    temp = {"F": "फ़ारेनहाइट", "C": "सेल्सियस"}
    text = _TEMP_RE.sub(lambda m: f"{m.group(1)} डिग्री {temp[m.group(2)]}", text)
    text = _PERCENT_RE.sub(r"\1 प्रतिशत", text)
    text = _UNIT_RE.sub(lambda m: _UNIT_WORD[m.group(1)], text)
    text = _RANGE_RE.sub(
        lambda m: (
            number_words(m.group(1)) + (" " if m.group(1) == m.group(2) else " से ") + number_words(m.group(2))
        ),
        text,
    )
    text = _FRACTION_RE.sub(lambda m: f"{number_words(m.group(1))} {OVER} {number_words(m.group(2))}", text)
    text = _HALF_RE.sub(_half, text)
    text = _PLAIN_RE.sub(lambda m: number_words(m.group(0)), text)
    if re.search(r"[0-9½]", text):
        raise ValueError(f"a digit would be read aloud: {text}")
    text = re.sub(f"[{chr(_MARK)}-{chr(_MARK + 4095)}]", lambda m: codes[ord(m.group(0)) - _MARK], text)
    if re.search(r"[\x00-\x08\x0b-\x1f\ue000-\uf8ff]", text):
        raise ValueError(f"an internal marker was left in the speech: {text!r}")
    return text


def spoken_numbers(text: str) -> list[float]:
    """Every number in a line, in order: digits ('100.4', '½', '1½') and Hindi number words alike.
    Used on both sides of check(), so the sheet and the speech are compared the same way."""
    text = dedupe_dates(text).replace("✔", "1")
    text = _CODE_RE.sub(" ", text)
    text = _HALF_RE.sub(lambda m: f" {int(m.group(1) or 0) + 0.5} ", text)
    tokens = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?|[^\s\d,.;:()/।!?\-–—]+", text)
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
            if tok in _VALUE and _VALUE[tok] < 10:
                decimals.append(_VALUE[tok])
                continue
            flush()
        if re.fullmatch(r"[\d,]+(?:\.\d+)?", tok):
            flush()
            out.append(float(tok.replace(",", "")))
        elif tok in HALF_WORDS:
            flush()
            out.append(HALF_WORDS[tok])
        elif tok in _VALUE:
            if last == "unit":
                flush()
            current = (current or 0) + _VALUE[tok]
            last = "unit"
        elif tok == HUNDRED:
            current = (current or 1) * 100
            last = "mult"
        elif tok in (THOUSAND, LAKH):
            total += (current or 1) * (1000 if tok == THOUSAND else 100000)
            current, last = None, "mult"
        elif tok == POINT and (current is not None or total):
            decimals = []
        else:
            flush()
    flush()
    return out


# the audio's own first and last sentence (also on the Hindi checking sheet, scripts/hindi_check_sheet.py)
INTRO = "यह आपकी दवाइयों और देखभाल की योजना है। डॉक्टर या नर्स ने इसे जाँचकर मंज़ूरी दी है।"
INTRO_EN = "This is your medicines and care plan. A doctor or nurse has checked and approved it."
OUTRO = "अगर कुछ भी समझ न आए, तो कोई भी दवा बदलने से पहले अपने डॉक्टर या नर्स से पूछें।"
OUTRO_EN = "If anything is unclear, ask your doctor or nurse before changing any medicine."


def sheet_lines(ctx: dict) -> list[str]:
    """The approved Hindi sheet (views.sheet_model(res, 'hi')) as lines to speak, in the sheet's order.
    Name, age, discharge date, hospital and ids are left out on purpose."""
    ui = ctx["ui"]
    lines = [INTRO]
    if ctx["warnings"]:
        lines.append(ui["warning"] + "।")
        lines += ctx["warnings"]
    rows = ctx["rows"]
    if rows:
        lines.append(f"{ui['medicines']}। कुल {len(rows)} दवाइयाँ।")
        if ui.get("packet"):
            lines.append(ui["packet"])
        labels = ctx["slot_header"]
        for i, r in enumerate(rows, 1):
            parts = [f"{ui['medicine']} {i}: {r.name}"]
            if r.dose:
                parts.append(r.dose)
            if r.slots:
                labs = list(labels) + [""] * (len(r.slots) - len(labels))  # never drop an amount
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
            lines.append("। ".join(p.rstrip("।. ") for p in parts if p) + "।")
    if ctx["continue_previous"]:
        lines.append(ctx["continue_previous"])
    if ctx["stops"]:
        lines.append(ui["stop"] + "।")
        lines += ctx["stops"]
    if ctx["pending"]:
        lines.append(ui["pending"] + "।")
        lines += ctx["pending"]
    if ctx["visits"]:
        lines.append(ui["visits"] + "।")
        lines += ctx["visits"]
    for title, items in ctx["advice"]:
        lines.append(title + "।")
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
