"""process(summary_id, text) -> Result; never raises."""

from __future__ import annotations

import dataclasses
import re
import traceback
from datetime import datetime

from . import config, extras, fields, linefill, mt_hi, reference
from .accounting import account
from .advice import fill_advice
from .care_plan import build_line, title_generic
from .find_meds import build_medicine, build_stop, classify
from .models import Flag, Plan, Result
from .normalize import normalize
from .readability import fk_grade
from .sections import Sections, header_fields, split_sections
from .writer_en import write_en
from .writer_hi import build as build_hi
from .writer_hi import diag_text, write_hi

_HOSP_RE = re.compile(r"\b(?:hospital|medical college|nursing home|clinic|institute|medical centre)\b", re.I)


def _hospital(header: list) -> str | None:
    """The hospital's name from the first header lines ('SHREE SAI MULTISPECIALITY HOSPITAL, NASHIK')."""
    for ln in header[:3]:
        s = ln.text.strip()
        if _HOSP_RE.search(s) and not re.search(r"\d|:", s) and len(s) <= 80:
            return s.title() if s.isupper() else s
    return None


def _review_flags(plan: Plan) -> None:
    """Cases that are never silent: the reviewer must tick each one before the sheet unlocks."""
    for note in plan.follow_up_notes:
        plan.flags.append(
            Flag(
                "follow_up_no_date",
                f"Follow-up line with no date that could be read: '{note}'. It is shown to the patient as "
                "written, under the visits. Check it, and correct the summary if a date was meant.",
            )
        )
    seen: dict[str, int] = {}
    for m in plan.medicines:
        seen[m.generic] = seen.get(m.generic, 0) + 1
    for generic, n in seen.items():
        if n > 1:
            plan.flags.append(
                Flag(
                    "same_medicine_twice",
                    f"{title_generic(generic)} is listed {n} times in the discharge medicines. "
                    "Check that this is not a double dose before approving.",
                    generic,
                )
            )
    for f in plan.follow_ups:
        if plan.dod and f.date < plan.dod:
            plan.flags.append(
                Flag(
                    "follow_up_before_discharge",
                    f"Follow-up date {f.date} ('{f.date_as_written}') is before the "
                    f"discharge date {plan.dod}. Check the date.",
                )
            )


def _parse(text: str, plan: Plan, state: dict) -> dict:
    """Fill `plan` in place (normalised text and sections go into `state`); return the accounting report."""
    norm = normalize(text)
    state["text"] = norm
    sec = split_sections(norm)
    filled = linefill.fill_missing(sec, norm)
    state["sections"] = sec
    plan.template = sec.template
    hf = header_fields(sec.header)
    plan.patient_name, plan.age, plan.sex = hf["name"], hf["age"], hf["sex"]
    plan.doa, plan.dod, plan.department = hf["doa"], hf["dod"], hf["department"]
    plan.hospital = _hospital(sec.header)
    plan.diagnosis = [ln.text.strip(" -•*") for ln in sec.get("diagnosis")]
    alarms = []
    if "medications" not in sec.headings and "medications" not in filled:  # else the model flag says it
        alarms.append({"type": "no_medication_section", "detail": "no discharge-medications heading found"})
    if filled:
        found = ", ".join(f"{k.replace('_', ' ')} ({n} lines)" for k, n in filled.items())
        plan.flags.append(
            Flag(
                "model_found_lines",
                "Some section headings were not recognised. The trained line model found these lines: "
                f"{found}. Check every medicine, stop, warning sign and follow-up against the summary.",
            )
        )
    med_lines = classify(sec)
    split = sorted({ml.line.no for ml in med_lines if "split from a line with" in ml.note})
    for no in split:
        parts = [ml.text for ml in med_lines if ml.line.no == no]
        plan.flags.append(
            Flag(
                "several_medicines_split",
                f"One line held {len(parts)} medicines; it was read as {len(parts)} separate medicines: "
                + " | ".join(parts)
                + ". Check each dose, frequency and duration against the summary.",
            )
        )
    entries: list[tuple] = []  # (Medicine, MedLine, [taper-step MedLines])
    for ml in med_lines:
        if ml.kind == "medicine" and ml.generic and not reference.is_discharge_drug(ml.generic):
            ml.kind, ml.note = "nonmed", f"hospital-only drug ({ml.generic}) - never a take-home medicine"
            plan.flags.append(Flag("hospital_only", f"Hospital-only drug in the discharge list: {ml.text}"))
        if ml.kind == "medicine" and ml.generic:
            entries.append((build_medicine(ml), ml, []))
        elif ml.kind == "medicine":
            plan.flags.append(Flag("unknown_medicine", f"Line not recognised as a reference drug: {ml.text}"))
        elif ml.kind == "taper_step":
            if entries:
                entries[-1][2].append(ml)
            else:
                ml.kind = "leftover"
        elif ml.kind == "stop" and ml.generic:
            plan.stops.append(build_stop(ml))
        elif ml.kind == "negated":
            body = ml.cells["medicine"] if ml.cells else ml.text
            if ml.generic:
                plan.do_not_take.append(build_stop(dataclasses.replace(ml, text=body)))
            plan.flags.append(
                Flag(
                    "negated_medicine",
                    f"This line says not to take the medicine ('{ml.note}'), so it was kept off the list "
                    "and shown "
                    f"as 'do not take'. Check whether it is a stop: {ml.line.text.strip()}",
                )
            )
        elif ml.kind == "continue_previous":
            plan.continue_previous = (
                ml.text if plan.continue_previous is None else plan.continue_previous + " " + ml.text
            )
    for med, ml, _steps in entries:
        if ml.note.startswith("meaning_check"):
            word = ml.note.split(":", 1)[1].strip()
            med.flags.append(
                Flag(
                    "meaning_check",
                    f"The line has a word that may change its meaning ('{word}'). Check it before approving: "
                    f"{ml.line.text.strip()}",
                    med.generic,
                )
            )
    for med, ml, steps in entries:
        if ml.cells:
            parsed = fields.parse_table_row(ml.cells, med.generic, [s.cells for s in steps])
        else:
            rest = ml.text[len(med.name_as_written) :] if ml.text.startswith(med.name_as_written) else ml.text
            parsed = fields.parse_list_line(rest, med.generic, med.name_as_written)
        fields.apply(med, parsed)
        plan.flags.extend(med.flags)
    plan.medicines = [e[0] for e in entries]
    fill_advice(plan, sec)
    # a line under the medicines heading with nothing of a medicine in it: kept, as written, in the advice
    for ml in med_lines:
        if ml.kind == "advice":
            plan.other_advice.append(ml.text)
            plan.flags.append(
                Flag(
                    "advice_in_medicine_list",
                    "This line is under the medicines heading but has no medicine, dose or frequency in it, "
                    f"so it was moved, as written, to the patient's advice list: '{ml.text}'. Check that it "
                    "is advice and not a medicine.",
                )
            )
    _review_flags(plan)
    state["entries"] = entries
    state["med_lines"] = med_lines
    acc = account(norm, sec, med_lines, [m.generic for m in plan.medicines])
    for m in plan.medicines:  # never in the pack: a stop line whose 'stop' heading is missing looks like this
        if not (m.frequency_code or m.slot_pattern or m.slot_doses or m.is_sos or m.taper or m.duration_type):
            alarms.append(
                {
                    "type": "medicine_without_how_often_or_how_long",
                    "text": f"{m.generic}: no frequency and no duration. Is it a medicine to stop?",
                }
            )
    acc["alarms"] = alarms + acc["alarms"]
    return acc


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
    state: dict = {"text": text or "", "sections": Sections()}
    error = None
    try:
        accounting = _parse(text or "", plan, state)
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
        for m in plan.medicines:
            for e in m.extra_as_written:
                if extras.translate(e) is None:
                    f = Flag(
                        "extra_instruction_unknown",
                        f"Extra instruction kept as written, please check: {e}",
                        m.generic,
                    )
                    m.flags.append(f)
                    plan.flags.append(f)
        text_en = write_en(plan)
        text_hi, untranslated = build_hi(plan)
        if untranslated:  # offline machine translation, only lines that pass every check (mt_hi)
            diag = {diag_text(d) for d in plan.diagnosis}  # diagnoses: rules or a reviewer, never a machine
            plan.machine_hi = mt_hi.translate([s for s in untranslated if s not in diag])
            if plan.machine_hi:
                text_hi, untranslated = build_hi(plan)
        if untranslated:  # one review item for all of them; the reviewer can type the Hindi in the app
            plan.flags.append(
                Flag(
                    "hindi_fallback",
                    f"The Hindi sheet keeps {len(untranslated)} line(s) in English (no Hindi known yet): "
                    + " | ".join(untranslated),
                )
            )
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
        text=state["text"],
        sections=state["sections"],
    )
