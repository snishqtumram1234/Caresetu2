"""Training data for the line model (ML plan, phase A).

`label_lines(text)` gives every non-blank line of a summary one label, taken from the rule engine
(sections + find_meds). The rule engine scores 1.0 on dev and raises 0 alarms on all 2,000 pack
summaries, so its line labels are used as training labels.

`make_variant(rows, seed)` rewrites a labelled summary in another format: headings renamed to names the
rules do not know, dropped, re-cased or moved; tables turned into lists; codes written as words
("BD" -> "twice a day", "x 5/7" -> "for five days"); other bullets, case and spacing. The meaning of every
line and its label stay the same, so the model can be trained and tested on formats the rules never saw.
No operation changes a dose, a number or a drug name (the words-for-codes operation writes the duration
count as a word, which is the same number).
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field

from .find_meds import classify
from .normalize import normalize
from .sections import ADVICE_SUBHEADINGS, HEADINGS, heading_key, split_sections

LABELS = (
    "HEADER",  # hospital / patient block before the first section
    "HEADING",  # a section heading or advice sub-heading line with no text of its own
    "NARRATIVE",  # diagnosis, history, hospital course, procedure, investigations, condition
    "MED",  # a discharge medicine to take (taper step rows included)
    "STOP",  # a medicine to stop / not to take
    "MED_OTHER",  # other lines of the medicine block: table borders and header row, 'continue previous ...'
    "WARN",
    "DIET",
    "ACTIVITY",
    "WOUND",
    "ADVICE",
    "FOLLOWUP",
    "FOOTER",
)

_SECTION_LABEL = {
    "diagnosis": "NARRATIVE",
    "history": "NARRATIVE",
    "course": "NARRATIVE",
    "procedure": "NARRATIVE",
    "investigations": "NARRATIVE",
    "condition": "NARRATIVE",
    "medications": "MED_OTHER",
    "stop": "STOP",
    "advice": "ADVICE",
    "warning_signs": "WARN",
    "follow_up": "FOLLOWUP",
    "footer": "FOOTER",
}
_ADVICE_LABEL = {"diet": "DIET", "activity": "ACTIVITY", "wound": "WOUND", "other": "ADVICE"}
_KIND_LABEL = {
    "medicine": "MED",
    "taper_step": "MED",
    "stop": "STOP",
    "negated": "STOP",
    "continue_previous": "MED_OTHER",
    "nonmed": "MED_OTHER",
}
_HEAD_NAME_RE = re.compile(r"^([A-Za-z][A-Za-z /&().'-]{0,60}?)\s*(?::|\s-)(?:\s+(.*))?$")
_SUB_NAME_RE = re.compile(r"^( {1,6})([A-Za-z][A-Za-z ]{1,30}?)\s*:\s*(.*)$")
_SUB_TO_KEY = {name: key for key, names in ADVICE_SUBHEADINGS.items() for name in names}


def label_lines(text: str) -> list[tuple[str, str]]:
    """[(line, label)] for every non-blank line of the normalised summary, in order."""
    norm = normalize(text)
    lines = norm.split("\n")
    sec = split_sections(norm)
    lab: dict[int, str] = {}
    for ln in sec.header:
        lab[ln.no] = "HEADER"
    for key, lns in sec.parts.items():
        for ln in lns:
            lab[ln.no] = _SECTION_LABEL.get(key, "NARRATIVE")
    for key, lns in sec.advice.items():
        for ln in lns:
            lab[ln.no] = _ADVICE_LABEL.get(key, "ADVICE")
    for ml in classify(sec):
        lab[ml.line.no] = _KIND_LABEL.get(ml.kind, "MED_OTHER")
    rows = []
    for no, raw in enumerate(lines):
        if raw.strip():
            rows.append((raw, lab.get(no) or ("HEADING" if _is_heading_line(raw) else "UNLABELLED")))
    return rows


def _is_heading_line(raw: str) -> bool:
    if heading_key(raw):
        return True
    m = _SUB_NAME_RE.match(raw)
    return bool(m and m.group(2).strip().lower() in _SUB_TO_KEY)


def known_heading(text: str) -> bool:
    """True if the rules would read `text` as a section heading (compared at column 0)."""
    return heading_key(text.strip()) is not None


# ---------------------------------------------------------------- format variants

# Heading names the rules do not know (checked below and by tests/test_linedata.py). v2.9 taught the rules
# common wordings ('Home medicines', 'Warning signs', 'Next visit', 'Food'...); the line model was trained
# with those names in this list, and the list now holds only names the rules still do not know.
# v2.25 taught the rules more ('Revisit', 'Lifestyle', 'Impression', 'Labs', 'Summary of stay', 'Nutrition',
# 'Also'...): the outputs/ml/lines.jsonl rewrites were made with those names; new unknown names replace them.
UNKNOWN_NAMES: dict[str, list[str]] = {
    "medications": [
        "Continue the following",
        "To be taken regularly",
        "Treatment plan",
        "Going home with",
        "Regular treatment",
    ],
    "stop": ["Avoid the following", "Hold these", "No longer needed"],
    "warning_signs": ["Seek care at once if", "Alarm symptoms", "Watch out for"],
    "follow_up": ["See us again", "Coming back on", "Return visit"],
    "advice": ["Recommendations", "Self care", "Precautions"],
    "diagnosis": ["Conditions treated", "Clinical impression", "What you had"],
    "history": ["Reason for admission", "Complaints on arrival", "Why you came"],
    "course": ["Treatment given", "Events during stay", "What we did"],
    "procedure": ["Operation", "Procedures performed"],
    "investigations": ["Test results", "Reports"],
    "condition": ["Discharge status", "On discharge"],
    "diet": ["Meals", "What to eat"],
    "activity": ["Movement", "Rest and activity", "Mobility"],
    "wound": ["Incision care", "Scar care", "Site care"],
    "other": ["Additional", "Further points"],
}
_KNOWN = {n for names in HEADINGS.values() for n in names} | set(_SUB_TO_KEY)
assert not {n.lower() for names in UNKNOWN_NAMES.values() for n in names} & _KNOWN
assert not [n for names in UNKNOWN_NAMES.values() for n in names if heading_key(n) or heading_key(n + ":")]

_NUM_WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()
_UNITS = {"7": "day", "52": "week", "12": "month"}
_DUR_RE = re.compile(r"\bx\s*(\d{1,2})\s*/\s*(7|52|12)\b")
_CODE_WORDS = [
    (re.compile(r"\bBD\b|\bBID\b"), "twice a day"),
    (re.compile(r"\bOD\b"), "once a day"),
    (re.compile(r"\bTDS\b|\bTID\b"), "three times a day"),
    (re.compile(r"\bQID\b"), "four times a day"),
    (re.compile(r"\bHS\b"), "at bedtime"),
    (re.compile(r"\bSOS\b"), "only when needed"),
    (re.compile(r"\bPC\b"), "after food"),
    (re.compile(r"\bAC\b"), "before food"),
]
_BULLET_RE = re.compile(r"^(\s*)(?:\(?\d{1,2}[.)]|[-•*])\s+")
_BORDER_RE = re.compile(r"^\s*\+[-+=]+\+?\s*$")
_CONTENT = {
    "MED",
    "STOP",
    "WARN",
    "DIET",
    "ACTIVITY",
    "WOUND",
    "ADVICE",
    "FOLLOWUP",
    "NARRATIVE",
    "MED_OTHER",
}


@dataclass
class Variant:
    rows: list[tuple[str, str]]
    ops: list[str] = field(default_factory=list)


def _dur_words(m: re.Match) -> str:
    n = int(m.group(1))
    unit = _UNITS[m.group(2)]
    word = _NUM_WORDS[n] if n < len(_NUM_WORDS) else str(n)
    return f"for {word} {unit}{'' if n == 1 else 's'}"


def _words_for_codes(rows, rng):
    out = []
    for text, lab in rows:
        if lab in ("MED", "STOP"):
            text = _DUR_RE.sub(_dur_words, text)
            for rx, words in _CODE_WORDS:
                text = rx.sub(words, text)
        out.append((text, lab))
    return out


def _heading_key_any(text: str) -> tuple[str, str, str, str] | None:
    """(key, indent, name, rest) for a top-level heading or an advice sub-heading."""
    hk = heading_key(text)
    if hk:
        m = _HEAD_NAME_RE.match(text)
        return hk[0], "", m.group(1), hk[1]
    m = _SUB_NAME_RE.match(text)
    if m and m.group(2).strip().lower() in _SUB_TO_KEY:
        return _SUB_TO_KEY[m.group(2).strip().lower()], m.group(1), m.group(2), m.group(3)
    return None


def _style_heading(name: str, rng: random.Random) -> str:
    return rng.choice(
        [f"{name}:", name, f"{name.upper()}:", name.upper(), f"## {name}", f"**{name}**", f"{name.lower()}:"]
    )


def _rename_headings(rows, rng):
    out = []
    for text, lab in rows:
        hk = _heading_key_any(text)
        if hk:
            key, indent, _, rest = hk
            new = indent + _style_heading(rng.choice(UNKNOWN_NAMES[key]), rng)
            text = f"{new} {rest}" if rest else new
        out.append((text, lab))
    return out


def _drop_headings(rows, rng):
    out = []
    for text, lab in rows:
        if lab == "HEADING" and rng.random() < 0.8:
            continue
        out.append((text, lab))
    return out


def _heading_case(rows, rng):
    how = rng.choice(["lower", "title", "nocolon", "lower_nocolon"])
    out = []
    for text, lab in rows:
        if lab == "HEADING":
            if "lower" in how:
                text = text.lower()
            if how == "title":
                text = text.title()
            if "nocolon" in how:
                text = re.sub(r"\s*(?::|\s-)\s*$", "", text)
        out.append((text, lab))
    return out


def _content_case(rows, rng):
    how = rng.choice([str.lower, str.upper])
    return [(how(t) if lab in ("MED", "STOP") else t, lab) for t, lab in rows]


def _bullets(rows, rng):
    style = rng.choice(["", "- ", "• ", "* ", "num) ", "(num) "])
    out, counter = [], 0
    for text, lab in rows:
        m = _BULLET_RE.match(text)
        if m and lab in _CONTENT:
            counter += 1
            mark = style.replace("num", str(counter))
            text = m.group(1) + mark + text[m.end() :]
        out.append((text, lab))
    return out


def _table_to_list(rows, rng):
    out = []
    for text, lab in rows:
        s = text.strip()
        if s.startswith("|") or _BORDER_RE.match(text):
            if lab == "MED_OTHER":
                continue  # border or header row of a table
            if _BORDER_RE.match(text):
                continue
            text = " ".join(c.strip() for c in s.strip("|").split("|") if c.strip())
        out.append((text, lab))
    return out


def _whitespace(rows, rng):
    out = []
    for text, lab in rows:
        if lab in _CONTENT and rng.random() < 0.5:
            text = " " * rng.randint(0, 4) + re.sub(
                r" (?=\S)", lambda _: " " * rng.choice([1, 1, 2]), text.lstrip()
            )
        out.append((text, lab))
    return out


def _inline_headings(rows, rng):
    """'Warning signs:' + '- Fever' -> 'Warning signs: Fever' (the line takes the content's label)."""
    out: list[tuple[str, str]] = []
    i = 0
    while i < len(rows):
        text, lab = rows[i]
        nxt = rows[i + 1] if i + 1 < len(rows) else None
        if lab == "HEADING" and nxt and nxt[1] in _CONTENT and nxt[1] != "MED_OTHER":
            body = _BULLET_RE.sub("", nxt[0], count=1).strip()
            out.append((f"{text.rstrip()} {body}", nxt[1]))
            i += 2
            continue
        out.append((text, lab))
        i += 1
    return out


def _shuffle_blocks(rows, rng):
    blocks: list[list[tuple[str, str]]] = []
    for text, lab in rows:
        top = heading_key(text) is not None or (lab == "HEADING" and not text.startswith(" "))
        if top or not blocks:
            blocks.append([])
        blocks[-1].append((text, lab))
    if len(blocks) < 4:
        return rows
    first, middle = blocks[0], blocks[1:]
    tail = [b for b in middle if b[0][1] == "FOOTER"]
    middle = [b for b in middle if b[0][1] != "FOOTER"]
    rng.shuffle(middle)
    return [r for b in [first, *middle, *tail] for r in b]


OPS = {
    "table_to_list": _table_to_list,
    "words_for_codes": _words_for_codes,
    "content_case": _content_case,
    "bullets": _bullets,
    "rename_headings": _rename_headings,
    "drop_headings": _drop_headings,
    "heading_case": _heading_case,
    "whitespace": _whitespace,
    "shuffle_blocks": _shuffle_blocks,
    "inline_headings": _inline_headings,
}


def apply_ops(rows: list[tuple[str, str]], ops: list[str], seed: int) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    for op in ops:
        rows = OPS[op](rows, rng)
    return rows


def make_variant(rows: list[tuple[str, str]], seed: int) -> Variant:
    """A random mix of operations (at least one), applied in a fixed order."""
    rng = random.Random(seed)
    ops = []
    for op, p in (("table_to_list", 0.5), ("words_for_codes", 0.4), ("content_case", 0.3), ("bullets", 0.4)):
        if rng.random() < p:
            ops.append(op)
    ops.append(rng.choice(["rename_headings", "rename_headings", "drop_headings", "heading_case", None]))
    for op, p in (("inline_headings", 0.25), ("whitespace", 0.3), ("shuffle_blocks", 0.3)):
        if rng.random() < p:
            ops.append(op)
    ops = [o for o in ops if o] or ["rename_headings"]
    return Variant(apply_ops(rows, ops, seed), ops)
