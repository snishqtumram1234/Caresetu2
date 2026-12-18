"""Split a summary into its sections by heading patterns.

The pack uses five doctor styles (see docs/DATA_NOTES.md). A heading is a line at column 0 that matches one of
HEADINGS (with ':' or ' -' after it); text after the heading on the same line belongs to that section.
Advice sections have indented sub-headings (Diet, Activity, Wound care, Other...).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import reference
from .dates import find_dates, parse_date


@dataclass
class Line:
    no: int  # 0-based line number in the normalised text
    text: str


@dataclass
class Sections:
    template: str | None = None  # the medication heading as written, identifies the doctor style
    header: list[Line] = field(default_factory=list)
    parts: dict[str, list[Line]] = field(default_factory=dict)  # section key -> lines (heading excluded)
    advice: dict[str, list[Line]] = field(default_factory=dict)  # diet / activity / wound / other
    headings: dict[str, Line] = field(default_factory=dict)  # section key -> heading line

    def get(self, key: str) -> list[Line]:
        return self.parts.get(key, [])


# section key -> heading names (lower case, compared after stripping the ':' or ' -' separator)
HEADINGS: dict[str, list[str]] = {
    "diagnosis": ["diagnosis", "final diagnosis", "dx", "final impression", "impression", "diagnoses"],
    "history": [
        "brief history",
        "history",
        "h/o",
        "presenting complaints & history",
        "presenting complaint",
        "presenting complaints",
        "background",
        "clinical history",
    ],
    "course": [
        "hospital course",
        "course in hospital",
        "course",
        "course in the hospital",
        "summary of stay",
        "hospital stay",
        "stay in hospital",
    ],
    "procedure": [
        "procedure",
        "procedure(s) done",
        "operative procedure",
        "operative notes",
        "operation notes",
        "operation details",
        "surgery done",
        "procedure done",
    ],
    "investigations": [
        "key investigations",
        "investigations",
        "ix",
        "relevant investigations",
        "labs",
        "lab results",
    ],
    "condition": [
        "condition at discharge",
        "condn at d/c",
        "status at discharge",
        "condition at the time of discharge",
        "condition on leaving",
    ],
    "medications": [
        "discharge medications",
        "medications at discharge",
        "rx on discharge",
        "adv on discharge",
        "treatment advised on discharge",
    ],
    "stop": ["medicines to be stopped", "please stop"],
    "advice": ["advice", "advice on discharge", "adv", "instructions", "general advice", "lifestyle"],
    "warning_signs": [
        "return to emergency immediately if",
        "danger signs",
        "review sos if",
        "report immediately to casualty in case of",
        "come back to the hospital immediately if",
    ],
    "follow_up": ["follow-up", "f/u", "follow up", "review", "revisit", "next visit"],
}
ADVICE_SUBHEADINGS: dict[str, list[str]] = {
    "diet": ["diet", "food", "food and drink", "diet and fluids", "eating", "nutrition"],
    "activity": [
        "activity",
        "physical activity",
        "exercise",
        "exercises",
        "activity and exercise",
        "walking",
    ],
    "wound": ["wound care", "wound", "care of the wound", "dressing", "stitches"],
    "other": ["other", "others", "general", "other instructions", "other advice", "also", "misc"],
}

# Headings written in other words, with or without ':' after them ('Medicines to continue at home',
# 'Stop these medicines', 'When to rush back to hospital', 'Next visits', 'Home care tips').
# The whole line must be the heading: short, no digits, no full stop, and it must start (or end) with the
# words below, so a sentence such as 'Continue previous medications as before.' is never a heading.
_MEDS = r"(?:medicines?|medications?|meds|drugs|tablets|prescription)"
_LOOSE_HEADINGS: list[tuple[str, re.Pattern[str]]] = [
    (
        "stop",
        re.compile(
            rf"^(?:please\s+)?(?:stop|discontinue|do\s+not\s+take)\b.*\b{_MEDS}"
            rf"|^{_MEDS}\s+(?:to\s+(?:be\s+)?)?(?:stop(?:ped)?|discontinued?|not\s+to\s+(?:be\s+)?taken?)\b"
            rf"|^(?:stopped|discontinued)\s+{_MEDS}$"
        ),
    ),
    (
        "medications",
        re.compile(
            rf"^(?:(?:your|home|discharge|current|daily|take\s+home)\s+)?{_MEDS}"
            r"(?:\s+(?:to\s+(?:continue|take|be\s+taken)|at\s+home|on\s+discharge|after\s+discharge|advised"
            r"|prescribed|list|to\s+continue\s+at\s+home|to\s+take\s+at\s+home|and\s+doses?)\b[a-z ]*)?$"
        ),
    ),
    (
        "warning_signs",
        re.compile(
            r"^(?:when\s+to\s+(?:rush|come|go|return)\s+back|when\s+to\s+(?:come|go|return|rush)\s+to"
            r"|(?:warning|danger|emergency)\s+signs?|red\s+flags?|signs\s+to\s+watch|come\s+back\s+(?:immediately\s+)?if"
            r"|go\s+to\s+(?:the\s+)?(?:hospital|emergency|casualty)\s+(?:immediately\s+)?if)\b[a-z ]*$"
        ),
    ),
    (
        "follow_up",
        re.compile(
            r"^(?:(?:your\s+)?next\s+(?:visits?|appointments?|reviews?|check[- ]?ups?)"
            r"|follow[- ]?up\s+(?:visits?|appointments?|plan|dates?)"
            r"|(?:review|opd)\s+(?:visits?|appointments?|dates?)"
            r"|appointments?)$"
        ),
    ),
    (
        "advice",
        re.compile(
            r"^(?:home\s+care(?:\s+(?:tips|advice|instructions))?|care\s+(?:at\s+home|tips)"
            r"|(?:advice|instructions)\s+(?:at|for)\s+home|lifestyle\s+advice|general\s+instructions"
            r"|discharge\s+(?:advice|instructions)|do'?s\s+and\s+don'?ts)$"
        ),
    ),
]
_LOOSE_LINE_RE = re.compile(r"^([A-Za-z][A-Za-z '/&-]{2,60}?)\s*(?::|\s-)?\s*$")
_NAME_TO_KEY = {n: k for k, names in HEADINGS.items() for n in names}
_SUB_TO_KEY = {n: k for k, names in ADVICE_SUBHEADINGS.items() for n in names}
_HEAD_RE = re.compile(r"^([A-Za-z][A-Za-z /&().'-]{0,60}?)\s*(?::|\s-)(?:\s+(.*))?$")
_INLINE_SUB_RE = re.compile(r"^ {0,6}([a-z][a-z ]{1,30}?) +([A-Z].*)$")
_SUB_RE = re.compile(r"^ {0,6}([A-Za-z][A-Za-z ]{1,30}?)\s*:\s*(.*)$")
_FOOTER_RE = re.compile(r"^(in case of emergency|for any emergency|dr\.? .*\((resident|consultant)\))", re.I)
_WARN_TAIL_RE = re.compile(
    r"^(report|go|come)\b.*:\s*$", re.I
)  # 'Danger signs - report to Casualty immediately:'


# Formats the pack never uses (no pack line starts with '#' or '**'; checked on all 2,000), so none of the
# rules below can change a pack summary's sections:
# - a Markdown heading ('## Medicines to discontinue', '**Lifestyle**'), indented or not;
# - a medicine / stop heading with the drug on the same line, no ':' ('medicines to be stopped Tab. X 1 mg');
# - inside the medicines or stop block, a short heading-like line with no drug ('CLINICAL HISTORY:', 'ALSO',
#   '## Labs') ends the block, so the lines after it are never read as medicines (a drug with a dose
#   left after it raises the 'medicine_not_on_plan' alarm in accounting).
OTHER = "other_section"  # a heading we do not know: its lines belong to no plan section
_MD_RE = re.compile(r"^\s*(?:#{1,6}(?=\s|[A-Za-z])|\*\*)")
_SHORT_HEAD_RE = re.compile(r"^([A-Za-z][A-Za-z /&'-]{1,40}?)\s*:?$")
_INLINE_NAMES = sorted(
    (
        (n, k)
        for n, k in _NAME_TO_KEY.items()
        if (k in ("medications", "stop", "warning_signs") and " " in n) or n in ("follow-up", "f/u")
    ),
    key=lambda nk: len(nk[0]),
    reverse=True,
)


def markdown_heading(line: str) -> tuple[str, str] | None:
    """(key, rest) for a Markdown heading line, else None. An unknown one -> (OTHER, text after it)."""
    if not _MD_RE.match(line):
        return None
    cand = re.sub(r"^#{1,6}\s*", "", line.strip()).replace("**", "").strip()
    if not cand:
        return None
    hk = heading_key(cand)
    if hk:
        return hk
    sub = cand.rstrip(": ").lower()
    if sub in _SUB_TO_KEY:
        return "advice:" + _SUB_TO_KEY[sub], ""
    if _SHORT_HEAD_RE.match(cand) and len(cand.split()) <= 6:
        return OTHER, ""
    return OTHER, cand


def ends_med_block(line: str) -> str | None:
    """A short heading-like line with no drug inside the medicines / stop block -> its name, else None."""
    body = line.strip().strip("•*-").strip()
    m = _SHORT_HEAD_RE.match(body)
    if not m or len(m.group(1).split()) > 4 or reference.find_drugs(body):
        return None
    name = m.group(1).strip()
    if _MED_GROUP_RE.search(name):  # 'Morning:', 'SOS', 'Tablets:' may head a group of real medicines
        return None
    if body.endswith(":") or (name.isupper() and len(name) > 3):
        return name
    return None


_MED_GROUP_RE = re.compile(
    r"\b(?:morning|afternoon|evening|night|bedtime|noon|sos|prn|daily|once|twice|before|after|with|food|meals?"
    r"|empty|stomach|tabs?|tablets?|caps?|capsules?|inj|injections?|inhalers?|insulin|drops?|syrups?|ointments?"
    r"|creams?|sprays?|patch(?:es)?|continue[ds]?|new|changed?|regular|other|when|needed|weeks?|days?|months?)\b",
    re.I,
)


def _inline_heading(line: str) -> tuple[str, str] | None:
    """'medicines to be stopped Tab. Glimepiride 1 mg' (no ':') -> ('stop', 'Tab. Glimepiride 1 mg')."""
    low = line.lower()
    for name, key in _INLINE_NAMES:
        if low.startswith(name + " "):
            rest = line[len(name) :].strip()
            if not rest:
                continue
            if key in ("medications", "stop") and reference.find_drugs(rest):
                return key, rest
            if key == "warning_signs" and not reference.find_drugs(rest):
                return key, rest
            if key == "follow_up" and find_dates(rest):
                # 'F/u Obs OPD 12.06.2026' is a short visit line the follow-up reader reads whole;
                # 'follow-up Review with reports ... 02/05/2026' is a heading, then the visit
                return key, (line.strip() if name == "f/u" else rest)
    return None


def heading_key(line: str) -> tuple[str, str] | None:
    """(section key, inline rest) if `line` is a section heading at column 0, else None."""
    if not line or line[0] == " ":
        return None
    m = _HEAD_RE.match(line)
    key = _NAME_TO_KEY.get(m.group(1).strip().lower()) if m else None
    if key is None:
        return _loose_heading(line) or _inline_heading(line)
    rest = (m.group(2) or "").strip()
    if key == "warning_signs" and _WARN_TAIL_RE.match(rest):
        rest = ""
    return key, rest


def _loose_heading(line: str) -> tuple[str, str] | None:
    """A heading in other words that fills the whole line, e.g. 'Medicines to continue at home'."""
    m = _LOOSE_LINE_RE.match(line)
    if not m:
        return None
    name = re.sub(r"\s+", " ", m.group(1).strip().lower())
    if len(name.split()) > 7:
        return None
    if name in _NAME_TO_KEY:
        return _NAME_TO_KEY[name], ""
    for key, pat in _LOOSE_HEADINGS:
        if pat.match(name):
            return key, ""
    return None


def split_sections(text: str) -> Sections:
    """Split normalised summary text into sections. Lines keep their 0-based line numbers."""
    sec = Sections()
    current = "header"
    sub = None
    for no, raw in enumerate(text.split("\n")):
        if not raw.strip():
            continue
        if _FOOTER_RE.match(raw.strip()) and not raw.startswith(" "):
            current, sub = "footer", None
            sec.parts.setdefault("footer", []).append(Line(no, raw))
            continue
        hk = markdown_heading(raw) or heading_key(raw)
        if hk and hk[0].startswith("advice:"):  # '**Eating**': an advice sub-heading
            current, sub = "advice", hk[0].split(":", 1)[1]
            sec.headings.setdefault("advice", Line(no, raw))
            sec.parts.setdefault("advice", [])
            sec.advice.setdefault(sub, [])
            continue
        if not hk and current in ("medications", "stop"):
            name = ends_med_block(raw)
            if name:
                key = _SUB_TO_KEY.get(name.lower())
                if key:
                    current, sub = "advice", key
                    sec.headings.setdefault("advice", Line(no, raw))
                    sec.advice.setdefault(key, [])
                else:
                    current, sub = OTHER, None
                continue
        if hk:
            current, rest = hk
            sub = None
            sec.headings.setdefault(current, Line(no, raw))
            if current == "medications" and sec.template is None:
                plain = re.sub(r"^#{1,6}\s*", "", raw.strip()).replace("**", "").strip()
                hm = _HEAD_RE.match(plain) or _LOOSE_LINE_RE.match(plain)
                # a Markdown or same-line heading ('## Prescription', 'discharge medications Tab. X')
                sec.template = hm.group(1).strip() if hm else plain[: len(plain) - len(rest)].strip() or plain
            sec.parts.setdefault(current, [])
            if rest:
                sec.parts[current].append(Line(no, rest))
            continue
        if current != "advice" and not raw.startswith(" "):
            m = _SUB_RE.match(raw)
            if (
                m and m.group(1).strip().lower() in _SUB_TO_KEY
            ):  # 'Wound care:' with no 'Advice' heading above it
                current = "advice"
                sec.headings.setdefault("advice", Line(no, raw))
                sec.parts.setdefault("advice", [])
        if current == "header":
            sec.header.append(Line(no, raw))
            continue
        if current == "advice":
            bare = re.sub(r"^#{1,6}\s*", "", raw.strip()).replace("**", "").rstrip(": ").lower()
            if bare in _SUB_TO_KEY and len(raw) - len(raw.lstrip()) <= 6:  # '  EATING', '  ## Nutrition'
                sub = _SUB_TO_KEY[bare]
                sec.advice.setdefault(sub, [])
                continue
            im = _INLINE_SUB_RE.match(raw)
            if (
                im and im.group(1) in _SUB_TO_KEY
            ):  # 'diet DM diet: no sugar' (lower-case name, then a capital)
                sub = _SUB_TO_KEY[im.group(1)]
                sec.advice.setdefault(sub, []).append(Line(no, im.group(2).strip()))
                continue
            m = _SUB_RE.match(raw)
            if m and m.group(1).strip().lower() in _SUB_TO_KEY:
                sub = _SUB_TO_KEY[m.group(1).strip().lower()]
                sec.advice.setdefault(sub, [])
                if m.group(2).strip():
                    sec.advice[sub].append(Line(no, m.group(2).strip()))
                continue
            if sub:
                sec.advice[sub].append(Line(no, raw))
                continue
        sec.parts.setdefault(current, []).append(Line(no, raw))
    return sec


# ---------------------------------------------------------------- header fields

_DOA_RE = re.compile(r"(?:\bDOA\b|Admitted on|Date of admission)\s*[:\-]\s*(.+?)(?=\s{2,}|\s\||$)", re.I)
_DOD_RE = re.compile(r"(?:\bDOD\b|Discharged on|Date of discharge)\s*[:\-]\s*(.+?)(?=\s{2,}|\s\||$)", re.I)
_NAME_RES = [
    re.compile(r"^(?:Patient name|Name|Patient)\s*[:\-]\s*(.+?)(?=\s{2,}|\s\||\s+Age\b|$)"),
    re.compile(r"^Pt\s*:\s*([^,]+),"),
]
_AGE_SEX_RES = [
    re.compile(r"\|\s*(\d{1,3})\s*Y\s*/\s*([MF])\b"),  # Name - X | 32 Y/F |
    re.compile(r"Age\s*/\s*Sex\s*:\s*(\d{1,3})\s*(?:yrs?|Y)?\s*/\s*(Male|Female|M|F)\b", re.I),
    re.compile(r"^Pt\s*:[^,]+,\s*(\d{1,3})\s*/\s*([MF])\b"),
    re.compile(r"Age\s*:\s*(\d{1,3})\s*(?:years|yrs|Y)?\s+Sex\s*:\s*(Male|Female)", re.I),
]
_DEPT_RE = re.compile(
    r"(?:Department of|Dept\. of|CDH /|\()\s*([A-Z][A-Za-z &]+?)(?:\s*/|\s*-\s*Discharge|\)|$)"
)


def header_fields(header: list[Line]) -> dict[str, str | None]:
    """Patient name, age, sex, DOA/DOD (ISO) and department from the header lines."""
    out: dict[str, str | None] = {
        "name": None,
        "age": None,
        "sex": None,
        "doa": None,
        "dod": None,
        "department": None,
    }
    for ln in header:
        s = ln.text.strip()
        if out["name"] is None:
            for rx in _NAME_RES:
                m = rx.search(s)
                if m:
                    out["name"] = m.group(1).strip()
                    break
        if out["age"] is None:
            for rx in _AGE_SEX_RES:
                m = rx.search(s)
                if m:
                    out["age"] = m.group(1)
                    out["sex"] = "F" if m.group(2).upper().startswith("F") else "M"
                    break
        m = _DOA_RE.search(s)
        if m and out["doa"] is None:
            out["doa"] = parse_date(m.group(1))
        m = _DOD_RE.search(s)
        if m and out["dod"] is None:
            out["dod"] = parse_date(m.group(1))
        if out["department"] is None:
            m = _DEPT_RE.search(s)
            if m and "hospital" not in m.group(1).lower():
                out["department"] = m.group(1).strip()
    return out
