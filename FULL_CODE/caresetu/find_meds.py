"""Find medicine lines, STOP lines and continue-previous notes in the medications section.

Every non-empty line of the medications section (and of a separate STOP block) becomes exactly one MedLine:
medicine | stop | continue_previous | taper_step (a table 'then' row that belongs to the medicine above) |
negated (the line says not to take the drug, without a clear STOP) | nonmed (table border, column header) |
advice (a line with nothing of a medicine in it, e.g. 'Drink plenty of water': see looks_like_advice).

Safety rules for negation words (audit 2026-12-16):
- a line that STARTS with a clear stop verb ('Do not take X', 'Discontinue X', 'Stop taking X') is a stop;
- 'hold / withhold / omit / avoid X', or a drug negated after its name ('X - completed, do not give',
  'X (stopped)'), is 'negated': never a medicine to take, and always an alarm for a human;
- any other negation word left in a medicine line (after the harmless ones in _HARMLESS_RE are removed) keeps
  the medicine but marks it note='meaning_check', which raises an alarm and a review flag.

The medicine of a line is the reference drug named FIRST on that line
(later names are instructions such as 'keep 4 h apart from calcium / iron' or 'switched to Ticagrelor').
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import get_close_matches

from . import fields, reference
from .models import Medicine, StopItem
from .sections import Line, Sections

TABLE_COLUMNS = ["no", "medicine", "dose", "route", "frequency", "duration", "instructions"]
# header names -> column; a table whose header has another name raises an alarm instead of a guess
COLUMN_NAMES = {
    "no": ["no", "no.", "s.no", "s. no", "sl", "sl.", "sr", "sr.", "#"],
    "medicine": ["medicine", "medicines", "drug", "drugs", "name", "medication", "drug name", "tablet"],
    "dose": ["dose", "dosage", "strength", "how much"],
    "route": ["route"],
    "frequency": ["frequency", "freq", "how often", "when", "times"],
    "duration": ["duration", "how long", "for", "period", "days"],
    "instructions": ["instructions", "remarks", "notes", "comments", "advice", "instruction"],
}
_COLUMN_OF = {n: col for col, names in COLUMN_NAMES.items() for n in names}

# list numbering and bullets: '1.', '2)', '(13)', '(a)', 'a)', 'iv.', '-', '•', '*' (a single letter with a
# dot is not stripped: 'T. Dolo' is a dose form)
_BULLET_RE = re.compile(
    r"^\s*(?:\(?\d{1,2}[.)]\s+|\(?[a-z]\)\s+|\(?(?:ii|iii|iv|vi|vii|viii|ix)[.)]\s+|[-•*]\s+)", re.I
)
_STOP_RE = re.compile(r"^(?:STOP|Stop|stop)\b[\s:]*")
_NEG_VERB = r"(?:do\s*n[o'’]?t|don['’]?t|never)\s+(?:take|give|use|continue|restart|resume|start)"
# a line that starts by telling the patient to stop the medicine: as clear as 'STOP'
_STOP_LEAD_RE = re.compile(
    r"^(?:please\s+)?(?:stop(?:ped)?\s+taking|" + _NEG_VERB + r"|discontinued?|no\s+more|no\s+longer\s+take|"
    r"not\s+to\s+be\s+(?:taken|given|continued)|cease)\b[\s:,-]*",
    re.I,
)
# a line that starts with a pause / avoid word: not a medicine to take, but not clearly a stop either
_HOLD_LEAD_RE = re.compile(r"^(?:hold|withhold|omit|avoid|skip|pause|suspend)\b[\s:,-]*", re.I)
# negation words that are harmless inside a medicine line
# (seen in the pack: maxima, taper ends, alcohol advice)
_HARMLESS_RE = re.compile(
    r"\b(?:not|no)\s+more\s+than\b|\bthen\s+stop\b|\b(?:until|till)\s+stopped\b|\bto\s+complete\b|"
    r"\b(?:avoid|no)\s+(?:alcohol|driving|smoking|sun(?:light)?|grapefruit)\b(?:\s+during\s+(?:the\s+)?course)?|"
    r"\b(?:do\s*n[o'’]?t|don['’]?t)\s+(?:stop|miss|skip|crush|chew|break|swallow|split|open)\b|"
    r"\bnot\s+(?:to\s+be\s+)?(?:crushed|chewed|swallowed)\b",
    re.I,
)
_NEG_WORD = (
    r"(?:"
    + _NEG_VERB
    + r"|discontinued?|stopped|stop|completed|withh?old|hold|omit(?:ted)?|cease[ds]?|avoid)"
)
# negation of the drug itself: the negation word ends the phrase
# ('- completed, do not give', '(stopped)', ': stop')
_NEGATED_AFTER_RE = re.compile(
    r"\b" + _NEG_WORD + r"(?:\s+(?:it|this|any\s*more|anymore))?\s*(?:$|[).,;:])", re.I
)
_MEANING_RE = re.compile(r"\b(?:" + _NEG_WORD + r"|do\s*n[o'’]?t|don['’]?t|never|not)\b", re.I)
_CONT_RE = re.compile(r"^(?:to\s+)?continue\s+(?:all\s+|other\s+)?(?:previous|prior|old|usual)\b", re.I)
_PREFIX_RE = re.compile(
    r"^(?:Tab(?:let)?s?\.?|T\.|Cap(?:sule)?s?\.?|C\.|Inj(?:ection)?\.?|Syp\.?|Syrup|Inh(?:aler)?\.?|MDI|"
    r"Rotacaps?|Oint(?:ment)?\.?|Sachet|E/D|Eye\s+drops?|Drops?|SL)\s+",
    re.I,
)
_FORM_BY_PREFIX = [
    (re.compile(r"^(tab|t\.)", re.I), "tablet"),
    (re.compile(r"^(cap|c\.)", re.I), "capsule"),
    (re.compile(r"^inj", re.I), "injection"),
    (re.compile(r"^(syp|syrup)", re.I), "syrup"),
    (re.compile(r"^(inh|mdi)", re.I), "inhaler"),
    (re.compile(r"^rotacap", re.I), "rotacap"),
    (re.compile(r"^oint", re.I), "ointment"),
    (re.compile(r"^sachet", re.I), "sachet"),
    (re.compile(r"^(e/d|eye drop|drop)", re.I), "eye drops"),
]


@dataclass
class MedLine:
    kind: str  # medicine | stop | continue_previous | taper_step | nonmed | negated | advice
    line: Line
    text: str = ""  # line text without bullet / numbering
    cells: dict[str, str] = field(default_factory=dict)  # table rows only
    generic: str | None = None
    note: str = ""


def strip_bullet(s: str) -> str:
    return _BULLET_RE.sub("", s, count=1).strip()


def table_cells(row: str) -> list[str]:
    return [c.strip() for c in row.strip().strip("|").split("|")]


def first_drug(text: str) -> reference.DrugMatch | None:
    hits = reference.find_drugs(text)
    return hits[0] if hits else None


# a take-home drug followed by its own amount ('Thyronorm 50 mcg', 'Ferrous sulphate 200 mg')
AMOUNT_AFTER = re.compile(r"^[^,;]{0,40}?\d+(?:\.\d+)?\s*(?:mg|mcg|g|units?|iu|ml)\b", re.I)
_FORM_WORD = _PREFIX_RE.pattern[1:-3]  # the dose-form words of _PREFIX_RE, without its '^' and '\s+'
_SPLIT_BEFORE_RE = re.compile(r"[,;]\s*(?:" + _FORM_WORD + r"\s*)?$", re.I)


def split_medicines(text: str) -> list[str] | None:
    """'Tab. A 50 mcg OD lifelong, Tab. B 200 mg OD x 3 months.' -> one part per medicine, or None.

    Split only when every take-home drug on the line has its own amount, and each one after the first follows
    a ',' or ';' (with or without 'Tab.', 'Cap.' ... before its name). Otherwise the line is left whole and
    the accounting raises its 'several medicines on one line' alarm, as before."""
    hits = [
        h
        for h in reference.find_drugs(text)
        if reference.is_discharge_drug(h.generic) and AMOUNT_AFTER.match(text[h.end :])
    ]
    if len({h.generic for h in hits}) < 2 or len({h.generic for h in hits}) != len(hits):
        return None
    cuts = []
    for h in hits[1:]:
        m = _SPLIT_BEFORE_RE.search(text[: h.start])
        if not m:
            return None
        cuts.append((m.start(), m.start() + 1))  # cut at the ',' or ';'
    parts, pos = [], 0
    for sep_start, sep_end in cuts:
        parts.append(text[pos:sep_start])
        pos = sep_end
    parts.append(text[pos:])
    parts = [p.strip(" .,;") for p in parts]
    if any(
        len([h for h in reference.find_drugs(p) if reference.is_discharge_drug(h.generic)]) != 1
        for p in parts
    ):
        return None
    return parts


_RATIO_LABEL_RE = re.compile(r"\d+/\d+(?=\s*\()")


def _name_limit(text: str, start: int) -> int:
    """Index of the first digit after `start` that is not inside brackets (where the dose starts)."""
    depth = 0
    i = start - 1
    while i + 1 < len(text):
        i += 1
        ch = text[i]
        label = _RATIO_LABEL_RE.match(text, i) if ch.isdigit() and depth == 0 else None
        if (
            label
        ):  # a ratio label right before a bracket is part of the product name ('Insulin 30/70 (Mixtard)')
            i = label.end() - 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch.isdigit() and depth == 0:
            return i
    return len(text)


def name_as_written(text: str) -> str:
    """The prefix + drug name(s) at the start of a medicine text, e.g. 'Tab. Iron + Folic acid (IFA)'."""
    hits = reference.find_drugs(text)
    if not hits:
        return text.strip()
    limit = _name_limit(text, hits[0].end)
    end = hits[0].end
    for h in hits[1:]:
        if h.start < limit and h.generic == hits[0].generic:
            end = h.end
    # extend over a bracket that is open at `end` (e.g. 'Iron + Folic acid (IFA' -> '(IFA)')
    if text[:end].count("(") > text[:end].count(")"):
        close = text.find(")", end)
        if close != -1:
            end = close + 1
    while True:  # trailing name brackets: '(Human)', '(Omnacortil)', '(4-FDC) (Forecox)'
        tail = re.match(r"\s*\((?!\s*\d)[^()]*\)", text[end:limit] if limit > end else "")
        if not tail:
            break
        end += tail.end()
    return text[:end].strip()


def brand_written(text: str, generic: str) -> str | None:
    """The brand of `generic` written in the name part, as written (e.g. 'Glycomet'), or None."""
    hits = reference.find_drugs(text)
    if not hits:
        return None
    limit = _name_limit(text, hits[0].end)
    for h in hits:
        if h.start < limit and h.generic == generic and h.kind == "brand":
            return h.text
    return None


def dose_form(name: str) -> str | None:
    for rx, form in _FORM_BY_PREFIX:
        if rx.match(name.strip()):
            return form
    return None


def classify(sections: Sections) -> list[MedLine]:
    """Every non-empty line of the medications section and the STOP block, classified."""
    out: list[MedLine] = []
    for ln in sections.get("medications"):
        text = strip_bullet(ln.text)
        parts = None if ln.text.strip().startswith("|") or _STOP_RE.match(text) else split_medicines(text)
        if parts:
            for part in parts:
                ml = _classify_line(Line(ln.no, part), in_stop_block=False, prev=out)
                ml.note = (
                    ml.note + "; " if ml.note else ""
                ) + f"split from a line with {len(parts)} medicines"
                out.append(ml)
            continue
        out.append(_classify_line(ln, in_stop_block=False, prev=out))
    for ln in sections.get("stop"):
        out.append(_classify_line(ln, in_stop_block=True, prev=out))
    return out


# words that make a line about medicines, so it is never moved to the advice list
_MEDICINE_WORD_RE = re.compile(
    r"\b(?:T|C|tabs?|tablets?|caps?|capsules?|syp|syrups?|susp|suspension|inj|injections?|insulin|oint|"
    r"ointments?|creams?|gels?|lotions?|drops?|inhalers?|puffs?|neb|nebuli[sz]ations?|sachets?|sprays?|"
    r"rotacaps?|patch(?:es)?|pills?|medicines?|medications?|drugs?|doses?|antibiotics?|dosage|mg|mcg|ml|"
    r"units?|IU|Rx)\b\.?",
    re.I,
)
_WORD_RE = re.compile(r"[A-Za-z]{4,}")
_ADVICE_MIN_WORDS = 3


def _near_drug_name(text: str) -> str | None:
    """A word that is a drug name of the drug list, or close to one ('Metfromin' -> 'metformin')."""
    names = [n for n in reference.name_index() if len(n) >= 4]
    for w in _WORD_RE.findall(text):
        close = get_close_matches(w.lower(), names, n=1, cutoff=0.8)
        if close:
            return close[0]
    return None


def looks_like_advice(text: str) -> bool:
    """A line under the medicines heading that holds nothing of a medicine: no drug name (not even one close
    to a name of the drug list, so a misspelt medicine still raises the alarm), no medicine word (tablet,
    syrup, insulin, medicine ...), no dose, no frequency and no time slots. E.g. 'Drink plenty of water',
    'Do not lift heavy weights for 6 weeks'. Such a line is moved, as written, to the advice list and
    flagged for the reviewer; any doubt keeps it a medicine line (alarm)."""
    if len(text.split()) < _ADVICE_MIN_WORDS or first_drug(text) or _MEDICINE_WORD_RE.search(text):
        return False
    if fields.AMOUNT_RE.search(text) or fields.COUNT_RE.search(text) or fields.HALF_RE.search(text):
        return False
    code, pattern, sos = fields.frequency(text)
    if code or pattern or sos or fields.slot_pattern(text, exclude_units=False):
        return False
    return _near_drug_name(text) is None


def _classify_line(ln: Line, in_stop_block: bool, prev: list[MedLine]) -> MedLine:
    raw = ln.text.strip()
    if raw.startswith("+") or set(raw) <= set("+-=| "):
        return MedLine("nonmed", ln, raw, note="table border")
    if raw.startswith("|"):
        cells = table_cells(raw)
        names = [c.lower().strip() for c in cells]
        if not first_drug(raw) and sum(n in _COLUMN_OF for n in names) >= 2:
            unknown = [c for c, n in zip(cells, names, strict=True) if c and n not in _COLUMN_OF]
            cols = {f"col{i}": _COLUMN_OF.get(n, "?") for i, n in enumerate(names)}
            if unknown:
                return MedLine(
                    "nonmed", ln, raw, cells=cols, note=f"unknown table column: {', '.join(unknown)}"
                )
            return MedLine("nonmed", ln, raw, cells=cols, note="table header")
        row = _table_row(cells, prev)
        if not row["no"] and re.match(r"^then\b", row["medicine"], re.I):
            return MedLine("taper_step", ln, raw, cells=row)
        lead = _STOP_LEAD_RE.match(row["medicine"]) or _HOLD_LEAD_RE.match(row["medicine"])
        name_cell = row["medicine"][lead.end() :] if lead else row["medicine"]
        hit = first_drug(name_cell)
        g = hit.generic if hit else None
        if lead and _STOP_LEAD_RE.match(row["medicine"]):
            return MedLine("stop", ln, name_cell, cells=row, generic=g)
        if lead:
            return MedLine("negated", ln, raw, cells=row, generic=g, note=lead.group(0).strip(" :,-"))
        rest = " ; ".join(row[k] for k in ("medicine", "dose", "frequency", "duration", "instructions"))
        return _negation_check(MedLine("medicine", ln, raw, cells=row, generic=g), rest)
    text = strip_bullet(raw)
    if _CONT_RE.match(text):
        return MedLine("continue_previous", ln, text)
    if not in_stop_block and looks_like_advice(text):
        return MedLine("advice", ln, text, note="advice line under the medicines heading")
    stop = (_STOP_RE.match(text) or _STOP_LEAD_RE.match(text)) if not in_stop_block else None
    if stop or in_stop_block:
        body = text[stop.end() :] if stop else text
        hit = first_drug(body)
        return MedLine("stop", ln, body, generic=hit.generic if hit else None)
    hold = _HOLD_LEAD_RE.match(text)
    if hold:
        hit = first_drug(text[hold.end() :])
        return MedLine(
            "negated",
            ln,
            text[hold.end() :],
            generic=hit.generic if hit else None,
            note=hold.group(0).strip(" :,-"),
        )
    hit = first_drug(text)
    ml = MedLine("medicine", ln, text, generic=hit.generic if hit else None)
    return _negation_check(ml, text[hit.end :] if hit else text)


def _table_row(cells: list[str], prev: list[MedLine]) -> dict[str, str]:
    """Cells -> {column: text}, by the names of the nearest table header above (pack order if none)."""
    header = next(
        (p for p in reversed(prev) if p.note.startswith(("table header", "unknown table column"))), None
    )
    if header is None or not header.cells:
        padded = (cells + [""] * len(TABLE_COLUMNS))[: len(TABLE_COLUMNS)]
        return dict(zip(TABLE_COLUMNS, padded, strict=True))
    row = dict.fromkeys(TABLE_COLUMNS, "")
    for i, cell in enumerate(cells):
        col = header.cells.get(f"col{i}", "?")
        if col == "?" or not cell:
            continue
        name = table_cells(header.line.text)[i].lower().strip()
        if col == "duration" and name == "days" and re.fullmatch(r"\d+", cell):
            cell = f"{cell} days"  # a 'Days' column holds the count only
        row[col] = f"{row[col]} {cell}".strip()
    return row


def _negation_check(ml: MedLine, after_name: str) -> MedLine:
    """'negated' when the drug itself is negated after its name; note 'meaning_check' for any other negation
    word that is not a known harmless one (the medicine is kept, a human must check it)."""
    rest = _HARMLESS_RE.sub(" ", after_name)
    neg = _NEGATED_AFTER_RE.search(rest)
    if neg:
        ml.kind, ml.note = "negated", neg.group(0).strip(" ).,;:")
    elif _MEANING_RE.search(rest):
        ml.note = "meaning_check: " + _MEANING_RE.search(rest).group(0)
    return ml


def build_medicine(ml: MedLine) -> Medicine:
    """A Medicine with identity fields only (fields.py fills dose, frequency ...)."""
    name_src = ml.cells["medicine"] if ml.cells else ml.text
    nw = name_as_written(name_src)
    g = ml.generic or ""
    return Medicine(
        generic=g,
        name_as_written=nw,
        brand=brand_written(name_src, g),
        dose_form=dose_form(nw),
        source_line=ml.line.text.strip(),
    )


def _last_bracket(s: str) -> str | None:
    """The text inside the bracket that closes the line, nested brackets kept; None if the line does not end
    with ')' or the brackets do not balance."""
    s = s.rstrip()
    if not s.endswith(")"):
        return None
    depth = 0
    for i in range(len(s) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(s[i], 0)
        if depth == 0:
            return s[i + 1 : -1]
    return None


def build_stop(ml: MedLine) -> StopItem:
    body = ml.text
    nw = name_as_written(body)
    strength = None
    m = re.match(re.escape(nw) + r"\s*(\d[\d.,/]*\s*(?:mg|mcg|g|units|IU|ml)\b)?", body)
    if m and m.group(1):
        strength = m.group(1)
    reason = None
    rm = _last_bracket(
        body
    )  # 'Insulin (Human) (not needed after delivery)', '(not suitable in weak heart (low EF))'
    if rm:
        reason = rm.strip()
    elif m:  # 'STOP Tab. X 400 mg - reason' / 'STOP Tab. X 400 mg: reason'
        rd = re.match(r"\s*(?:-|:|–)\s*(.+?)\s*$", body[m.end() :])
        if rd and re.search(r"[a-z]{3}", rd.group(1)):
            reason = rd.group(1)
    if reason:  # '- stopped, BP is controlled with Telma alone' -> the reason is what follows the stop word
        reason = re.sub(
            r"^(?:stop(?:ped)?|discontinued?|withdrawn)\b\s*(?:[,;:-]\s*|(?:as|because|since)\s+)",
            "",
            reason,
            flags=re.I,
        )
        reason = reason.strip() or None
    return StopItem(
        generic=ml.generic or "",
        name_as_written=nw,
        strength=strength,
        reason=reason,
        source_line=ml.line.text.strip(),
    )
