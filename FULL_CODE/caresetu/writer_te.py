"""Telugu plan from the Telugu phrase bank: DRAFT, behind the CARESETU_TELUGU switch (app/views.telugu_on).

Same content and order as the Hindi plan (writer_hi), with Latin drug names, Western digits and ISO dates.
Nothing here is used by the scored submission. There is no machine translation for Telugu: a sentence the
bank does not know is never dropped and never guessed. It stays in English inside a Telugu frame
(phrases_te.FALLBACK) and is returned in `missing` so the review screen can flag it.
"""

from __future__ import annotations

import re
from datetime import date

from . import care_plan as cp
from . import extras, plain_en, reference
from . import phrases_te as P
from .fields import to_float
from .models import Medicine, Plan
from .writer_en import emergency_phones, hospital_name
from .writer_hi import diag_text  # list number removed, dates as ISO: the same for every language

_EXTRA_RULES = [
    (rx, en) for (rx, _en, _hi), (_p, en, _h) in zip(extras._COMPILED, extras.EXTRA_RULES, strict=True)
]


def _end(s: str) -> str:
    return s.rstrip("।. ") + "."


def long_date_te(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{P.DAYS[d.weekday()]}, {d.day} {P.MONTHS[d.month - 1]} {d.year}"


def amount_te(value: str, unit: str) -> str:
    if unit in P.FORM_WORD:
        word = P.FORM_WORD[unit] if value.strip() == "1" else P.FORM_WORD_PLURAL[unit]
        return f"{value} {word}"
    return f"{value} {unit}"


def dose_te(m: Medicine) -> str | None:
    """Same numbers and units as care_plan.dose_string, Telugu words around them."""
    if m.taper:
        return f", {P.THEN} ".join(amount_te(s.dose_value, s.dose_unit) for s in m.taper if s.dose_value)
    if m.slot_doses:
        return ", ".join(
            f"{P.SLOT_MEALS[i]} {d} {m.dose_unit or 'units'}"
            for i, d in enumerate(m.slot_doses)
            if to_float(d) > 0
        )
    if m.dose_quantity and m.strength:
        return f"{P.HALF_OF.format(strength=m.strength)} ({amount_te(m.dose_value, m.dose_unit)})"
    if m.dose_value and m.dose_unit:
        return amount_te(m.dose_value, m.dose_unit)
    return None


def per_dose_te(m: Medicine) -> str:
    form = (m.dose_form or "").lower()
    if m.dose_quantity and m.strength:
        return f"{P.HALF_TABLET} ({amount_te(m.dose_value, m.dose_unit)})"
    if m.dose_unit in P.FORM_WORD:
        return amount_te(m.dose_value, m.dose_unit)
    if m.dose_value and m.dose_unit:
        amt = amount_te(m.dose_value, m.dose_unit)
        if form.startswith("tablet"):
            return f"{P.ONE_OF['tablet']} ({amt})"
        if form in ("capsule", "rotacap"):
            return f"{P.ONE_OF['capsule']} ({amt})"
        if form == "sachet":
            return f"{P.ONE_OF['sachet']} ({amt})"
        return amt
    return ""


def clock_te(w: str) -> str:
    """'at 8 pm' -> 'రాత్రి 8 గంటలకు', 'at 7:30 am' -> 'ఉదయం 7:30 గంటలకు' (the numbers as written)."""
    m = re.search(r"(\d{1,2})(?:[:.](\d{2}))?\s*([ap])", w)
    if not m:
        return w
    h, mins, ap = int(m.group(1)), m.group(2), m.group(3)
    if ap == "a":
        part = P.CLOCK["night"] if h == 12 or h < 4 else P.CLOCK["am"]
    else:
        part = P.CLOCK["noon"] if h == 12 or h < 4 else P.CLOCK["evening"] if h < 8 else P.CLOCK["night"]
    return P.CLOCK["at"].format(part=part, time=m.group(1) + (":" + mins if mins else ""))


def timing_te(m: Medicine) -> str | None:
    if m.timing is None:
        return None
    w = (m.timing_as_written or "").lower()
    if m.timing == "at_time":
        return clock_te(w)
    if m.timing == "before_breakfast" and re.search(r"30 min|½ hr|half an hour", w):
        return P.HALF_HOUR_BEFORE_BREAKFAST
    return P.TIMING.get(m.timing)


def duration_te(m: Medicine) -> str | None:
    d = cp.duration_string(m)
    if d is None:
        return None
    if d == "lifelong":
        return P.DUR_LIFELONG
    if d == "till next review":
        return P.DUR_REVIEW
    n, unit = d.split(" ", 1)
    kind = next((k for k in ("week", "month", "year") if unit.startswith(k)), "day")
    if n == "1":
        return P.DUR_ONE[kind + "s"]
    return {"week": P.DUR_WEEKS, "month": P.DUR_MONTHS, "year": P.DUR_YEARS, "day": P.DUR_DAYS}[kind].format(
        n=n
    )


def _only(te: str) -> str:
    return te if te.endswith(P.ONLY) else f"{te} {P.ONLY}"


def sos_te(ind: str | None, missing: list) -> str:
    """When to take an SOS medicine. A reason with no known Telugu stays in English and is reported."""
    if not ind:
        return P.FREQ["SOS"]
    k = ind.lower().strip()
    k2 = re.sub(r"^(?:if|when|in case of)\s+", "for ", k)
    te = P.SOS_FOR.get(k) or P.SOS_FOR.get(k2)
    if te:
        return _only(te)
    missing.append(ind)
    return f"{P.FREQ['SOS']} ({P.FALLBACK}: {ind})"


def how_te(m: Medicine, missing: list | None = None) -> str:
    missing = missing if missing is not None else []
    if m.taper:
        steps = []
        for s in m.taper:
            f = P.FREQ.get(s.frequency_code or "", "")
            d = ""
            if s.duration_days:
                d = " " + (P.FOR_DAY_ONE if s.duration_days == 1 else P.FOR_DAYS.format(n=s.duration_days))
            steps.append(f"{amount_te(s.dose_value, s.dose_unit)} {f}{d}".strip())
        t = timing_te(m)
        return (
            (f"{t}: " if t else "")
            + f"{P.FIRST} {steps[0]}"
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
        what = per_dose_te(m)
        verb = P.SL_VERB if m.route == "SL" else P.VERB.get(m.dose_form or "", P.TAKE)
        if m.frequency_code:
            when.append(
                sos_te(m.sos_indication_as_written, missing) if m.is_sos else P.FREQ[m.frequency_code]
            )
    t = timing_te(m)
    if t and not m.slot_doses:
        when.append(t)
    out = (", ".join(when) + ": " if when else "") + f"{what} {verb}".strip()
    dur = duration_te(m)
    if dur:
        out += f"; {dur}"
    return _end(out)


def max_te(as_written: str) -> str:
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
        return P.MAX_UNITS.format(n=n, unit=P.MAX_UNIT_WORDS.get(unit, unit))
    return P.MAX_OTHER.format(s=s)


def extra_te(extra: str, missing: list) -> str:
    for rx, en in _EXTRA_RULES:
        m = rx.fullmatch(extra)
        if m:
            g = [x for x in m.groups() if x]
            return P.EXTRAS[en].format(**dict(zip("ab", g, strict=False)))
    plain = extras.english(extra)
    missing.append(plain)
    return f"{P.FALLBACK}: {plain}"


def medicine_block_te(i: int, m: Medicine, missing: list | None = None) -> list[str]:
    miss = missing if missing is not None else []
    head = f"{i}. {cp.display_name(m)}"
    dose = dose_te(m)
    if dose:
        head += f" {dose}"
    out = [head, f"   - {how_te(m, miss)}"]
    if m.max_per_day:
        mx = max_te(m.max_per_day)
        if mx == P.MAX_OTHER.format(s=m.max_per_day.strip().strip("()")):  # limit kept in English: report it
            miss.append(m.max_per_day.strip().strip("()"))
        out.append(f"   - {mx}")
    out += [f"   - {extra_te(e, miss)}" for e in m.extra_as_written]
    if m.taper_unclear:
        out.append(f"   - {P.TAPER_UNCLEAR}")
    d = reference.drug(m.generic)
    if d and d.purpose:
        te = P.PURPOSES.get(d.purpose.lower().rstrip("."))
        if te:
            out.append(f"   - {P.PURPOSE}: {_end(te)}")
    return out


def advice_te(line: str, missing: list) -> str:
    plain = plain_en.simplify(line, extra=False)
    te = P.ADVICE_TE.get(P.key(plain))
    if te:
        return _end(te)
    missing.append(plain)
    return f"{P.FALLBACK}: {plain}."


def diagnosis_te(d: str, missing: list) -> str:
    d = diag_text(d)
    out = plain_en.apply_rules(d, P.DIAG_COMPILED)
    if out == d:
        missing.append(d)
        return f"{P.FALLBACK}: {d}."
    return _end(out)


def continue_te(as_written: str) -> str:
    m = re.search(r"for (.+?) as before", as_written, re.I)
    if not m:
        return P.CONTINUE_GENERIC
    parts = [x.strip().lower() for x in re.split(r"\s+and\s+|,", m.group(1)) if x.strip()]
    te = [P.CONDITIONS.get(x) for x in parts]
    if not all(te):
        return P.CONTINUE_GENERIC + f" ({m.group(1)})"
    return P.CONTINUE.format(what=P.AND.join(te))


def stop_te(s, take_generics: set[str], missing: list | None = None) -> list[str]:
    name = cp.stop_entry(s)
    if s.generic in take_generics and s.strength:
        base = name[: -len(s.strength)].strip() if name.endswith(s.strength) else name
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
        r = P.STOP_REASONS.get(s.reason.lower().strip()) or (
            P.SWITCHED.format(new=sw.group(1) or sw.group(2)) if sw else None
        )
        if r:
            out.append(f"  {P.REASON}: {_end(r)}")
        else:
            if missing is not None:
                missing.append(s.reason)
            out.append(f"  {P.REASON} ({P.FALLBACK}): {s.reason}.")
    return out


def do_not_te(s) -> str:
    return "- " + P.DO_NOT_TAKE.format(name=cp.stop_entry(s))


def follow_up_te(f, missing: list | None = None) -> str:
    where_en = plain_en.simplify(f.with_whom, extra=False) if f.with_whom else ""
    where = P.PLACES.get(where_en.lower(), where_en or P.HOSPITAL)
    text = f"- {f.date} ({long_date_te(f.date)}): {_end(where)}"
    if f.purpose:
        pe = plain_en.simplify(f.purpose, extra=False)
        te = P.PURPOSES_FU.get(pe.lower())
        if not te and missing is not None:
            missing.append(pe)
        text += " " + _end(te or pe)
    if f.tests_to_bring:
        reports, things = [], []
        for t in f.tests_to_bring:
            t = t.strip()
            if re.search(
                r"\bfilms?\b|\bplates?\b", t, re.I
            ):  # X-ray films are brought, they are not a report
                things.append(re.sub(r"\bfilms?\b", P.FILMS, t, flags=re.I))
                continue
            fresh = re.match(r"(?:fresh|new|latest|recent)\s+", t, re.I)
            t = t[fresh.end() :] if fresh else t
            t = re.sub(r"\s+reports?$", "", t, flags=re.I)
            name = P.TESTS.get(t.lower(), t)
            reports.append((f"{P.NEW} " if fresh else "") + name)
        parts = [", ".join(reports) + f" {P.REPORTS}"] if reports else []
        text += f" {P.BRING}: " + _end(", ".join(parts + things))
    return gloss_te(text)


def gloss_te(line: str) -> str:
    """Telugu meaning in brackets after the first use of each GLOSS_TE term (OPD, HbA1c) in the line."""
    for term, te in P.GLOSS_TE.items():
        m = re.search(r"(?<![\w/])" + re.escape(term) + r"(?![\w/])", line)
        if m and not re.match(r" ?\(", line[m.end() :]):
            line = line[: m.end()] + f" ({te})" + line[m.end() :]
    return line


def legend_te(text: str) -> list[str]:
    rows = [(a, P.SHORT_WORDS.get(a)) for a, _ in plain_en.short_words(text)]
    if not any(te for _, te in rows):
        return []
    return ["", P.SHORT_WORDS_TITLE] + [f"- {a}: {te}" for a, te in rows if te]


# ------------------------------------------------------------------------------------------- sheet notes


def taper_steps_te(m: Medicine) -> str | None:
    if not m.taper:
        return None
    show_f = len({s.frequency_code for s in m.taper}) > 1
    parts = []
    for s in m.taper:
        p = amount_te(s.dose_value, s.dose_unit)
        if show_f and s.frequency_code:
            p += " " + P.FREQ.get(s.frequency_code, "")
        if s.duration_days:
            p += " " + (P.FOR_DAY_ONE if s.duration_days == 1 else P.FOR_DAYS.format(n=s.duration_days))
        parts.append(p.strip())
    end = P.TAPER_THEN_STOP if m.taper_ends_stop else ""
    return P.TAPER_HOW.format(steps=" → ".join(parts) + end)


def strength_te(label: str | None) -> str | None:
    if not label:
        return None
    for en, te in P.STRENGTH_WORDS.items():
        label = re.sub(rf"\b{en}\b", te, label, flags=re.I)
    return P.STRENGTH_NOTE.format(s=label)


def pending_te(name: str) -> str:
    return P.PENDING.format(test=P.TESTS.get(name.lower().strip()) or name)


# ------------------------------------------------------------------------------------------------- plan


def _section(title: str, items: list[str], missing: list) -> list[str]:
    if not items:
        return []
    return ["", title] + [f"- {advice_te(x, missing)}" for x in items]


def build(plan: Plan) -> tuple[str, list[str]]:
    """-> (Telugu text, sentences the bank did not know: kept in English and flagged)."""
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
        lines.append(f"{P.WENT_HOME}: {plan.dod} ({long_date_te(plan.dod)})")

    diag = plan.diagnosis or []
    if isinstance(diag, str):
        diag = [diag]
    if diag or plan.department:
        lines += ["", P.WHY]
        if plan.department:
            lines.append(
                P.TREATED_BY.format(dept=P.DEPARTMENTS.get(plan.department.lower(), plan.department))
            )
        lines += [f"- {diagnosis_te(d, missing)}" for d in diag if d.strip()]

    lines += ["", P.MEDICINES]
    if plan.medicines:
        for i, m in enumerate(plan.medicines, 1):
            lines += medicine_block_te(i, m, missing)
    else:
        lines.append(P.NO_MEDICINES)
    if plan.continue_previous:
        lines.append("- " + continue_te(plan.continue_previous))

    if plan.stops or plan.do_not_take:
        take = {m.generic for m in plan.medicines}
        lines += ["", P.STOP]
        for s in plan.stops:
            lines += stop_te(s, take, missing)
        lines += [do_not_te(s) for s in plan.do_not_take]

    lines += _section(P.WARNING, plan.warning_signs, missing)
    lines += _section(P.DIET, plan.diet, missing)
    lines += _section(P.ACTIVITY, plan.activity, missing)
    lines += _section(P.WOUND, plan.wound_care, missing)
    lines += _section(P.OTHER, plan.other_advice, missing)

    if plan.follow_ups or plan.follow_up_notes:
        lines += ["", P.VISITS]
        lines += [follow_up_te(f, missing) for f in plan.follow_ups]
        lines += [f"- {advice_te(x, missing)}" for x in plan.follow_up_notes]

    lines += legend_te("\n".join(lines))
    lines += [""]
    if hosp or hosp_en != "the hospital":
        lines.append(P.EMERGENCY.format(hosp=hosp or hosp_en))
    else:
        lines.append(P.EMERGENCY_GENERIC)
    phones = emergency_phones(plan)
    if phones:
        lines.append(P.EMERGENCY_PHONE.format(phones=", ".join(phones)))
    lines.append(P.UNCLEAR)
    lines.append(P.SHOW)
    return "\n".join(lines), missing


def write_te(plan: Plan) -> str:
    return build(plan)[0]


def fallbacks(plan: Plan) -> list[str]:
    return build(plan)[1]
