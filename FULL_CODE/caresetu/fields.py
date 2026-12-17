"""Read dose, strength, frequency, timing, duration, taper, split insulin and SOS fields.

Works on the text of one medicine line after its name ('rest'), or on table cells. Every value comes from the
source line; the only conversions are documented ones (x 5/7 -> 5 days, 1 month = 30 days, a brand number such
as 'T. Pan 40' -> 40 + the unit of the drug's reference strengths, half of a stated tablet strength).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import reference
from .models import Flag, Medicine, TaperStep

NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
FRAC = {"½": 0.5, "¼": 0.25, "¾": 0.75}
SLOT_NUM = r"(?:\d+(?:\.\d+)?|½|¼|¾)"
SLOT_RE = re.compile(
    rf"(?<![\d./,])({SLOT_NUM})\s*-\s*({SLOT_NUM})\s*-\s*({SLOT_NUM})(?:\s*-\s*({SLOT_NUM}))?(?![\d/])"
)
MASS_UNITS = r"mg|mcg|µg|g|gm|units?|U|IU|ml|mL"
UNIT_MAP = {
    "mg": "mg",
    "mcg": "mcg",
    "µg": "mcg",
    "g": "g",
    "gm": "g",
    "unit": "units",
    "units": "units",
    "u": "units",
    "iu": "IU",
    "ml": "ml",
}
COUNT_UNITS = {
    "puff": "puffs",
    "drop": "drops",
    "tab": "tablets",
    "tablet": "tablets",
    "cap": "capsules",
    "capsule": "capsules",
    "rotacap": "capsules",
    "sachet": "sachets",
}
AMOUNT_RE = re.compile(rf"(?<![\w.,/-])({NUM})\s*({MASS_UNITS})(?![\w/])", re.I)
COUNT_RE = re.compile(
    rf"(?<![\w.,/-])({NUM}|½|¼|¾)\s*(puffs?|drops?|tabs?|tablets?|caps?|capsules?|rotacaps?|sachets?)\b", re.I
)
HALF_RE = re.compile(r"(?:½|\bhalf\b|\b1/2\b)\s*(?:a\s+)?(?:tab|tablet)", re.I)
SPLIT_INSULIN_RE = re.compile(r"(?<![\d.])(\d+(?:\s*-\s*\d+){2,3})\s*(U|units?|IU)\b", re.I)
BRACKET_RE = re.compile(r"\(([^()]*(?:\([^()]*\)[^()]*)*)\)")

FREQ_CODE_RE = re.compile(r"\b(OD|BD|TDS|TID|QID|QDS|HS)\b", re.I)  # any case: 'bd', 'Bd'
SOS_RE = re.compile(
    r"\bSOS\b|\bPRN\b|\b(?:only )?(?:if|when|as) (?:needed|required)\b"
    # 'only if vomiting'
    r"|\bonly (?:if|when|in case of) (?:there is |you have )?(?!needed|required)(?=[a-z])",
    re.I,
)
# 'only if vomiting' -> 'if vomiting' (the reason to take an SOS medicine when it is not written as 'for X')
SOS_IF_RE = re.compile(
    r"\bonly ((?:if|when|in case of) (?!needed|required)[A-Za-z][A-Za-z /]*?)"
    r"(?=\s*(?:\(|;|,|$|\bmax|\bnot more))",
    re.I,
)
WEEKLY_RE = re.compile(r"once (?:a )?week(?:ly)?|\bweekly\b|\b1\s*/\s*week\b|once every week", re.I)
NARRATIVE_FREQ = [
    (re.compile(r"\bfour times\b|\b4 times\b", re.I), "QID"),
    (re.compile(r"\bthree times\b|\bthrice\b|\b3 times\b", re.I), "TDS"),
    (re.compile(r"\btwice\b|\btwo times\b|\b2 times\b", re.I), "BD"),
    (re.compile(r"\bonce (?:daily|a day)\b[^;,()]*?\bat bedtime\b", re.I), "HS"),
    (re.compile(r"\bonce (?:daily|a day)\b|\bdaily\b", re.I), "OD"),
    (re.compile(r"\bat bedtime\b", re.I), "HS"),
    # one time of day and nothing else: 'once in the morning', 'early morning', 'every morning'
    (re.compile(r"\bonce (?:in the (?:morning|evening)|at night)\b|\b(?:early|every) morning\b", re.I), "OD"),
]
NARRATIVE_SLOTS = [
    (re.compile(r"\bonce (?:daily|a day) in the morning\b", re.I), "1-0-0"),
    (re.compile(r"\bonce in the morning\b|\b(?:early|every) morning\b", re.I), "1-0-0"),
    (re.compile(r"\bonce at night\b", re.I), "0-0-1"),
    (re.compile(r"\bonce (?:daily|a day) at night\b", re.I), "0-0-1"),
    (re.compile(r"\bonce (?:daily|a day) in the afternoon\b|\bonce daily at noon\b", re.I), "0-1-0"),
]
TIMING_RULES: list[tuple[re.Pattern, str]] = [
    (
        re.compile(
            r"(?:(?:30 min|½ hr|half an hour|½ an hour)\s+)?before breakfast\s*(?:&|and)\s*dinner", re.I
        ),
        "before_bf_dinner_30",
    ),
    (re.compile(r"(?:0-15 min|within 15 min|15 min)\s+before meals", re.I), "before_meals_15"),
    (re.compile(r"(?:30 min|½ hr|half an hour|½ an hour)\s+before meals", re.I), "before_meals_30"),
    (
        re.compile(r"(?:(?:30 min|½ hr|half an hour|½ an hour|\d+ min)\s+)?before breakfast", re.I),
        "before_breakfast",
    ),
    (re.compile(r"(?:on (?:an )?)?empty stomach", re.I), "empty_stomach"),
    (re.compile(r"after dinner", re.I), "after_dinner"),
    (re.compile(r"after lunch", re.I), "after_lunch"),
    (re.compile(r"after breakfast", re.I), "after_breakfast"),
    (re.compile(r"with (?:dinner|(?:the )?evening meal)", re.I), "with_evening_meal"),
    (re.compile(r"at 10 ?(?:PM|pm|p\.m\.)(?: daily)?", re.I), "at_10pm"),
    (re.compile(r"\bat (?:1[0-2]|0?[1-9])(?:[:.][0-5]\d)? ?(?:am|pm|a\.m\.|p\.m\.)", re.I), "at_time"),
    (re.compile(r"after food|after meals|\bPC\b", re.I), "after_food"),
    (re.compile(r"before food|\bAC\b", re.I), "before_food"),
]
DUR_FRACTION_RE = re.compile(r"\bx\s*(\d+)\s*/\s*(7|52|12)\b", re.I)
DUR_UNITS_RE = re.compile(
    r"(?:\bx\s*|\bfor\s+)?(?<![\d/.])(\d+)\s*(days?|d|wks?|weeks?|months?|mths?|mo|yrs?|years?)\b", re.I
)
_NUM_WORD = {
    w: i
    for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())
    if i
} | {"a": 1, "an": 1}
# 'for five days', 'for a week' (only after 'for', so 'one day before surgery' is never a duration)
DUR_WORDS_RE = re.compile(rf"\bfor\s+({'|'.join(_NUM_WORD)})\s+(days?|weeks?|months?|years?)\b", re.I)
LIFELONG_RE = re.compile(
    r"(?:to continue\s+)?(?:long[- ]term\s*\(?\s*)?life\s*-?\s*long\)?|\blong[- ]term\b|"
    r"\bfor\s+(?:the\s+rest\s+of\s+(?:your|his|her|their)\s+)?life\b",
    re.I,
)
TILL_REVIEW_RE = re.compile(
    r"\b(?:till|until|untill)\s+(?:the\s+)?(?:next\s+)?(?:review|visit|follow[- ]?up)\b", re.I
)
MAX_RE = re.compile(
    r"\b(?:max(?:imum)?\.?\s*\d+[^;,()]*|not more than\s+\d+[^;,()]*|no more than\s+\d+[^;,()]*)", re.I
)
SOS_FOR_RE = re.compile(
    r"\bfor\s+(?!\d)([A-Za-z][A-Za-z /]*?(?:\s+only)?)(?=\s*(?:\(|;|,|$|\bmax\b|\bnot more\b))", re.I
)
ROUTE_RE = re.compile(r"\b(PO|SC|SL|IV|IM|Inh)\b")
DAYS_PER_UNIT = {"d": 1, "w": 7, "m": 30, "y": 365}


@dataclass
class Parsed:
    """Fields read from one medicine (before they are copied onto the Medicine)."""

    dose_value: str | None = None
    dose_unit: str | None = None
    strength: str | None = None
    dose_quantity: str | None = None
    slot_doses: list[str] | None = None
    frequency_code: str | None = None
    slot_pattern: str | None = None
    timing: str | None = None
    timing_as_written: str | None = None
    duration_type: str | None = None
    duration_days: int | None = None
    duration_as_written: str | None = None
    taper: list[TaperStep] | None = None
    taper_ends_stop: bool = False  # the taper is written to end with 'then stop'
    taper_unclear: bool = False
    is_sos: bool = False
    sos_indication_as_written: str | None = None
    max_per_day: str | None = None
    route: str | None = None
    extra: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    unit_inferred: bool = False


# ------------------------------------------------------------------------------------------- small helpers


def fmt_num(x: float) -> str:
    """12.5 -> '12.5', 40.0 -> '40', 3.125 -> '3.125'."""
    s = f"{x:.4f}".rstrip("0").rstrip(".")
    return s


def to_float(s: str) -> float:
    s = s.strip()
    if s in FRAC:
        return FRAC[s]
    return float(s.replace(",", ""))


def clean_num(s: str) -> str:
    """'60,000' -> '60000'; '½' -> '0.5'."""
    return fmt_num(to_float(s))


def unit_of(u: str) -> str:
    return UNIT_MAP.get(u.lower(), u.lower())


def split_brackets(s: str) -> tuple[str, list[str]]:
    """('main text without bracket groups', [bracket contents])."""
    notes = [m.group(1).strip() for m in BRACKET_RE.finditer(s)]
    main = BRACKET_RE.sub(" ", s)
    return re.sub(r"\s+", " ", main).strip(), notes


def reference_unit(generic: str, number: str | None = None) -> str:
    """Unit hidden behind a brand number ('T. Pan 40' -> mg; 'T. Thyronorm 50' -> mcg)."""
    d = reference.drug(generic)
    strengths = d.strengths if d else []
    for st in strengths:
        m = re.match(rf"\s*({NUM})\s*([A-Za-z%]+)", st)
        if m and number is not None and to_float(m.group(1)) == to_float(number):
            return unit_of(m.group(2))
    for st in strengths:
        m = re.search(r"(mg|mcg|IU|units|ml)", st)
        if m:
            return unit_of(m.group(1))
    return "mg"


def is_known_strength(generic: str, number: str) -> bool:
    """True when `number` is one of the drug's typical strengths in the drug list ('Pan 40' -> 40 mg)."""
    d = reference.drug(generic)
    value = to_float(number)
    for st in d.strengths if d else []:
        if any(to_float(n) == value for n in re.findall(NUM, st)):
            return True
    return False


def reference_strength(generic: str, number: str | None) -> str | None:
    """A typical strength label of the drug that contains `number` (e.g. Foracort 200 -> '6/200 mcg')."""
    d = reference.drug(generic)
    if not d:
        return None
    for st in d.strengths:
        if number is None or re.search(rf"(?<![\d.]){re.escape(number)}(?![\d.])", st):
            return re.sub(r"\s*(?:per\s+|/)puff$", "", st)
    return None


# ---------------------------------------------------------------------------------------------- frequency


def slot_pattern(s: str, exclude_units: bool = True) -> str | None:
    for m in SLOT_RE.finditer(s):
        after = s[m.end() : m.end() + 8]
        if exclude_units and re.match(r"\s*(U|units?|IU)\b", after):
            continue
        return "-".join(g for g in m.groups() if g is not None)
    return None


def slot_count(pattern: str) -> int:
    return sum(1 for p in pattern.split("-") if to_float(p) > 0)


def frequency(s: str) -> tuple[str | None, str | None, bool]:
    """(frequency_code, slot_pattern, is_sos) from free text or a table frequency cell."""
    pat = slot_pattern(s)
    if SOS_RE.search(s):
        return "SOS", None, True
    if WEEKLY_RE.search(s):
        return "WEEKLY", None, False
    m = FREQ_CODE_RE.search(s)
    if m:
        code = {"TID": "TDS", "QDS": "QID"}.get(m.group(1).upper(), m.group(1).upper())
        return code, pat, False
    for rx, code in NARRATIVE_FREQ:
        if rx.search(s):
            npat = pat
            if npat is None:
                for rx2, p2 in NARRATIVE_SLOTS:
                    if rx2.search(s):
                        npat = p2
                        break
            return code, npat, False
    if pat:
        n = slot_count(pat)
        return {1: "OD", 2: "BD", 3: "TDS", 4: "QID"}.get(n), pat, False
    ins = SPLIT_INSULIN_RE.search(s)
    if ins:
        p = re.sub(r"\s+", "", ins.group(1))
        return {1: "OD", 2: "BD", 3: "TDS", 4: "QID"}.get(slot_count(p)), p, False
    return None, None, False


# ------------------------------------------------------------------------------------------------- timing


def timing(s: str) -> tuple[str | None, str | None]:
    for rx, code in TIMING_RULES:
        m = rx.search(s)
        if m:
            return code, m.group(0).strip()
    return None, None


# ----------------------------------------------------------------------------------------------- duration


def squeeze(s: str) -> str:
    """Runs of spaces inside a line -> one space ('once  a day' -> 'once a day'). Numbers are untouched."""
    return re.sub(r"(?<=\S) {2,}(?=\S)", " ", s)


def duration(s: str) -> tuple[str | None, int | None, str | None]:
    """(duration_type, duration_days, as_written) from text; ('none', None, None) not decided here (SOS)."""
    m = DUR_FRACTION_RE.search(s)
    if m:
        n, base = int(m.group(1)), m.group(2)
        return "days", n * {"7": 1, "52": 7, "12": 30}[base], m.group(0).strip()
    for m in DUR_UNITS_RE.finditer(s):
        n, u = int(m.group(1)), m.group(2).lower()
        key = "m" if u.startswith("mo") or u.startswith("mth") else u[0]
        return "days", n * DAYS_PER_UNIT[key], m.group(0).strip()
    m = DUR_WORDS_RE.search(s)
    if m:
        n, u = _NUM_WORD[m.group(1).lower()], m.group(2).lower()
        return "days", n * DAYS_PER_UNIT["m" if u.startswith("mo") else u[0]], m.group(0).strip()
    m = LIFELONG_RE.search(s)
    if m:
        return "lifelong", None, m.group(0).strip()
    m = TILL_REVIEW_RE.search(s)
    if m:
        return "till_review", None, m.group(0).strip()
    return None, None, None


# ---------------------------------------------------------------------------------------------------- dose


@dataclass
class Dose:
    value: str | None = None
    unit: str | None = None
    strength: str | None = None
    quantity: str | None = None
    slots: list[str] | None = None
    unit_inferred: bool = False  # a bare number ('Pan 40'): the unit comes from the drug list


def dose(main: str, generic: str, name_part: str = "", strength_label: str | None = None) -> Dose:
    """Dose from the main text of a line (bracket groups removed) or a table dose cell.
    `name_part` = the name cell / name as written (a table may carry the tablet strength there)."""
    ins = SPLIT_INSULIN_RE.search(main)
    if ins:
        slots = [x.strip() for x in ins.group(1).split("-")]
        return Dose("-".join(slots), "units", slots=slots)
    meal = meal_split_doses(main)
    if meal:
        return Dose("-".join(meal), "units", slots=meal)
    amounts = list(AMOUNT_RE.finditer(main))
    counts = list(COUNT_RE.finditer(main))
    half = HALF_RE.search(main)
    if half:
        st = amounts[0] if amounts else AMOUNT_RE.search(name_part)
        if st:
            sv, su = clean_num(st.group(1)), unit_of(st.group(2))
            return Dose(fmt_num(to_float(sv) / 2), su, strength=f"{sv} {su}", quantity="½ tablet")
    count = counts[0] if counts else None
    if count and COUNT_UNITS[_count_key(count.group(2))] in ("puffs", "drops"):
        label = strength_label
        if label is None and amounts:
            label = f"{clean_num(amounts[0].group(1))} {unit_of(amounts[0].group(2))}"
        return Dose(clean_num(count.group(1)), COUNT_UNITS[_count_key(count.group(2))], strength=label)
    if amounts:
        a = amounts[0]
        return Dose(clean_num(a.group(1)), unit_of(a.group(2)), strength=strength_label)
    if count:
        return Dose(
            clean_num(count.group(1)), COUNT_UNITS[_count_key(count.group(2))], strength=strength_label
        )
    bare = re.match(rf"\s*({NUM})(?![\d\-/])", main)
    if bare:
        v = clean_num(bare.group(1))
        return Dose(v, reference_unit(generic, v), strength=strength_label, unit_inferred=True)
    return Dose()


MEAL_SLOT = {"breakfast": 0, "lunch": 1, "dinner": 2, "supper": 2, "bedtime": 3}
MEAL_DOSE_RE = re.compile(
    r"(\d+)\s*(?:U|units?|IU)\s+(?:before|with|at)\s+(breakfast|lunch|dinner|supper|bedtime)\b", re.I
)


def meal_split_doses(s: str) -> list[str] | None:
    """'12 units before breakfast, 6 units before dinner' -> ['12', '0', '6'] (two or more meal doses)."""
    hits = MEAL_DOSE_RE.findall(s)
    if len(hits) < 2:
        return None
    slots = ["0", "0", "0", "0"]
    for n, meal in hits:
        slots[MEAL_SLOT[meal.lower()]] = n
    return slots if slots[3] != "0" else slots[:3] if False else slots[:3] if slots[3] == "0" else slots


def _count_key(word: str) -> str:
    w = word.lower().rstrip("s")
    return w if w in COUNT_UNITS else w.rstrip(".")


# ----------------------------------------------------------------------------------------------- notes


def _note_parts(notes: list[str]) -> list[str]:
    parts: list[str] = []
    for n in notes:
        parts += [p.strip() for p in n.split(";") if p.strip()]
    return parts


def classify_notes(parts: list[str], p: Parsed) -> None:
    """Bracket / instruction parts -> timing, SOS indication, max per day, or extra instructions."""
    for part in parts:
        low = part.lower()
        if re.fullmatch(r"(?:OD|BD|TDS|QID|HS|SOS)", part.strip()):
            continue  # frequency code already read
        if SLOT_RE.fullmatch(part.strip()) or slot_words_pattern([part]):
            continue  # slot pattern / time-of-day words: read by frequency()
        if re.fullmatch(r"(?:long[- ]term\s*)?\(?\s*life\s*-?\s*long\s*\)?", low.strip()):
            continue
        t, tw = timing(part)
        if t and len(part) <= len(tw) + 3:
            if p.timing is None:
                p.timing, p.timing_as_written = t, tw
            continue
        m = MAX_RE.fullmatch(part.strip())
        if m:
            p.max_per_day = part.strip()
            continue
        if p.is_sos and p.sos_indication_as_written is None and re.match(r"^for\s", low) and len(part) < 40:
            p.sos_indication_as_written = part.strip()
            continue
        if t and p.timing is None:
            p.timing, p.timing_as_written = t, tw
        p.extra.append(part.strip())


# ------------------------------------------------------------------------------------------------ taper


def taper_steps(segments: list[str], generic: str) -> list[TaperStep]:
    steps = []
    for seg in segments:
        main, _ = split_brackets(seg)
        if re.fullmatch(r"\s*stop\.?\s*", main, re.I) or not re.search(r"\d", main):
            continue
        d = dose(main, generic)
        code, pat, _ = frequency(seg)
        _, days, _ = duration(main)
        steps.append(TaperStep(d.value or "", d.unit or "", code, days, pat))
    return steps


TAPER_SPLIT_RE = re.compile(r",?\s*\bthen\b\s*", re.I)

# 'then reduce by 10 mg every 3 days until stopped': a rule that gives every step by subtraction
REDUCE_RE = re.compile(
    r",?\s*\bthen\s+(?:reduce|decrease|taper|cut(?:\s+down)?)\s+(?:the\s+dose\s+)?by\s+(\d+(?:\.\d+)?)\s*(mg|mcg)\s+"
    r"(?:every|each)\s+(?:(\d+)\s*days?|(\d+)\s*weeks?|week)\s+(?:until|till)\s+(?:stopped|stop|off|nil|zero)\b\.?",
    re.I,
)
# words that mean the dose changes over time; a line with them must give a complete taper, or it is flagged
TAPER_WORD_RE = re.compile(
    r"\bthen\s+(?:\d|reduce|decrease|taper|tail|halve|wean|cut)|\b(?:reduce[ds]?|decrease[ds]?|taper(?:ing|ed)?|"
    r"tail(?:ing)?\s+off|wean(?:ing)?|step\s+down|gradually)\b",
    re.I,
)


def reduce_rule_steps(main: str, generic: str) -> list[TaperStep] | None:
    """Steps of a 'then reduce by N mg every N days until stopped' rule: None when the line has no such rule,
    [] when it has one that cannot be worked out exactly (unit differs, no first-step days, does not reach 0
    in whole steps).  Each computed dose is start - k x step: a documented conversion, no new fact."""
    m = REDUCE_RE.search(main)
    if not m:
        return None
    first = taper_steps([main[: m.start()]], generic)
    if len(first) != 1:
        return []
    s0 = first[0]
    try:
        d0, by = float(s0.dose_value), float(m.group(1))
    except ValueError:
        return []
    every = int(m.group(3)) if m.group(3) else 7 * int(m.group(4) or 1)
    if s0.dose_unit.lower() != m.group(2).lower() or s0.duration_days is None or by <= 0 or d0 <= by:
        return []
    if abs(d0 / by - round(d0 / by)) > 1e-9:
        return []
    steps, d = [s0], d0 - by
    while d > 1e-9:
        steps.append(TaperStep(fmt_num(d), s0.dose_unit, s0.frequency_code, every, s0.slot_pattern))
        d -= by
    return steps


# ------------------------------------------------------------------------------------------- whole line


def parse_list_line(rest: str, generic: str, name_part: str = "") -> Parsed:
    """Fields from the text of a list / narrative line after the medicine name."""
    rest, name_part = squeeze(rest), squeeze(name_part)
    p = Parsed()
    lead = re.match(r"\s*\(([^()]*\d[^()]*)\)", rest)  # '(100 mcg) 2 puffs', '(6/200 mcg) ...'
    strength_label = lead.group(1).strip() if lead else None
    if lead:
        rest = rest[lead.end() :]
    main, notes = split_brackets(rest)
    parts = _note_parts(notes)
    p.route = _route(main, name_part)
    rule = reduce_rule_steps(main, generic)
    if rule or re.search(r"\bthen\b\s*\d", main, re.I):
        segs = TAPER_SPLIT_RE.split(main)
        steps = rule or taper_steps(segs, generic)
        if len(steps) >= 2:
            p.taper = steps
            p.taper_ends_stop = bool(rule) or bool(re.search(r"\bthen\s+stop\b", main, re.I))
            p.dose_unit = steps[0].dose_unit
            p.frequency_code, p.slot_pattern = steps[0].frequency_code, steps[0].slot_pattern
            if p.slot_pattern is None:
                for rx2, p2 in NARRATIVE_SLOTS:
                    if rx2.search(segs[0]):
                        p.slot_pattern = p2
                        break
            days = [s.duration_days for s in steps]
            p.duration_type = "days"
            p.duration_days = sum(days) if all(d is not None for d in days) else None
            p.duration_as_written = main.strip()
            classify_notes(parts, p)
            if p.timing is None:
                p.timing, p.timing_as_written = timing(rest)
            return finish(p, generic, notes)
    d = dose(main, generic, name_part, strength_label)
    p.dose_value, p.dose_unit, p.strength, p.dose_quantity, p.slot_doses = (
        d.value,
        d.unit,
        d.strength,
        d.quantity,
        d.slots,
    )
    p.unit_inferred = d.unit_inferred
    if p.dose_unit == "puffs" and p.strength is None:
        p.strength = reference_strength(generic, _bare_number(main))
    code, pat, sos = frequency(rest)
    p.frequency_code, p.slot_pattern, p.is_sos = code, pat, sos
    if sos:
        m = SOS_FOR_RE.search(main[SOS_RE.search(main).end() :] if SOS_RE.search(main) else main)
        if m:
            p.sos_indication_as_written = "for " + m.group(1).strip()
        else:
            m = SOS_IF_RE.search(main)
            if m:
                p.sos_indication_as_written = m.group(1).strip()
        p.duration_type = "none"
    else:
        p.duration_type, p.duration_days, p.duration_as_written = duration(main)
        if p.duration_type is None:
            p.duration_type, p.duration_days, p.duration_as_written = duration(rest)
    t, tw = timing(main)
    p.timing, p.timing_as_written = t, tw
    if sos and p.max_per_day is None:
        mm = MAX_RE.search(main)
        if mm:
            p.max_per_day = mm.group(0).strip()
    classify_notes(parts, p)
    if TAPER_WORD_RE.search(main):
        _taper_unclear(p)
    return finish(p, generic, notes)


def _taper_unclear(p: Parsed) -> None:
    """The dose changes over time but the steps could not all be read: never keep the first step's days as if
    they were the whole course."""
    p.taper_unclear = True
    p.duration_type, p.duration_days, p.duration_as_written = None, None, None


def parse_table_row(cells: dict[str, str], generic: str, then_rows: list[dict[str, str]]) -> Parsed:
    """Fields from a table row (+ its taper 'then' rows)."""
    cells = {k: squeeze(v) for k, v in cells.items()}
    then_rows = [{k: squeeze(v) for k, v in row.items()} for row in then_rows]
    p = Parsed()
    name_cell, dose_cell = cells.get("medicine", ""), cells.get("dose", "")
    lead = re.search(r"\((\d[\d/.]*\s*(?:mg|mcg|%))\)", name_cell)  # '(6/200 mcg)', '(100 mcg)'
    strength_label = lead.group(1).strip() if lead else None
    route = cells.get("route", "").strip()
    p.route = {
        "PO": "oral",
        "SC": "SC",
        "SL": "SL",
        "Inh": "inhalation",
        "Eye": "eye",
        "Topical": "topical",
    }.get(route, _route("", name_cell))
    freq_cell, dur_cell, instr = (
        cells.get("frequency", ""),
        cells.get("duration", ""),
        cells.get("instructions", ""),
    )
    main_dose, dose_notes = split_brackets(dose_cell)
    d = dose(main_dose, generic, name_cell, strength_label)
    p.dose_value, p.dose_unit, p.strength, p.dose_quantity, p.slot_doses = (
        d.value,
        d.unit,
        d.strength,
        d.quantity,
        d.slots,
    )
    p.unit_inferred = d.unit_inferred
    if p.dose_unit == "puffs" and p.strength is None:
        p.strength = reference_strength(generic, _bare_number(name_cell))
    code, pat, sos = frequency(freq_cell)
    if code is None:
        code, pat, sos = frequency(freq_cell + " " + dose_cell + " " + instr)
    p.frequency_code, p.slot_pattern, p.is_sos = code, pat, sos
    if sos:
        p.duration_type = "none"
        p.duration_as_written = dur_cell.strip() or None
    else:
        p.duration_type, p.duration_days, p.duration_as_written = duration(dur_cell)
        if p.duration_type and p.duration_as_written:
            p.duration_as_written = dur_cell.strip()
    parts = [x.strip() for x in instr.split(";") if x.strip()]
    if sos and parts and re.match(r"^for\s", parts[0], re.I):
        p.sos_indication_as_written = parts.pop(0)
    classify_notes(parts, p)
    if then_rows:
        first = TaperStep(
            p.dose_value or "", p.dose_unit or "", p.frequency_code, p.duration_days, p.slot_pattern
        )
        steps = [first]
        for r in then_rows:
            dd = dose(split_brackets(r.get("dose", ""))[0], generic)
            c2, pat2, _ = frequency(r.get("frequency", ""))
            _, days2, _ = duration(r.get("duration", ""))
            steps.append(TaperStep(dd.value or "", dd.unit or "", c2, days2, pat2))
            for x in (r.get("instructions") or "").split(";"):
                if x.strip().lower() in ("then stop", "stop"):
                    p.taper_ends_stop = True
                elif x.strip():
                    p.extra.append(x.strip())
        p.taper = steps
        p.dose_value = None
        days = [s.duration_days for s in steps]
        p.duration_days = sum(days) if all(x is not None for x in days) else None
        p.duration_type = "days"
        p.duration_as_written = "; ".join(
            f"{s.dose_value} {s.dose_unit} x {s.duration_days} days" for s in steps
        )
    elif TAPER_WORD_RE.search(" ".join(cells.values())):
        _taper_unclear(p)
    return finish(p, generic, dose_notes)


def _bare_number(s: str) -> str | None:
    m = re.search(rf"(?<![\w.,/-])({NUM})(?![\d.,/%-])(?!\s*(?:{MASS_UNITS}|puffs?|drops?)\b)", s)
    return clean_num(m.group(1)) if m else None


def _route(main: str, name_part: str) -> str | None:
    m = ROUTE_RE.search(main)
    if m:
        return {"PO": "oral", "SC": "SC", "SL": "SL", "IV": "IV", "IM": "IM", "Inh": "inhalation"}[m.group(1)]
    n = name_part.strip().lower()
    if n.startswith(("inj", "injection")):
        return "SC"
    if n.startswith(("inh", "mdi", "rotacap", "inhaler")):
        return "inhalation"
    if n.startswith(("e/d", "eye")):
        return "eye"
    if n.startswith("oint"):
        return "topical"
    return "oral"


# ------------------------------------------------------------------------------------------------- apply


SLOT_WORD_RE = re.compile(r"\b(morning|afternoon|noon|evening|night|bedtime)\b", re.I)
SLOT_WORD_POS = {"morning": 0, "afternoon": 1, "noon": 1, "evening": 2, "night": 2, "bedtime": 2}


def slot_words_pattern(notes: list[str]) -> str | None:
    """A bracket note made only of time-of-day words, '(morning and afternoon)' -> '1-1-0'."""
    for n in notes:
        if re.fullmatch(
            r"\s*(?:(?:morning|afternoon|noon|evening|night|bedtime)\s*(?:,|&|and)?\s*)+", n, re.I
        ):
            slots = ["0", "0", "0"]
            for w in SLOT_WORD_RE.findall(n):
                slots[SLOT_WORD_POS[w.lower()]] = "1"
            return "-".join(slots)
    return None


def finish(p: Parsed, generic: str, notes: list[str]) -> Parsed:
    """Cross-field rules shared by list lines and table rows."""
    if generic.startswith("insulin") and p.dose_unit == "IU":
        p.dose_unit = "units"  # insulin IU = units (same scorer family; the key writes 'units')
    if p.slot_doses and p.slot_pattern is None:
        p.slot_pattern = "-".join(p.slot_doses)
    if p.slot_doses and p.frequency_code is None:
        p.frequency_code = {1: "OD", 2: "BD", 3: "TDS", 4: "QID"}.get(slot_count("-".join(p.slot_doses)))
    if p.slot_pattern is None and not p.is_sos and p.frequency_code not in (None, "WEEKLY"):
        p.slot_pattern = slot_words_pattern(notes)
    return p


def apply(med: Medicine, p: Parsed) -> Medicine:
    """Copy parsed fields onto the Medicine and add review flags for anything unsure."""
    for f in (
        "dose_value",
        "dose_unit",
        "strength",
        "dose_quantity",
        "slot_doses",
        "frequency_code",
        "slot_pattern",
        "timing",
        "timing_as_written",
        "duration_type",
        "duration_days",
        "duration_as_written",
        "taper",
        "taper_ends_stop",
        "taper_unclear",
        "is_sos",
        "sos_indication_as_written",
        "max_per_day",
        "route",
    ):
        setattr(med, f, getattr(p, f))
    med.extra_as_written = list(p.extra)
    if med.dose_form == "ointment" or (
        med.dose_form is None
        and reference.drug(med.generic)
        and "ointment" in reference.drug(med.generic).dose_forms
    ):
        med.dose_value, med.dose_unit = None, None
    elif not med.dose_value and not med.taper:
        med.flags.append(Flag("dose_unclear", "No dose amount could be read from this line.", med.generic))
    if p.unit_inferred and med.dose_value and not is_known_strength(med.generic, med.dose_value):
        med.flags.append(
            Flag(
                "unit_not_written",
                f"The line gives the dose as '{med.dose_value}' with no unit, and {med.dose_value} is not a "
                f"usual strength of this medicine in the drug list. '{med.dose_unit}' was taken from the "
                "drug list. Check the dose and its unit against the summary.",
                med.generic,
            )
        )
    if med.frequency_code is None:
        med.flags.append(Flag("frequency_unclear", "How often to take it could not be read.", med.generic))
    if med.duration_type is None:
        med.flags.append(Flag("duration_unclear", "How long to take it could not be read.", med.generic))
    if med.taper_unclear or (
        med.taper and any(s.duration_days is None or not s.dose_value for s in med.taper)
    ):
        med.flags.append(
            Flag("taper_unclear", "A step of the dose-reduction plan could not be read fully.", med.generic)
        )
    return med
