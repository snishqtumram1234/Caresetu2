"""The family PIN: the day and month of discharge, as 4 digits (DDMM). 10 June -> 1006.

It is asked only when the family opens the link (the QR code on the sheet), and it is always on. The family
knows the day they went home. Limit: the printed sheet shows the discharge date, so it guards the link (a
forwarded link, a photo of the QR) more than a lost paper sheet. The date comes from the summary's
own discharge date (plan.dod); a summary with no discharge date the engine can read gets no family link
(the page says why). Nothing is guessed. 5 wrong PINs lock the link for 5 minutes (app/share.py).
"""

from __future__ import annotations

import re


def pin(plan) -> str | None:
    """'DDMM' from the discharge date, or None when the summary has none."""
    m = re.fullmatch(r"\d{4}-(\d{2})-(\d{2})", str(plan.dod or ""))
    return m.group(2) + m.group(1) if m else None
