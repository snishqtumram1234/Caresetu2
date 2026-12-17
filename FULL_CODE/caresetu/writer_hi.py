"""Hindi plan from the phrase bank (Latin drug names, Western digits, ISO dates).

Same content and order as the English plan (writer_en).  Every sentence comes from phrases_hi:
fixed templates for medicines / sections / visits, the advice translation memory, and diagnosis term rules.
A sentence the bank does not know is never dropped: it is kept in English inside a Hindi frame
(phrases_hi.FALLBACK) and reported by `fallbacks()` so the review screen can flag it.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date

from . import care_plan as cp
from . import dates, extras, plain_en, reference
from . import phrases_hi as P
from .fields import to_float
from .models import Medicine, Plan
from .writer_en import emergency_phones, hospital_name

# key(English) -> checked machine Hindi for the plan being written
_MACHINE: ContextVar[dict | None] = ContextVar("machine_hi", default=None)


def _known(k: str) -> str | None:
    """Hindi for a sentence key: the phrase bank, then reviewer-typed Hindi, then checked machine Hindi."""
    return P.ADVICE_HI.get(k) or P.LEARNED.get(k) or (_MACHINE.get() or {}).get(k)


def long_date_hi(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{P.DAYS[d.weekday()]}, {d.day} {P.MONTHS[d.month - 1]} {d.year}"


def _count(n: str, unit: str) -> str:
    return f"{n} {P.FORM_WORD[unit]}"


def amount_hi(value: str, unit: str) -> str:
    if unit in P.FORM_WORD:
        return _count(value, unit)
    return f"{value} {unit}"


def dose_hi(m: Medicine) -> str | None:
    """Same numbers and units as care_plan.dose_string, Hindi words around them."""
    if m.taper:
        return f", {P.THEN} ".join(amount_hi(s.dose_value, s.dose_unit) for s in m.taper if s.dose_value)
    if m.slot_doses:
        return ", ".join(
            f"{P.SLOT_MEALS[i]} {d} {m.dose_unit or 'units'}"
            for i, d in enumerate(m.slot_doses)
            if to_float(d) > 0
        )
    if m.dose_quantity and m.strength:
        return f"{m.strength} वाली ½ गोली ({amount_hi(m.dose_value, m.dose_unit)})"
    if m.dose_value and m.dose_unit:
        return amount_hi(m.dose_value, m.dose_unit)
    return None


def per_dose_hi(m: Medicine) -> str:
    form = (m.dose_form or "").lower()
    if m.dose_quantity and m.strength:
        return f"½ गोली ({amount_hi(m.dose_value, m.dose_unit)})"
    if m.dose_unit in P.FORM_WORD:
        return amount_hi(m.dose_value, m.dose_unit)
    if m.dose_value and m.dose_unit:
        amt = amount_hi(m.dose_value, m.dose_unit)
        if form.startswith("tablet"):
            return f"1 गोली ({amt})"
        if form in ("capsule", "rotacap"):
            return f"1 कैप्सूल ({amt})"
        if form == "sachet":
            return f"1 पाउच (sachet) ({amt})"
        return amt
    return ""


def timing_hi(m: Medicine) -> str | None:
    if m.timing is None:
        return None
    w = (m.timing_as_written or "").lower()
    if m.timing == "at_time":
        return clock_hi(w)
    if m.timing == "before_breakfast" and re.search(r"30 min|½ hr|half an hour", w):
        return P.HALF_HOUR_BEFORE_BREAKFAST
    return P.TIMING.get(m.timing)


def clock_hi(w: str) -> str:
    """'at 8 pm' -> 'रात 8 बजे', 'at 7:30 am' -> 'सुबह 7:30 बजे' (the numbers as written)."""
    m = re.search(r"(\d{1,2})(?:[:.](\d{2}))?\s*([ap])", w)
    if not m:
        return w
    h, mins, ap = int(m.group(1)), m.group(2), m.group(3)
    if ap == "a":
        part = "रात" if h == 12 or h < 4 else "सुबह"
    else:
        part = "दोपहर" if h == 12 or h < 4 else "शाम" if h < 8 else "रात"
    return f"{part} {m.group(1)}{':' + mins if mins else ''} बजे"


def duration_hi(m: Medicine) -> str | None:
    d = cp.duration_string(m)
    if d is None:
        return None
    if d == "lifelong":
        return P.DUR_LIFELONG
    if d == "till next review":
        return P.DUR_REVIEW
    n, unit = d.split(" ", 1)
    if unit.startswith("week"):
        return P.DUR_WEEKS.format(n=n)
    if unit.startswith("month"):
        return P.DUR_MONTHS.format(n=n)
    if unit.startswith("year"):
        return P.DUR_YEARS.format(n=n)
    return P.DUR_DAYS.format(n=n)


def sos_hi(ind: str | None, missing: list) -> str:
    """When to take an SOS medicine. A reason with no known Hindi stays in English and is reported, never
    dropped."""
    if not ind:
        return P.FREQ["SOS"]
    k = ind.lower().strip()
    k2 = re.sub(r"^(?:if|when|in case of)\s+", "for ", k)  # 'if vomiting' -> 'for vomiting'
    hi = P.SOS_FOR.get(k) or P.SOS_FOR.get(k2)
    if hi:
        return f"सिर्फ़ {hi}"
    hi = _known(P.key(ind))
    if hi:
        return f"सिर्फ़ {hi.rstrip('।.')}"
    missing.append(ind)
    return f"{P.FREQ['SOS']} ({P.FALLBACK}: {ind})"


def how_hi(m: Medicine, missing: list | None = None) -> str:
    missing = missing if missing is not None else []
    if m.taper:
        steps = []
        for s in m.taper:
            f = P.FREQ.get(s.frequency_code or "", "")
            d = f" {s.duration_days} दिन तक" if s.duration_days else ""
            steps.append(f"{amount_hi(s.dose_value, s.dose_unit)} {f}{d}".strip())
        t = timing_hi(m)
        return (
            (f"{t}: " if t else "")
            + f"पहले {steps[0]}"
            + "".join(f", {P.THEN} {x}" for x in steps[1:])
            + f"; {P.THEN_STOP}"
        )
    when = []
    if m.slot_doses:
        what = ", ".join(
            f"{P.SLOT_MEALS[i]} {d} {m.dose_unit}" for i, d in enumerate(m.slot_doses) if to_float(d) > 0
        )
        verb = P.VERB["injection"]
    else:
        what = per_dose_hi(m)
        verb = P.SL_VERB if m.route == "SL" else P.VERB.get(m.dose_form or "", P.TAKE)
        if m.frequency_code:
            if m.is_sos:
                when.append(sos_hi(m.sos_indication_as_written, missing))
            else:
                when.append(P.FREQ[m.frequency_code])
    t = timing_hi(m)
    if t and not m.slot_doses:
        when.append(t)
    out = (", ".join(when) + ": " if when else "") + f"{what} {verb}".strip()
    dur = duration_hi(m)
    if dur:
        out += f"; {dur}"
    return out + "।"


def max_hi(as_written: str) -> str:
    s = as_written.strip().strip("()")
    mm = re.search(
        r"(?:max(?:imum)?|not more than|up to)\s*(\d+)\s*([a-z]+)\s*(?:/|per|in|a)\s*(?:a\s+|one\s+)?"
        r"(?:day|24 ?h(?:ours|rs)?)\b",
        s,
        re.I,
    )
    if mm:
        n, unit = mm.group(1), mm.group(2).lower()
        if unit.startswith("dose"):
            return P.MAX_DOSES.format(n=n)
        word = {
            "puff": "puffs",
            "puffs": "puffs",
            "tablet": "गोली",
            "tablets": "गोली",
            "tab": "गोली",
            "tabs": "गोली",
        }.get(unit, unit)
        return P.MAX_UNITS.format(n=n, unit=word)
    return P.MAX_OTHER.format(s=s)


def extra_hi(extra: str, missing: list) -> str:
    t = extras.translate(extra)
    if t:
        return t[1]
    plain = extras.english(extra)
    missing.append(plain)
    return f"{P.FALLBACK}: {plain}"


def medicine_block_hi(i: int, m: Medicine, missing: list | None = None) -> list[str]:
    head = f"{i}. {cp.display_name(m)}"
    dose = dose_hi(m)
    if dose:
        head += f" {dose}"
    miss = missing if missing is not None else []
    out = [head, f"   - {how_hi(m, miss)}"]
    if m.max_per_day:
        mx = max_hi(m.max_per_day)
        if mx == P.MAX_OTHER.format(s=m.max_per_day.strip().strip("()")):  # limit kept in English: report it
            miss.append(m.max_per_day.strip().strip("()"))
        out.append(f"   - {mx}")
    out += [f"   - {extra_hi(e, missing if missing is not None else [])}" for e in m.extra_as_written]
    if m.taper_unclear:
        out.append(f"   - {P.TAPER_UNCLEAR}")
    d = reference.drug(m.generic)
    if d and d.purpose:
        hi = P.PURPOSES.get(d.purpose.lower().rstrip("."))
        if hi:
            out.append(f"   - {P.PURPOSE}: {hi}।")
    return out


def advice_hi(line: str, missing: list) -> str:
    plain = plain_en.simplify(line, extra=False)
    hi = _known(P.key(plain))
    if hi:
        return hi + "।"
    missing.append(plain)
    return f"{P.FALLBACK}: {plain}."


def diag_text(d: str) -> str:
    """A diagnosis line as the Hindi writer sees it (list number removed, dates as ISO)."""
    d = re.sub(r"^\s*\d+[.)]\s*", "", d).strip()
    for start, end, _w, iso in sorted(dates.find_dates(d), reverse=True):
        d = d[:start] + iso + d[end:]
    return d


def diagnosis_hi(d: str, missing: list) -> str:
    d = diag_text(d)
    out = plain_en.apply_rules(d, P.DIAG_COMPILED)
    if out == d and P.LEARNED.get(P.key(d)):  # reviewer-typed only: no machine Hindi for diagnoses
        return P.LEARNED[P.key(d)].rstrip("।.") + "।"
    if out == d:
        missing.append(d)
        return f"{P.FALLBACK}: {d}."
    return out.rstrip(".") + "।"


def continue_hi(as_written: str) -> str:
    m = re.search(r"for (.+?) as before", as_written, re.I)
    if not m:
        return P.CONTINUE_GENERIC
    parts = [x.strip().lower() for x in re.split(r"\s+and\s+|,", m.group(1)) if x.strip()]
    hi = [P.CONDITIONS.get(x) for x in parts]
    if not all(hi):
        return P.CONTINUE_GENERIC + f" ({m.group(1)})"
    return P.CONTINUE.format(what=" और ".join(hi))


def stop_hi(s, take_generics: set[str], missing: list | None = None) -> list[str]:
    name = cp.stop_entry(s)
    if s.generic in take_generics and s.strength:
        base = name[: -len(s.strength)].strip() if name.endswith(s.strength) else name
        # the old strength goes before the name, so it never falls in the dose window after the name
        line = P.STOP_OLD_DOSE.format(name=base, strength=s.strength)
    else:
        line = P.STOP_LINE.format(name=name)
    out = [f"- {line}"]
    if s.reason:
        sw = re.match(
            r"(?:switched|changed) (?:over )?to\s+(.+?)\.?$|replaced (?:by|with)\s+(.+?)\.?$",
            s.reason.strip(),
            re.I,
        )
        r = (
            P.STOP_REASONS.get(s.reason.lower().strip())
            or (P.SWITCHED.format(new=sw.group(1) or sw.group(2)) if sw else None)
            or _known(P.key(s.reason))
        )
        if r:
            out.append(f"  {P.REASON}: {r.rstrip('।.')}।")
        else:
            if missing is not None:
                missing.append(s.reason)
            out.append(f"  {P.REASON} ({P.FALLBACK}): {s.reason}.")
    return out


def do_not_hi(s) -> str:
    return "- " + P.DO_NOT_TAKE.format(name=cp.stop_entry(s))


def follow_up_hi(f, missing: list | None = None) -> str:
    where_en = plain_en.simplify(f.with_whom, extra=False) if f.with_whom else ""
    where = P.PLACES.get(where_en.lower(), where_en or "अस्पताल")
    text = f"- {f.date} ({long_date_hi(f.date)}): {where}।"
    if f.purpose:
        pe = plain_en.simplify(f.purpose, extra=False)
        hi = P.PURPOSES_FU.get(pe.lower()) or _known(P.key(pe))
        if not hi and missing is not None:
            missing.append(pe)
        text += " " + (hi.rstrip("।.") if hi else pe) + "।"
    if f.tests_to_bring:
        reports, things = [], []
        for t in f.tests_to_bring:
            t = t.strip()
            if re.search(
                r"\bfilms?\b|\bplates?\b", t, re.I
            ):  # X-ray films are brought, they are not a report
                things.append(re.sub(r"\bfilms?\b", "फ़िल्में", t, flags=re.I))
                continue
            fresh = re.match(r"(?:fresh|new|latest|recent)\s+", t, re.I)
            t = t[fresh.end() :] if fresh else t
            t = re.sub(r"\s+reports?$", "", t, flags=re.I)  # 'की रिपोर्ट' follows
            name = P.TESTS.get(t.lower(), t)
            reports.append(("नई " if fresh else "") + name)
        parts = [", ".join(reports) + f" {P.REPORTS}"] if reports else []
        text += f" {P.BRING}: " + ", ".join(parts + things) + "।"
    return gloss_hi(text)


def gloss_hi(line: str) -> str:
    """Hindi meaning in brackets after the first use of each GLOSS_HI term (OPD, HbA1c, ...) in the line."""
    for term, hi in P.GLOSS_HI.items():
        m = re.search(r"(?<![\w/])" + re.escape(term) + r"(?![\w/])", line)
        if m and not re.match(r" ?\(", line[m.end() :]):
            line = line[: m.end()] + f" ({hi})" + line[m.end() :]
    return line


def legend_hi(text: str) -> list[str]:
    """The short-words list for the Hindi plan: units and medicine forms used in the text."""
    rows = [(a, P.SHORT_WORDS.get(a)) for a, _ in plain_en.short_words(text)]
    if not any(hi for _, hi in rows):
        return []
    return ["", P.SHORT_WORDS_TITLE] + [f"- {a}: {hi}" for a, hi in rows if hi]


def _section(title: str, items: list[str], missing: list) -> list[str]:
    if not items:
        return []
    return ["", title] + [f"- {advice_hi(x, missing)}" for x in items]


@contextmanager
def machine_context(plan: Plan):
    """Make the plan's checked machine Hindi visible to the writers (the text and the fridge sheet)."""
    token = _MACHINE.set({P.key(k): v for k, v in plan.machine_hi.items()})
    try:
        yield
    finally:
        _MACHINE.reset(token)


def build(plan: Plan) -> tuple[str, list[str]]:
    """-> (Hindi text, sentences the bank did not know)."""
    with machine_context(plan):
        return _build(plan)


def _build(plan: Plan) -> tuple[str, list[str]]:
    missing: list[str] = []
    hosp_en = hospital_name(plan)
    hosp = P.HOSPITALS.get(hosp_en)
    lines = [f"{P.TITLE} - {hosp or hosp_en}"]
    who = []
    if plan.patient_name:
        who.append(f"{P.NAME}: {plan.patient_name}")
    if plan.age:
        who.append(f"{P.AGE}: {plan.age} {P.YEARS}" if plan.age.isdigit() else f"{P.AGE}: {plan.age}")
    if who:
        lines.append("    ".join(who))
    if plan.dod:
        lines.append(f"{P.WENT_HOME}: {plan.dod} ({long_date_hi(plan.dod)})")

    diag = plan.diagnosis or []
    if isinstance(diag, str):
        diag = [diag]
    if diag or plan.department:
        lines += ["", P.WHY]
        if plan.department:
            dept = P.DEPARTMENTS.get(plan.department.lower(), plan.department)
            lines.append(P.TREATED_BY.format(dept=dept))
        lines += [f"- {diagnosis_hi(d, missing)}" for d in diag if d.strip()]

    lines += ["", P.MEDICINES]
    if plan.medicines:
        for i, m in enumerate(plan.medicines, 1):
            lines += medicine_block_hi(i, m, missing)
    else:
        lines.append(P.NO_MEDICINES)
    if plan.continue_previous:
        lines.append("- " + continue_hi(plan.continue_previous))

    if plan.stops or plan.do_not_take:
        take = {m.generic for m in plan.medicines}
        lines += ["", P.STOP]
        for s in plan.stops:
            lines += stop_hi(s, take, missing)
        lines += [do_not_hi(s) for s in plan.do_not_take]

    lines += _section(P.WARNING, plan.warning_signs, missing)
    lines += _section(P.DIET, plan.diet, missing)
    lines += _section(P.ACTIVITY, plan.activity, missing)
    lines += _section(P.WOUND, plan.wound_care, missing)
    lines += _section(P.OTHER, plan.other_advice, missing)

    if plan.follow_ups or plan.follow_up_notes:
        lines += ["", P.VISITS]
        lines += [follow_up_hi(f, missing) for f in plan.follow_ups]
        lines += [f"- {advice_hi(x, missing)}" for x in plan.follow_up_notes]  # no date given: as written

    lines += legend_hi("\n".join(lines))
    lines += [""]
    if hosp or hosp_en != "the hospital":
        lines.append(P.EMERGENCY.format(hosp=hosp or hosp_en))
    else:
        lines.append(P.EMERGENCY_GENERIC)
    phones = emergency_phones(plan)
    if phones:
        lines.append(f"इमरजेंसी फ़ोन: {', '.join(phones)}।")
    lines.append(P.UNCLEAR)
    lines.append(P.SHOW)
    return "\n".join(lines), missing


def write_hi(plan: Plan) -> str:
    return build(plan)[0]


def fallbacks(plan: Plan) -> list[str]:
    """Sentences kept in English inside a Hindi frame (shown for clinician / translator review)."""
    return build(plan)[1]
