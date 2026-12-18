"""The audio PIN: the patient's year of birth, worked out from the summary itself.

A discharge summary gives the age ("Age/Sex: 49 Y / M") and the admission date, not the year of birth.
Year of birth = admission year - age, but a 49-year-old admitted in June 2026 was born in 1976 or 1977
(it depends on the birthday, which the summary does not give). We do not guess: both years are accepted.
With no admission date, the discharge date is used the same way. A summary with no age or no date has no
audio PIN, and its audio cannot be made or played (the page says why); nothing is ever guessed.

5 wrong years in a row (per plan and browser) lock the PIN for 5 minutes: a year is easier to guess than a
random PIN, so the lock matters. The year itself is never stored or logged.
"""

from __future__ import annotations

import re
import time

MAX_FAILS = 5
LOCK_SECONDS = 300
_FAILS: dict[str, list[float]] = {}  # "<plan>|<client>" -> times of recent wrong years


def years(plan) -> tuple[int, ...]:
    """The two possible years of birth (older first), or () when the summary lacks the age or a date."""
    m = re.fullmatch(r"\s*(\d{1,3})\s*", str(plan.age or ""))
    date = plan.doa or plan.dod or ""
    d = re.match(r"(\d{4})-\d{2}-\d{2}", date)
    if not m or not d or not 0 < int(m.group(1)) < 120:
        return ()
    born = int(d.group(1)) - int(m.group(1))
    return (born - 1, born)


def check(plan, typed: str, who: str) -> str | None:
    """None when the typed year is right; else 'none' (no PIN for this plan), 'wrong' or 'locked'."""
    ok = years(plan)
    if not ok:
        return "none"
    now = time.time()
    recent = [t for t in _FAILS.get(who, []) if now - t < LOCK_SECONDS]
    _FAILS[who] = recent
    if len(recent) >= MAX_FAILS:
        return "locked"
    typed = str(typed or "").strip()
    if typed.isdigit() and int(typed) in ok:
        _FAILS.pop(who, None)
        return None
    recent.append(now)
    return "wrong"
