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
    "procedure": ["procedure", "procedure(s) done", "operative procedure", "operative notes"],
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
    "diet": ["diet"],
    "activity": ["activity", "physical activity"],
    "wound": ["wound care", "wound", "care of the wound"],
    "other": ["other", "others", "general", "other instructions"],
}
_NAME_TO_KEY = {n: k for k, names in HEADINGS.items() for n in names}
_SUB_TO_KEY = {n: k for k, names in ADVICE_SUBHEADINGS.items() for n in names}
_HEAD_RE = re.compile(r"^([A-Za-z][A-Za-z /&().'-]{0,60}?)\s*(?::|\s-)(?:\s+(.*))?$")
_SUB_RE = re.compile(r"^ {1,6}([A-Za-z][A-Za-z ]{1,30}?)\s*:\s*(.*)$")
_FOOTER_RE = re.compile(r"^(in case of emergency|for any emergency|dr\.? .*\((resident|consultant)\))", re.I)
_WARN_TAIL_RE = re.compile(
    r"^(report|go|come)\b.*:\s*$", re.I
)  # 'Danger signs - report to Casualty immediately:'


def heading_key(line: str) -> tuple[str, str] | None:
    """(section key, inline rest) if `line` is a section heading at column 0, else None."""
    if not line or line[0] == " ":
        return None
    m = _HEAD_RE.match(line)
    if not m:
        return None
    key = _NAME_TO_KEY.get(m.group(1).strip().lower())
    if key is None:
        return None
    rest = (m.group(2) or "").strip()
    if key == "warning_signs" and _WARN_TAIL_RE.match(rest):
        rest = ""
    return key, rest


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
                sec.template = _HEAD_RE.match(raw).group(1).strip()
            sec.parts.setdefault(current, [])
            if rest:
                sec.parts[current].append(Line(no, rest))
            continue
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


# ----------------------------------------------------------------------------------------------- header fields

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
