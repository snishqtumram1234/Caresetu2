"""Extra fridge-sheet lines that the scored submission fields cannot carry safely.

- taper_steps: 'How to step down: 40 mg for 5 days -> 30 mg for 3 days -> ... -> then stop'.
- strength_label: the product strength exactly as written on the medicine line ('6/200 mcg', '0.5%',
  'Iron 60 mg + Folic acid 500 mcg', 'Budamate 200'). Never taken from the drug reference: if the line
  does not write it, nothing is shown.
- pending_results: tests the summary marks as not ready at discharge ('HPE: awaited'). Stated as a fact only;
  no instruction is added (the clinician decides what to tell the patient; see the pending_result flag).

Every number printed here is copied from the source line.
"""

from __future__ import annotations

import re

from . import care_plan as cp
from . import phrases_hi as P
from . import plain_en
from .models import Medicine
from .writer_hi import amount_hi

# ------------------------------------------------------------------------------------------------ taper


def _same_freq(m: Medicine) -> bool:
    return len({s.frequency_code for s in m.taper or []}) <= 1


def taper_steps_en(m: Medicine) -> str | None:
    if not m.taper:
        return None
    show_f = not _same_freq(m)
    parts = []
    for s in m.taper:
        p = cp.amount(s.dose_value, s.dose_unit)
        if show_f and s.frequency_code:
            p += " " + cp.FREQ_WORDS.get(s.frequency_code, "")
        if s.duration_days:
            p += f" for {s.duration_days} day" + ("s" if s.duration_days != 1 else "")
        parts.append(p.strip())
    end = " → then stop" if m.taper_ends_stop else ""
    return "How to step down: " + " → ".join(parts) + end + "."


def taper_steps_hi(m: Medicine) -> str | None:
    if not m.taper:
        return None
    show_f = not _same_freq(m)
    parts = []
    for s in m.taper:
        p = amount_hi(s.dose_value, s.dose_unit)
        if show_f and s.frequency_code:
            p += " " + P.FREQ.get(s.frequency_code, "")
        if s.duration_days:
            p += f" {s.duration_days} दिन"
        parts.append(p.strip())
    end = " → फिर बंद करें" if m.taper_ends_stop else ""
    return "खुराक ऐसे घटाएँ: " + " → ".join(parts) + end + "।"


# --------------------------------------------------------------------------------------------- strength

_UNIT = r"(?:mcg|mg|g|IU|%)"
_COMBO_RE = re.compile(
    r"\(([A-Za-z][A-Za-z .]*\d+(?:\.\d+)?\s*(?:mcg|mg)\s*\+\s*[A-Za-z][A-Za-z .]*\d+(?:\.\d+)?"
    r"\s*(?:mcg|mg))\)"
)
_BRACKET_RE = re.compile(r"\((\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?\s*" + _UNIT + r")\)")
_PERCENT_RE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?\s*%)")
_HI_WORDS = {"iron": "आयरन", "folic acid": "फोलिक एसिड"}


def _numbers(s: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?", s)


def strength_label(m: Medicine) -> str | None:
    """Product strength as written on the source line, or None (also None when the dose already shows it)."""
    src = m.source_line
    label = None
    for rx in (_COMBO_RE, _BRACKET_RE, _PERCENT_RE):
        mm = rx.search(src)
        if mm:
            label = re.sub(r"\s+", " ", mm.group(1)).strip()
            break
    if label is None and m.dose_unit == "puffs":
        if m.strength and all(n in _numbers(src) for n in _numbers(m.strength)):
            label = m.strength
        elif m.brand:
            mm = re.search(rf"\b{re.escape(m.brand)}\s+(\d+(?:\.\d+)?)\b(?!\s*(?:puffs?|mcg|mg))", src, re.I)
            if mm:
                label = f"{m.brand} {mm.group(1)}"
    if label is None:
        return None
    if label.replace(" ", "") in cp.dose_string(m).replace(" ", ""):
        return None
    return label


def strength_en(m: Medicine) -> str | None:
    lab = strength_label(m)
    return f"Strength on the pack: {lab}" if lab else None


def strength_hi(m: Medicine) -> str | None:
    lab = strength_label(m)
    if not lab:
        return None
    for en, hi in _HI_WORDS.items():
        lab = re.sub(rf"\b{en}\b", hi, lab, flags=re.I)
    return f"पैक पर दवा की ताकत: {lab}"


# --------------------------------------------------------------------------------------- pending results

PENDING_RE = re.compile(
    r"(?:^|[;,|•*]\s*|\bIx\s*:\s*)([A-Za-z][A-Za-z0-9 .()/&+-]{0,40}?)\s*(?:report\s*)?[:\-]\s*(?:report\s+)?"
    r"(awaited|pending|not yet available)\b",
    re.I,
)


def find_pending(lines: list[str]) -> list[str]:
    """Test names marked as not ready ('HPE: awaited'), as written, in order, without repeats."""
    out: list[str] = []
    for line in lines:
        for mm in PENDING_RE.finditer(line.strip()):
            name = mm.group(1).strip(" .-")
            if name and name.lower() not in (x.lower() for x in out):
                out.append(name)
    return out


def pending_en(name: str) -> str:
    plain = plain_en.simplify(name)
    return f"This test result was not ready when you left hospital: {plain}."


def pending_hi(name: str) -> str:
    hi = P.TESTS.get(name.lower().strip())
    return f"अस्पताल छोड़ते समय इस जाँच की रिपोर्ट नहीं आई थी: {hi or name}।"
