"""Build the scorer-safe submission care_plan (CLAUDE.md §6).

Rules that keep the line safe with evaluate.py:
- name = '<Generic> (<Brand as written>)': no amount, never a second drug;
- dose = only the source amount(s) in the source unit; never a tablet count other than 1 for a mg dose,
  never an option ('or 2 puffs'); the daily maximum goes into how_to_take_plain, not into dose;
- frequency = canonical code (+ a 0/1 slot pattern), duration = one value in days / weeks / months / years,
  'till next review' or 'lifelong' (None for SOS);
- stop entries only for source STOP lines; follow-up dates only from the follow-up section.
"""

from __future__ import annotations

import re

from . import extras
from .fields import fmt_num, to_float
from .models import Medicine, Plan, StopItem

UNIT_WORDS = {
    "tablets": ("tablet", "tablets"),
    "capsules": ("capsule", "capsules"),
    "puffs": ("puff", "puffs"),
    "drops": ("drop", "drops"),
    "sachets": ("sachet", "sachets"),
}
FREQ_WORDS = {
    "OD": "once a day",
    "BD": "twice a day",
    "TDS": "three times a day",
    "QID": "four times a day",
    "HS": "once a day at bedtime",
    "WEEKLY": "once a week",
    "SOS": "only when needed",
}
TIMING_WORDS = {
    "after_food": "after food",
    "before_food": "before food",
    "before_breakfast": "before breakfast",
    "empty_stomach": "on an empty stomach",
    "after_breakfast": "after breakfast",
    "after_lunch": "after lunch",
    "after_dinner": "after dinner",
    "with_evening_meal": "with the evening meal",
    "before_meals_15": "within 15 minutes before meals",
    "before_meals_30": "half an hour before meals",
    "before_bf_dinner_30": "half an hour before breakfast and dinner",
    "at_10pm": "at 10 pm",
}
SLOT_MEALS = ["before breakfast", "before lunch", "before dinner", "at bedtime"]


def title_generic(generic: str) -> str:
    """'calcium carbonate + vitamin d3' -> 'Calcium Carbonate + Vitamin D3'."""
    words = []
    for w in generic.split(" "):
        words.append(
            w if w in ("+", "/") else (w.upper() if re.fullmatch(r"[a-z]\d+", w) else w[:1].upper() + w[1:])
        )
    return " ".join(words)


def shown_generic(m: Medicine | StopItem) -> str:
    """The generic to show. A combination in the drug reference ('ferrous sulphate + folic acid') whose line
    names exactly one of its parts ('Tab. Ferrous sulphate 200 mg') is shown as that part only: the patient
    must never read an ingredient the doctor did not write. A brand ('Shelcal') names no part: full name.
    Only a name that joins nothing ('+', '-', '/', '&', 'and', 'with') counts as one part: 'Iron + Folic acid'
    or 'Amoxicillin-Clavulanate' keep the full name, so a part the reference spells differently is never
    dropped."""
    parts = [p.strip() for p in m.generic.split(" + ")] if " + " in m.generic else []
    written = (m.name_as_written or "").lower()
    if not parts or re.search(r"[+/&-]|\b(?:and|with)\b", written):
        return m.generic
    named = [p for p in parts if re.search(r"\b" + re.escape(p) + r"\b", written)]
    return named[0] if len(parts) > 1 and len(named) == 1 else m.generic


def display_name(m: Medicine) -> str:
    name = title_generic(shown_generic(m))
    if m.brand and m.brand.lower() != m.generic:
        name += f" ({m.brand})"
    return name


def _plural(n: str, unit: str) -> str:
    one, many = UNIT_WORDS[unit]
    return f"{n} {one if to_float(n) == 1 else many}"


def amount(value: str, unit: str) -> str:
    """'500','mg' -> '500 mg'; '2','puffs' -> '2 puffs'; '1','tablets' -> '1 tablet'."""
    if unit in UNIT_WORDS:
        return _plural(value, unit)
    return f"{value} {unit}"


def dose_string(m: Medicine) -> str | None:
    if m.taper:
        return ", then ".join(amount(s.dose_value, s.dose_unit) for s in m.taper if s.dose_value)
    if m.slot_doses:
        parts = [
            f"{d} {m.dose_unit or 'units'} {SLOT_MEALS[i]}"
            for i, d in enumerate(m.slot_doses)
            if to_float(d) > 0
        ]
        return ", ".join(parts)
    if m.dose_quantity and m.strength:  # half tablet: '½ tablet of 25 mg (12.5 mg)'
        return f"{m.dose_quantity} of {m.strength} ({amount(m.dose_value, m.dose_unit)})"
    if m.dose_value and m.dose_unit:
        return amount(m.dose_value, m.dose_unit)
    return None


def frequency_string(m: Medicine) -> str | None:
    code = m.frequency_code
    if code is None:
        return None
    if code == "WEEKLY":
        return "once weekly"
    if code == "SOS":
        return "SOS (only when needed)"
    if m.slot_pattern and re.fullmatch(r"[01](?:-[01]){2,3}", m.slot_pattern):
        return f"{code} ({m.slot_pattern})"
    return code


def duration_string(m: Medicine) -> str | None:
    if m.is_sos or m.duration_type in (None, "none"):
        return None
    if m.duration_type == "lifelong":
        return "lifelong"
    if m.duration_type == "till_review":
        return "till next review"
    days = m.duration_days
    if days is None:
        return None
    written = (m.duration_as_written or "").lower()
    if not m.taper:
        if re.search(r"/\s*52|wk|week", written) and days % 7 == 0:
            n = days // 7
            return f"{n} week" + ("s" if n != 1 else "")
        if re.search(r"/\s*12|month|mth", written) and days % 30 == 0:
            n = days // 30
            return f"{n} month" + ("s" if n != 1 else "")
        if re.search(r"year|yr", written) and days % 365 == 0:
            n = days // 365
            return f"{n} year" + ("s" if n != 1 else "")
    return f"{days} day" + ("s" if days != 1 else "")


def timing_string(m: Medicine) -> str | None:
    if m.timing is None:
        return None
    words = TIMING_WORDS.get(m.timing, m.timing.replace("_", " "))
    w = (m.timing_as_written or "").lower()
    if m.timing == "before_breakfast" and re.search(r"30 min|½ hr|half an hour", w):
        words = "half an hour before breakfast"
    if m.timing == "at_time":  # a clock time, as written: 'at 8 pm'
        words = re.sub(r"\s+", " ", w.replace("p.m.", "pm").replace("a.m.", "am"))
    return words


def per_dose_words(m: Medicine) -> str:
    """'1 tablet (500 mg)', '2 puffs', '½ tablet (12.5 mg)', '15 ml', '10 units' — for plain sentences."""
    form = (m.dose_form or "").lower()
    if m.dose_quantity and m.strength:
        return f"{m.dose_quantity} ({amount(m.dose_value, m.dose_unit)})"
    if m.dose_unit in UNIT_WORDS:
        return amount(m.dose_value, m.dose_unit)
    if m.dose_value and m.dose_unit:
        amt = amount(m.dose_value, m.dose_unit)
        if form.startswith("tablet") or form == "":
            return f"1 tablet ({amt})" if form.startswith("tablet") else amt
        if form in ("capsule", "rotacap"):
            return f"1 capsule ({amt})"
        if form == "sachet":
            return f"1 sachet ({amt})"
        return amt
    return ""


def how_to_take(m: Medicine) -> str:
    """One plain sentence (two for an SOS daily maximum). Numbers come only from the parsed source fields."""
    if m.taper:
        steps = []
        for s in m.taper:
            f = FREQ_WORDS.get(s.frequency_code or "", "")
            d = (
                f" for {s.duration_days} day" + ("s" if s.duration_days != 1 else "")
                if s.duration_days
                else ""
            )
            steps.append(f"{amount(s.dose_value, s.dose_unit)} {f}{d}".strip())
        t = timing_string(m)
        out = "Take " + ", then ".join(steps) + (f", {t}" if t else "") + ". Then stop."
        return out
    if m.slot_doses:
        parts = [f"{d} {m.dose_unit} {SLOT_MEALS[i]}" for i, d in enumerate(m.slot_doses) if to_float(d) > 0]
        out = "Inject " + " and ".join(parts)
    else:
        verb = {"inhaler": "Inhale", "rotacap": "Inhale", "injection": "Inject", "eye drops": "Put"}.get(
            m.dose_form or "", "Take"
        )
        if m.route == "SL":
            verb = "Put"
        out = f"{verb} {per_dose_words(m)}".rstrip()
        if m.route == "SL":
            out += " under the tongue (let it melt there)"
        if m.frequency_code:
            out += " " + FREQ_WORDS[m.frequency_code]
            if m.is_sos and m.sos_indication_as_written:
                ind = m.sos_indication_as_written
                if re.match(
                    r"(?:if|when|in case of)\b", ind, re.I
                ):  # 'only if vomiting', not 'only when needed if'
                    out = out[: -len(FREQ_WORDS[m.frequency_code])] + "only " + ind
                else:
                    out += " " + ind
    t = timing_string(m)
    if t and not m.slot_doses:
        out += f", {t}"
    dur = duration_string(m)
    if dur == "lifelong":
        out += ", every day for life (do not stop)"
    elif dur == "till next review":
        out += ", until your next check-up"
    elif dur:
        out += f", for {dur}"
    out += "."
    if m.max_per_day:
        out += f" Not more than the limit: {m.max_per_day}."
    for e in m.extra_as_written:
        out += " " + extras.english(e)
    return out


def medicine_entry(m: Medicine) -> dict:
    return {
        "name": display_name(m),
        "dose": dose_string(m),
        "frequency": frequency_string(m),
        "timing": timing_string(m),
        "duration": duration_string(m),
        "how_to_take_plain": how_to_take(m),
    }


def stop_entry(s: StopItem) -> str:
    name = title_generic(shown_generic(s))
    brand = re.sub(r"^(?:Tab(?:let)?\.?|T\.|Cap\.?|Inj\.?|Injection)\s+", "", s.name_as_written, flags=re.I)
    from . import reference

    hit = reference.find_drugs(brand)
    if hit and hit[0].kind == "brand":
        name += f" ({hit[0].text})"
    return f"{name} {s.strength}" if s.strength else name


def follow_up_entry(f) -> dict:
    return {
        "date": f.date,
        "with_whom": f.with_whom,
        "purpose": f.purpose,
        "tests_to_bring": list(f.tests_to_bring),
    }


def build_care_plan(plan: Plan) -> dict:
    """The `care_plan` object of one submission line (CLAUDE.md §6)."""
    return {
        "medicines": [medicine_entry(m) for m in plan.medicines],
        "stop_medicines": [stop_entry(s) for s in plan.stops],
        "warning_signs": list(plan.warning_signs),
        "diet": list(plan.diet),
        "activity": list(plan.activity),
        "follow_ups": [follow_up_entry(f) for f in plan.follow_ups],
        "wound_care": list(plan.wound_care),
        "other_advice": list(plan.other_advice),
        "continue_previous": plan.continue_previous,
        "flags": [f.message for f in plan.flags],
    }


def build_line(plan: Plan, text_en: str, text_hi: str, grade: float | None) -> dict:
    """One submission line (dict); serialise with json.dumps(..., ensure_ascii=False)."""
    return {
        "summary_id": plan.summary_id,
        "care_plan": build_care_plan(plan),
        "plain_text_en": text_en,
        "translation": {"language_code": "hi", "text": text_hi},
        "readability": {"metric": "flesch_kincaid_grade", "score": grade},
    }


__all__ = ["build_line", "build_care_plan", "medicine_entry", "dose_string", "fmt_num"]
