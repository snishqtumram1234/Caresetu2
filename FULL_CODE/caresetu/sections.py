"""Split a summary into its sections by heading patterns.

The pack uses five doctor styles (see docs/DATA_NOTES.md). A heading is a line at column 0 that matches one of
HEADINGS (with ':' or ' -' after it); text after the heading on the same line belongs to that section.
Advice sections have indented sub-headings (Diet, Activity, Wound care, Other...).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .dates import parse_date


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
    "diagnosis": ["diagnosis", "final diagnosis", "dx"],
    "history": ["brief history", "history", "h/o", "presenting complaints & history"],
    "course": ["hospital course", "course in hospital", "course", "course in the hospital"],
    "procedure": [
        "procedure",
        "procedure(s) done",
        "operative procedure",
        "operative notes",
        "operation notes",
        "operation details",
    ],
    "investigations": ["key investigations", "investigations", "ix", "relevant investigations"],
    "condition": [
        "condition at discharge",
        "condn at d/c",
        "status at discharge",
        "condition at the time of discharge",
    ],
    "medications": [
        "discharge medications",
        "medications at discharge",
        "rx on discharge",
        "adv on discharge",
        "treatment advised on discharge",
    ],
    "stop": ["medicines to be stopped", "please stop"],
    "advice": ["advice", "advice on discharge", "adv", "instructions", "general advice"],
    "warning_signs": [
        "return to emergency immediately if",
        "danger signs",
        "review sos if",
        "report immediately to casualty in case of",
        "come back to the hospital immediately if",
    ],
    "follow_up": ["follow-up", "f/u", "follow up", "review"],
}
ADVICE_SUBHEADINGS: dict[str, list[str]] = {
    "diet": ["diet", "food", "food and drink", "diet and fluids", "eating"],
    "activity": [
        "activity",
        "physical activity",
        "exercise",
        "exercises",
        "activity and exercise",
        "walking",
    ],
    "wound": ["wound care", "wound", "care of the wound", "dressing", "stitches"],
    "other": ["other", "others", "general", "other instructions", "other advice"],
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
_SUB_RE = re.compile(r"^ {0,6}([A-Za-z][A-Za-z ]{1,30}?)\s*:\s*(.*)$")
_FOOTER_RE = re.compile(r"^(in case of emergency|for any emergency|dr\.? .*\((resident|consultant)\))", re.I)
_WARN_TAIL_RE = re.compile(
    r"^(report|go|come)\b.*:\s*$", re.I
)  # 'Danger signs - report to Casualty immediately:'


def heading_key(line: str) -> tuple[str, str] | None:
    """(section key, inline rest) if `line` is a section heading at column 0, else None."""
    if not line or line[0] == " ":
        return None
    m = _HEAD_RE.match(line)
    key = _NAME_TO_KEY.get(m.group(1).strip().lower()) if m else None
    if key is None:
        return _loose_heading(line)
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
        hk = heading_key(raw)
        if hk:
            current, rest = hk
            sub = None
            sec.headings.setdefault(current, Line(no, raw))
            if current == "medications" and sec.template is None:
                hm = _HEAD_RE.match(raw) or _LOOSE_LINE_RE.match(raw)
                sec.template = hm.group(1).strip()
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
