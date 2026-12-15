"""process(summary_id, text) -> Result; never raises."""

from __future__ import annotations

import traceback
from datetime import datetime

from . import config
from .care_plan import build_line
from .models import Flag, Plan, Result
from .readability import fk_grade
from .writer_en import write_en
from .writer_hi import write_hi


def _parse(summary_id: str, text: str, plan: Plan) -> dict:
    """Fill `plan` in place; return the accounting report."""
    return {"alarms": []}


def _log_error(summary_id: str, exc: BaseException) -> None:
    try:
        config.OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
        with open(config.OUTPUTS_DIR / "errors.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {summary_id}\n")
            f.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)) + "\n")
    except OSError:
        pass


def process(summary_id: str, text: str) -> Result:
    """Turn one discharge summary into a Result. Never raises: on any error a valid fallback line is built
    from whatever was parsed, and the error is logged to outputs/errors.log."""
    plan = Plan(summary_id=summary_id)
    accounting: dict = {"alarms": []}
    error = None
    try:
        accounting = _parse(summary_id, text, plan)
    except Exception as exc:  # noqa: BLE001 - never raise
        _log_error(summary_id, exc)
        error = f"{type(exc).__name__}: {exc}"
        plan.flags.append(
            Flag(
                "engine_error",
                f"Engine error while reading this summary ({error}). A clinician must check the whole plan.",
            )
        )
    try:
        text_en = write_en(plan)
        text_hi = write_hi(plan)
        line = build_line(plan, text_en, text_hi, fk_grade(text_en))
    except Exception as exc:  # noqa: BLE001 - never raise
        _log_error(summary_id, exc)
        error = error or f"{type(exc).__name__}: {exc}"
        empty = Plan(summary_id=summary_id, flags=list(plan.flags))
        line = build_line(empty, write_en(empty), write_hi(empty), None)
    return Result(
        summary_id=summary_id,
        line=line,
        plan=plan,
        flags=list(plan.flags),
        accounting=accounting,
        error=error,
    )
