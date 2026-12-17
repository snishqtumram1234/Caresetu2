"""Warning signs, diet, activity, wound care, other advice and follow-ups.

Advice lists keep every source line exactly as written (bullet removed); simplification happens later in the
writers, line by line, so nothing is dropped or added. Follow-up dates come ONLY from the follow-up section.
"""

from __future__ import annotations

import re

from .dates import find_dates
from .find_meds import strip_bullet
from .models import FollowUp, Plan
from .sections import Line, Sections
from .sheet_notes import find_pending

_WEEKDAY = r"\((?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\)"
_BRING_RE = re.compile(r"[;.,]?\s*(?:Please\s+bring|bring(?:\s+reports)?|Bring)\s*:\s*(.+?)\.?\s*$", re.I)
_WITH_REPORTS_RE = re.compile(r"^(Review with reports)\s+with\s+(.+)$", re.I)
_BRING_TAIL_RE = re.compile(
    r"^(.*?)\s*(?:[-;,]\s*)?\b(?:please\s+)?bring\s+(?:the\s+|your\s+)?(.+?)\.?$", re.I
)
_POD_RE = re.compile(r"\s*\((?:POD|post-op day)\s*\d+\)", re.I)


def advice_lists(sections: Sections) -> dict[str, list[str]]:
    """Warning signs and advice sub-lists, each line as written without its bullet."""

    def clean(lines: list[Line]) -> list[str]:
        return [strip_bullet(ln.text) for ln in lines if strip_bullet(ln.text)]

    return {
        "warning_signs": clean(sections.get("warning_signs")),
        "diet": clean(sections.advice.get("diet", [])),
        "activity": clean(sections.advice.get("activity", [])),
        "wound_care": clean(sections.advice.get("wound", [])),
        # lines under the advice heading before any sub-heading are general advice too (never dropped)
        "other_advice": clean(sections.parts.get("advice", []) + sections.advice.get("other", [])),
    }


def _tests(s: str) -> list[str]:
    return [t.strip() for t in re.split(r",|\band\b", s) if t.strip()]


# 'F/u Obs OPD', 'Review Medicine OPD': a visit word, then the clinic, with no 'in' between
_VISIT_AT_RE = re.compile(
    r"^(f/u|f/up|follow[\s-]*up|review|revisit)\s+(?:at\s+|with\s+)?"
    r"(.*\b(?:OPD|clinic|department|dept\.?))$",
    re.I,
)
_VISIT_WORD = {"f/u": "Follow-up", "f/up": "Follow-up", "revisit": "Revisit", "review": "Review"}


def parse_follow_up(text: str) -> list[FollowUp]:
    """One follow-up line -> a FollowUp per date found on it."""
    line = strip_bullet(text)
    out = []
    for _start, end, written, iso in find_dates(line):
        tail = line[end:]
        wd = re.match(r"\s*" + _WEEKDAY, tail)
        as_written = written + (wd.group(0) if wd else "")
        out.append(FollowUp(date=iso, date_as_written=as_written.strip(), source_line=text.strip()))
    if not out:
        return out
    # tests to bring
    body = line
    tests: list[str] = []
    m = _BRING_RE.search(body)
    if m:
        tests = _tests(m.group(1))
        body = body[: m.start()]
    # remove dates, weekdays, POD notes
    first = find_dates(body)
    date_span = (first[0][0], first[0][1]) if first else None
    before = body[: date_span[0]] if date_span else body
    after = body[date_span[1] :] if date_span else ""
    after = re.sub(r"^\s*" + _WEEKDAY, "", after)
    after = _POD_RE.sub("", after).strip(" .;")
    before = re.sub(r"\s*\b(?:on|from|starting(?:\s+from)?)\s*$", "", before.strip())
    with_whom, purpose = None, None
    if " - " in before:  # '<purpose> - <OPD> on <date>'
        purpose, with_whom = [x.strip() for x in before.rsplit(" - ", 1)]
    elif after.startswith(
        ("-", ",")
    ):  # '<OPD> on <date> - <purpose>[ with <tests>]', '<OPD> from <date>, daily'
        with_whom, purpose = before.strip(), after.lstrip("-, ").strip()
        m5 = re.match(r"^(.*\S)\s+with\s+(.+)$", purpose)
        if m5 and not re.search(r"\breview$", m5.group(1), re.I) and not tests:  # "Review with HPE report"
            purpose, tests = m5.group(1).strip(), _tests(m5.group(2))
    elif re.match(r"for\s+\S", after, re.I):  # '<OPD> on <date> for <purpose>'
        with_whom, purpose = before.strip(), re.sub(r"^for\s+", "", after, flags=re.I).strip()
    elif re.match(r"with\s+\S", after, re.I) and before.strip():  # '<OPD> on <date> with <reports>'
        with_whom = before.strip()
        tests = tests or _tests(re.sub(r"^with\s+", "", after, flags=re.I))
    else:
        m2 = re.search(r"\s+in\s+(.+)$", before)  # '<purpose> in <OPD> on <date>'
        if m2:
            purpose, with_whom = before[: m2.start()].strip(), m2.group(1).strip()
        else:
            purpose = before.strip()
            m3 = re.match(r"^\(?\s*(?:at\s+)?(.+?)\)?$", after) if after else None
            if m3:
                with_whom = m3.group(1).strip()
    m7 = _VISIT_AT_RE.match(purpose or "") if not with_whom else None
    if m7:
        word = m7.group(1).lower()
        purpose = _VISIT_WORD.get(word, "Follow-up")
        with_whom = m7.group(2).strip()
    if purpose:
        purpose = re.sub(r"^Get\s+(.+?)\s+done$", r"\1", purpose)
        m4 = _WITH_REPORTS_RE.match(purpose)
        if m4:
            purpose = m4.group(1)
            tests = tests or _tests(m4.group(2))
        m6 = _BRING_TAIL_RE.match(purpose)
        if m6 and not tests:  # 'stitch removal - bring X-ray films', 'bring FBS and PPBS reports'
            purpose, tests = m6.group(1).strip() or None, _tests(m6.group(2))
    for fu in out:
        fu.with_whom = with_whom or None
        fu.purpose = purpose or None
        fu.tests_to_bring = list(tests)
    return out


def follow_ups(sections: Sections) -> list[FollowUp]:
    out: list[FollowUp] = []
    for ln in sections.get("follow_up"):
        out += parse_follow_up(ln.text)
    return out


def fill_advice(plan: Plan, sections: Sections) -> None:
    lists = advice_lists(sections)
    plan.warning_signs = lists["warning_signs"]
    plan.diet = lists["diet"]
    plan.activity = lists["activity"]
    plan.wound_care = lists["wound_care"]
    plan.other_advice = lists["other_advice"]
    plan.follow_ups = follow_ups(sections)
    # a follow-up line with no date that can be read ('Review after 2 weeks', 'Bring all reports', 'on 19/03')
    # is never dropped: it is kept as written, shown under the visits, and flagged by the pipeline
    plan.follow_up_notes = [
        strip_bullet(ln.text) for ln in sections.get("follow_up") if not parse_follow_up(ln.text)
    ]
    plan.pending_results = find_pending(
        [ln.text for k in ("investigations", "course", "condition") for ln in sections.get(k)]
    )
    foot = [ln.text.strip() for ln in sections.get("footer") if not ln.text.strip().lower().startswith("dr")]
    plan.emergency_line = foot[0] if foot else None
