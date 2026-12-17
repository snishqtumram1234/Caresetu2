"""English plain-language plan from templates (layout modelled on the official gold plans).

Scorer-safe layout (CLAUDE.md §6): every medicine starts its own line with name + dose; the how-to line,
any daily maximum and the purpose follow on their own lines (no other amount can fall in the 200-character
window after the name on the same line); only source medicines are named; dates are ISO.
"""

from __future__ import annotations

import dataclasses
import re
from datetime import date

from . import care_plan as cp
from . import extras, plain_en, reference
from .models import Medicine, Plan

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
UNIT_PLURAL = {
    "dose": "doses",
    "tablet": "tablets",
    "puff": "puffs",
    "capsule": "capsules",
    "sachet": "sachets",
    "drop": "drops",
    "tab": "tablets",
    "tabs": "tablets",
}


def long_date(iso: str) -> str:
    """'2026-06-05' -> 'Friday, 5 June 2026' (the same date, written in words)."""
    d = date.fromisoformat(iso)
    return f"{DAYS[d.weekday()]}, {d.day} {MONTHS[d.month - 1]} {d.year}"


_PHONE_RE = re.compile(r"(?<![\d/.])(?:\+?\d[\d -]{5,}\d|1\d\d)(?![\d/.%])")


def emergency_phones(plan: Plan) -> list[str]:
    """Phone numbers written in the summary's emergency line ('call 108', 'contact 0253-2224455')."""
    line = re.sub(r"\(24\s*(?:x\s*7|hours?|hrs?)\)|24\s*x\s*7", "", plan.emergency_line or "", flags=re.I)
    return [p.strip() for p in _PHONE_RE.findall(line)]


def hospital_name(plan: Plan) -> str:
    m = re.search(r"\b((?:[A-Z][a-z]+ )+(?:District |General |Civil )?Hospital)\b", plan.emergency_line or "")
    if m:
        return m.group(1)
    return plan.hospital or "the hospital"


def max_line(as_written: str) -> str:
    """'max 4 doses/day' -> 'Do not take more than 4 doses in a day.' (numbers copied as written)."""
    s = as_written.strip().strip("()")
    m = re.search(
        r"(?:max(?:imum)?|not more than|up to)\s*(\d+)\s*([a-z]+)\s*"
        r"(?:/|per|in|a)\s*(?:a\s+|one\s+)?(?:day|24 ?h(?:ours|rs)?)\b",
        s,
        re.I,
    )
    if m:
        n, unit = m.group(1), m.group(2).lower()
        unit = UNIT_PLURAL.get(unit, unit) if n != "1" else unit
        return f"Do not take more than {n} {unit} in a day."
    return f"Daily limit: {s}."


def medicine_block(i: int, m: Medicine) -> list[str]:
    head = f"{i}. {cp.display_name(m)}"
    dose = cp.dose_string(m)
    if dose:
        head += f" {dose}"
    out = [head]
    how = cp.how_to_take(dataclasses.replace(m, max_per_day=None, extra_as_written=[]))
    out.append(f"   - {how}")
    if m.max_per_day:
        out.append(f"   - {max_line(m.max_per_day)}")
    out += [f"   - {extras.english(e)}" for e in m.extra_as_written]
    if m.taper_unclear:
        out.append(f"   - {TAPER_UNCLEAR}")
    d = reference.drug(m.generic)
    if d and d.purpose:
        foreign = {x.generic for x in reference.find_drugs(d.purpose)} - {m.generic}
        if not foreign:
            out.append(f"   - What it is for: {d.purpose.rstrip('.')}.")
    return out


def stop_line(s, take_generics: set[str]) -> list[str]:
    name = cp.stop_entry(s)
    if s.generic in take_generics and s.strength:
        # same medicine also continues at another dose: put the old strength before the name, so that it never
        # falls in the window after the name
        base = name[: -len(s.strength)].strip() if name.endswith(s.strength) else name
        name = f"the old {s.strength} dose of {base}"
    out = [f"- STOP {name}. Do not take it any more."]
    if s.reason:
        out.append(f"  Reason: {plain_en.sentence(s.reason)}")
    return out


TAPER_UNCLEAR = (
    "The dose-reduction plan could not be read fully: follow the plan written in your discharge summary "
    "and ask your doctor before changing the dose."
)


def do_not_line(s) -> str:
    """A line that said not to take a medicine without a clear STOP (always flagged for the clinician)."""
    return f"- Do not take {cp.stop_entry(s)}. Ask your doctor before taking it again."


def continue_line(as_written: str) -> str:
    m = re.search(r"for (.+?) as before", as_written, re.I)
    if m:
        what = plain_en.expand_abbreviations(m.group(1))
        return f"- Keep taking your earlier medicines for {what}, the same way as before. Do not change them."
    return "- " + plain_en.sentence(as_written)


def diagnosis_lines(plan: Plan) -> list[str]:
    diag = plan.diagnosis or []
    if isinstance(diag, str):
        diag = [diag]
    out = []
    for d in diag:
        d = re.sub(r"^\s*\d+[.)]\s*", "", d).strip()
        if d:
            out.append("- " + plain_en.expand_abbreviations(d).rstrip(".") + ".")
    return out


def follow_up_line(f) -> str:
    parts = [f"- {f.date} ({long_date(f.date)})"]
    where = plain_en.simplify(f.with_whom) if f.with_whom else "Hospital"
    text = f"{parts[0]}: {where}."
    if f.purpose:
        text += f" {plain_en.sentence(f.purpose)}"
    if f.tests_to_bring:
        tests = [plain_en.expand_abbreviations(t) for t in f.tests_to_bring]
        if all(re.search(r"\breports?$|\bfilms?\b|\bplates?\b|\bchart\b", t, re.I) for t in tests):
            text += f" Bring with you: {', '.join(tests)}."  # already says what to bring ('X-ray films')
        else:
            text += f" Bring with you: {', '.join(tests)} report(s)."
    return text


LEGEND_TITLE = "SHORT WORDS USED ABOVE"


def legend(text: str) -> list[str]:
    """Units and medicine forms (mg, ml, XL, ...) used above, each with its glossary meaning, once."""
    rows = plain_en.short_words(text)
    if not rows:
        return []
    return ["", LEGEND_TITLE] + [f"- {a}: {p}." for a, p in rows]


def section(title: str, items: list[str]) -> list[str]:
    if not items:
        return []
    return ["", title] + [f"- {plain_en.sentence(x)}" for x in items]


def write_en(plan: Plan) -> str:
    hosp = hospital_name(plan)
    lines = [f"MY CARE PLAN - {hosp}"]
    who = []
    if plan.patient_name:
        who.append(f"Name: {plan.patient_name}")
    if plan.age:
        who.append(f"Age: {plan.age} years" if plan.age.isdigit() else f"Age: {plan.age}")
    if who:
        lines.append("    ".join(who))
    if plan.dod:
        lines.append(f"Went home from hospital on: {plan.dod} ({long_date(plan.dod)})")

    diag = diagnosis_lines(plan)
    if diag or plan.department:
        lines += ["", "WHY YOU WERE IN HOSPITAL"]
        if plan.department:
            dept = plain_en.expand_abbreviations(plan.department)
            lines.append(f"You were treated by the {dept} team for:")
        lines += diag

    lines += ["", "YOUR MEDICINES (take exactly as written)"]
    if plan.medicines:
        for i, m in enumerate(plan.medicines, 1):
            lines += medicine_block(i, m)
    else:
        lines.append("No new medicines were written for you to take at home.")
    if plan.continue_previous:
        lines.append(continue_line(plan.continue_previous))

    if plan.stops or plan.do_not_take:
        take = {m.generic for m in plan.medicines}
        lines += ["", "MEDICINES TO STOP"]
        for s in plan.stops:
            lines += stop_line(s, take)
        lines += [do_not_line(s) for s in plan.do_not_take]

    lines += section("GO TO HOSPITAL IMMEDIATELY IF YOU HAVE ANY OF THESE", plan.warning_signs)
    lines += section("FOOD", plan.diet)
    lines += section("ACTIVITY", plan.activity)
    lines += section("WOUND CARE", plan.wound_care)
    lines += section("OTHER ADVICE", plan.other_advice)

    if plan.follow_ups or plan.follow_up_notes:
        lines += ["", "YOUR NEXT HOSPITAL VISITS"]
        lines += [follow_up_line(f) for f in plan.follow_ups]
        lines += [f"- {plain_en.sentence(x)}" for x in plan.follow_up_notes]  # no date given: as written

    lines += legend("\n".join(lines))
    lines += [""]
    if hosp != "the hospital":
        lines.append(f"In an emergency, go to the Casualty of {hosp} (open day and night).")
    else:
        lines.append("In an emergency, go to the hospital Casualty at once.")
    phones = emergency_phones(plan)
    if phones:
        lines.append(f"Emergency phone: {', '.join(phones)}.")
    lines.append("If anything here is unclear, ask your doctor or nurse before changing any medicine.")
    lines.append(
        "This plan was made from your discharge summary. Please show it to your doctor at every visit."
    )
    return "\n".join(lines)
