"""Dataclasses: Medicine, StopItem, FollowUp, Plan, Result, Flag."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Flag:
    """Something a clinician should look at before the plan is used."""

    code: str
    message: str
    medicine: str | None = None  # generic name the flag belongs to, if any


@dataclass
class TaperStep:
    dose_value: str
    dose_unit: str
    frequency_code: str | None
    duration_days: int | None
    slot_pattern: str | None = None


@dataclass
class Medicine:
    generic: str
    name_as_written: str
    brand: str | None = None
    dose_form: str | None = None
    route: str | None = None
    dose_value: str | None = None  # per dose, e.g. "500", "12.5", "16-0-10"; None for taper / ointment
    dose_unit: str | None = None  # mg, mcg, g, units, IU, puffs, ml, tablets, drops, capsules, sachets
    strength: str | None = None  # tablet strength when half a tablet is taken, or a label (e.g. "200 mcg")
    dose_quantity: str | None = None  # e.g. "½ tablet"
    slot_doses: list[str] | None = None  # split insulin ["16", "0", "10"]
    frequency_code: str | None = None  # OD BD TDS QID HS SOS WEEKLY
    slot_pattern: str | None = None  # "1-0-1", "½-0-0"
    timing: str | None = None  # fact-key vocabulary (after_food ...)
    timing_as_written: str | None = None
    duration_type: str | None = None  # days | till_review | lifelong | none
    duration_days: int | None = None
    duration_as_written: str | None = None
    taper: list[TaperStep] | None = None
    taper_ends_stop: bool = False  # the taper is written to end with 'then stop'
    taper_unclear: bool = False  # the line talks about reducing the dose but the steps could not all be read
    is_sos: bool = False
    sos_indication_as_written: str | None = None
    max_per_day: str | None = None  # e.g. "max 4 doses/day" as written
    extra_as_written: list[str] = field(default_factory=list)
    source_line: str = ""
    flags: list[Flag] = field(default_factory=list)


@dataclass
class StopItem:
    generic: str
    name_as_written: str
    strength: str | None = None
    reason: str | None = None
    source_line: str = ""


@dataclass
class FollowUp:
    date: str  # YYYY-MM-DD
    date_as_written: str
    with_whom: str | None = None
    purpose: str | None = None
    tests_to_bring: list[str] = field(default_factory=list)
    source_line: str = ""


@dataclass
class Plan:
    summary_id: str
    template: str | None = None
    patient_name: str | None = None
    age: str | None = None
    sex: str | None = None
    doa: str | None = None  # ISO
    dod: str | None = None  # ISO
    department: str | None = None
    diagnosis: list[str] = field(default_factory=list)
    medicines: list[Medicine] = field(default_factory=list)
    stops: list[StopItem] = field(default_factory=list)
    # lines that say not to take a medicine without a clear STOP ('- completed, do not give', 'hold X'):
    # kept off the medicine list, shown as 'do not take', and always flagged for a human
    do_not_take: list[StopItem] = field(default_factory=list)
    continue_previous: str | None = None
    warning_signs: list[str] = field(default_factory=list)
    diet: list[str] = field(default_factory=list)
    activity: list[str] = field(default_factory=list)
    wound_care: list[str] = field(default_factory=list)
    other_advice: list[str] = field(default_factory=list)
    follow_ups: list[FollowUp] = field(default_factory=list)
    follow_up_notes: list[str] = field(default_factory=list)  # follow-up lines with no date, as written
    pending_results: list[str] = field(default_factory=list)  # tests not ready at discharge, as written
    machine_hi: dict[str, str] = field(default_factory=dict)  # English line -> checked machine Hindi (mt_hi)
    emergency_line: str | None = None
    hospital: str | None = None  # hospital name from the summary's first lines, used when the footer has none
    flags: list[Flag] = field(default_factory=list)


@dataclass
class Result:
    summary_id: str
    line: dict
    plan: Plan
    flags: list[Flag] = field(default_factory=list)
    accounting: dict = field(default_factory=dict)
    error: str | None = None
    text: str = ""  # the normalised source text (line numbers refer to it)
    sections: object | None = None  # caresetu.sections.Sections
