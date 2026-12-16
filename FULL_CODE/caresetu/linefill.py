"""Use the line model only where the rules found no heading (ML plan, phase B).

When a summary has no known heading for the discharge medicines, the warning signs, the follow-up visits or
the advice, the rules cannot tell which lines belong there. The line model labels every line; lines it
gives one of those missing sections' labels (probability >= MIN_P) are moved into that section, and the
rules then read them exactly as before (drug_reference.csv, dose, frequency, duration, dates).

Safety:
- the model never runs when all four headings are known, which is every pack summary, so the scored output
  cannot change;
- a line the model calls a STOP goes to the stop block, never to the medicine list; a line that
  starts with a stop word ('STOP', 'Do not take', 'Discontinue') before a drug name is a STOP whatever the
  model says;
- the caller flags every plan built this way (`model_found_lines`), so a clinician must check it before the
  fridge sheet unlocks.
"""

from __future__ import annotations

from . import linemodel
from .find_meds import _STOP_LEAD_RE, _STOP_RE, first_drug, strip_bullet
from .sections import Line, Sections

MIN_P = 0.5
_TARGET = {
    "MED": ("medications", None),
    "MED_OTHER": ("medications", None),
    "STOP": ("stop", None),
    "WARN": ("warning_signs", None),
    "FOLLOWUP": ("follow_up", None),
    "DIET": ("advice", "diet"),
    "ACTIVITY": ("advice", "activity"),
    "WOUND": ("advice", "wound"),
    "ADVICE": ("advice", "other"),
}
_NEEDS = {"medications": "medications", "stop": "medications"}  # stop lines are looked for with the medicines


def missing_keys(sec: Sections) -> list[str]:
    return [k for k in ("medications", "warning_signs", "follow_up", "advice") if k not in sec.headings]


def fill_missing(sec: Sections, norm: str) -> dict[str, int]:
    """Move model-found lines into the missing sections. -> {section: number of lines moved}."""
    missing = missing_keys(sec)
    model = linemodel.get_model() if missing else None
    if model is None:
        return {}
    lines = [Line(no, raw) for no, raw in enumerate(norm.split("\n")) if raw.strip()]
    preds = model.predict([ln.text for ln in lines])
    moved: dict[str, int] = {}
    taken: set[int] = set()
    for ln, (label, p) in zip(lines, preds, strict=True):
        body = strip_bullet(ln.text)
        if (_STOP_RE.match(body) or _STOP_LEAD_RE.match(body)) and first_drug(body):
            label, p = "STOP", 1.0  # a clear stop word before a drug name is a stop, whatever the model says
        if p < MIN_P or label not in _TARGET:
            continue
        key, sub = _TARGET[label]
        if _NEEDS.get(key, key) not in missing:
            continue
        if label == "MED_OTHER" and not _near_medicine(lines, preds, ln.no):
            continue
        if sub:
            sec.advice.setdefault(sub, []).append(Line(ln.no, ln.text.strip()))
        else:
            sec.parts.setdefault(key, []).append(ln)
        taken.add(ln.no)
        moved[key] = moved.get(key, 0) + 1
    if not taken:
        return {}
    for key, part in list(sec.parts.items()):
        if key in moved:
            continue
        sec.parts[key] = [ln for ln in part if ln.no not in taken]
    sec.header = [ln for ln in sec.header if ln.no not in taken]
    for key in [k for k in ("medications", "stop") if k in moved]:
        sec.parts[key].sort(key=lambda ln: ln.no)
    return moved


def _near_medicine(lines: list[Line], preds: list[tuple[str, float]], no: int) -> bool:
    """A table border / header row or 'continue previous ...' line counts only next to medicine lines."""
    pos = next(i for i, ln in enumerate(lines) if ln.no == no)
    window = preds[max(0, pos - 3) : pos + 4]
    return any(lab in ("MED", "STOP") and p >= MIN_P for lab, p in window)
