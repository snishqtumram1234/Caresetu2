"""Flesch-Kincaid grade of the English plan."""

from __future__ import annotations

import math


def fk_grade(text: str) -> float | None:
    """Flesch-Kincaid grade (textstat), rounded to 2 decimals; None if it cannot be computed."""
    try:
        import textstat

        g = float(textstat.flesch_kincaid_grade(text))
    except Exception:  # noqa: BLE001 - readability is reported only; never fail the line
        return None
    return round(g, 2) if math.isfinite(g) else None
