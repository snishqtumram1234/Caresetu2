"""Build the scorer-safe submission care_plan."""

from __future__ import annotations

from .models import Plan


def build_care_plan(plan: Plan) -> dict:
    """The `care_plan` object of one submission line (CLAUDE.md §6)."""
    return {
        "medicines": [],
        "stop_medicines": [],
        "warning_signs": list(plan.warning_signs),
        "diet": list(plan.diet),
        "activity": list(plan.activity),
        "follow_ups": [],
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
