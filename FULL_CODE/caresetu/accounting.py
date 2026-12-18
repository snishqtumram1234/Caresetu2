"""No-drop accounting checks over medicine lines and reference drugs (CLAUDE.md §4).

1. Every non-empty line of the medications section / STOP block is consumed as exactly one of:
   medicine · stop · continue_previous · taper_step · nonmed (border, header). A leftover = alarm.
2. Every reference-drug mention anywhere in the summary gets a label: discharge medicine · stopped ·
   hospital-only · instruction (named inside a medicine line, e.g. 'keep apart from iron') ·
   elsewhere (history, course, advice ...). An unlabelled mention = alarm.
"""

from __future__ import annotations

import re

from . import reference
from .find_meds import MedLine
from .sections import Sections

CONSUMED = {"medicine", "stop", "continue_previous", "taper_step", "nonmed", "negated", "advice"}


def account(text: str, sections: Sections, med_lines: list[MedLine], medicine_generics: list[str]) -> dict:
    """-> {"alarms": [...], "drug_labels": [...], "line_kinds": {...}}"""
    alarms: list[dict] = []
    kinds: dict[str, int] = {}
    for ml in med_lines:
        kinds[ml.kind] = kinds.get(ml.kind, 0) + 1
        if ml.kind not in CONSUMED:
            alarms.append({"type": "leftover_line", "line": ml.line.no, "text": ml.line.text.strip()})
        if ml.kind in ("medicine", "stop") and not ml.generic:
            alarms.append(
                {"type": f"unknown_{ml.kind}_line", "line": ml.line.no, "text": ml.line.text.strip()}
            )
        if ml.kind == "negated":
            alarms.append({"type": "negated_medicine_line", "line": ml.line.no, "text": ml.line.text.strip()})
        if ml.kind == "medicine" and ml.note.startswith("meaning_check"):
            alarms.append(
                {"type": "negation_in_medicine_line", "line": ml.line.no, "text": ml.line.text.strip()}
            )
        if ml.kind == "nonmed" and ml.note.startswith("unknown table column"):
            alarms.append({"type": "unknown_table_column", "line": ml.line.no, "text": ml.note})
        if ml.kind == "medicine" and several_medicines(ml.line.text):
            alarms.append(
                {"type": "several_medicines_on_one_line", "line": ml.line.no, "text": ml.line.text.strip()}
            )
        if ml.kind == "nonmed" and ml.note.startswith("hospital-only"):
            alarms.append(
                {"type": "hospital_only_in_med_section", "line": ml.line.no, "text": ml.line.text.strip()}
            )
    # medication-section line numbers -> the MedLines that consumed them (several when a line was split)
    by_line: dict[int, list[MedLine]] = {}
    for ml in med_lines:
        by_line.setdefault(ml.line.no, []).append(ml)
    lines = text.split("\n")
    offsets, pos = [], 0
    for ln in lines:
        offsets.append(pos)
        pos += len(ln) + 1
    labels = []
    # the story of the stay names drugs given in hospital ('Treated with Tab. Azithromycin 500 mg'):
    # those are not plan lines
    story = (
        {ln.no for ln in sections.header}
        | {ln.no for key in _STORY for ln in sections.get(key)}
        | {ln.no for key in _STORY if key in sections.headings for ln in [sections.headings[key]]}
    )
    stopped = {ml.generic for ml in med_lines if ml.kind == "stop" and ml.generic}
    meds = set(medicine_generics)
    for hit in reference.find_drugs(text):
        lno = _line_of(offsets, hit.start)
        here = by_line.get(lno, [])
        ml = next((x for x in here if x.generic == hit.generic), here[0] if here else None)
        if ml is not None and ml.kind == "medicine" and ml.generic == hit.generic and hit.generic in meds:
            label = "discharge medicine"
        elif ml is not None and ml.kind == "stop" and ml.generic == hit.generic:
            label = "stopped"
        elif ml is not None and ml.kind == "negated" and ml.generic == hit.generic:
            label = "not to take (flagged)"
        elif not reference.is_discharge_drug(hit.generic):
            label = "hospital-only"
        elif ml is not None and ml.kind in ("medicine", "stop", "continue_previous", "taper_step"):
            label = "instruction"
        elif ml is None:
            label = "elsewhere"
        else:
            label = ""
        if hit.generic in stopped and label in ("elsewhere", "instruction"):
            label = label + " (stopped medicine)"
        labels.append({"line": lno, "name": hit.text, "generic": hit.generic, "label": label})
        if not label:
            alarms.append({"type": "unlabelled_drug", "line": lno, "text": hit.text})
        # a take-home drug written with its own amount ('Glimepiride 1 mg') that is on no list of the plan:
        # it may be a medicine the patient must take (or stop) that a heading we did not know hid from us
        negated = {x.generic for x in med_lines if x.kind == "negated" and x.generic}
        if (
            label.startswith("elsewhere")
            and lno not in story
            and reference.is_discharge_drug(hit.generic)
            and hit.generic not in meds | stopped | negated
            and _AMOUNT_AFTER.match(text[hit.end :])
        ):
            alarms.append(
                {
                    "type": "medicine_not_on_plan",
                    "line": lno,
                    "text": f"{hit.text} is written with a dose but is on no list: {lines[lno].strip()}",
                }
            )
    for g in sorted(meds & stopped):
        alarms.append(
            {"type": "medicine_to_take_and_to_stop", "text": f"{g} is on the take list and the stop list"}
        )
    for g in sorted({g for g in medicine_generics if medicine_generics.count(g) > 1}):
        alarms.append({"type": "medicine_listed_twice", "text": f"{g} is on the take list more than once"})
    return {"alarms": alarms, "drug_labels": labels, "line_kinds": kinds}


_STORY = ("diagnosis", "history", "course", "procedure", "investigations", "condition", "footer")
_AMOUNT_AFTER = re.compile(r"^[^,;]{0,40}?\d+(?:\.\d+)?\s*(?:mg|mcg|g|units?|iu|ml)\b", re.I)


def several_medicines(text: str) -> bool:
    """Two or more different take-home drugs on one line, each followed by its own amount: only the first
    would be read, so a human must split the line."""
    with_amount = {
        h.generic
        for h in reference.find_drugs(text)
        if reference.is_discharge_drug(h.generic) and _AMOUNT_AFTER.match(text[h.end :])
    }
    return len(with_amount) >= 2


def _line_of(offsets: list[int], pos: int) -> int:
    lo, hi = 0, len(offsets) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if offsets[mid] <= pos:
            lo = mid
        else:
            hi = mid - 1
    return lo
