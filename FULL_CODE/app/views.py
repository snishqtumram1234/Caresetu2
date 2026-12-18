"""View models for the web app: everything shown comes from pipeline.process() and the same writers that
build the submission (no new wording is invented in the app)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from caresetu import care_plan as cp
from caresetu import extras, plain_en, sheet_notes, writer_en, writer_hi, writer_te
from caresetu import phrases_hi as P
from caresetu import phrases_te as PT
from caresetu.models import Medicine, Result


def telugu_on() -> bool:
    """Telugu is a draft (no Telugu reader has checked it yet): shown only when CARESETU_TELUGU=1."""
    return os.environ.get("CARESETU_TELUGU", "").strip() == "1"


# one colour per medicine (packet matching); 10 well separated colours, print safe
COLOURS = [
    "#d62728",
    "#1f77b4",
    "#2ca02c",
    "#ff7f0e",
    "#9467bd",
    "#8c564b",
    "#e377c2",
    "#17becf",
    "#bcbd22",
    "#7f7f7f",
    "#000000",
    "#00695c",
]  # each dot also carries the medicine's row number, so two medicines never look the same

# the source names a time of day for the dose (else the sheet says: ask your doctor when)
_TIME_OF_DAY_RE = re.compile(
    r"\b(morning|night|nocte|noon|afternoon|evening|bed\s*time|breakfast|lunch|dinner|supper|hs|h\.s\.?|mane"
    r"|a\.?m\.?|p\.?m\.?|o'?clock)\b",
    re.I,
)
# small pictures for the time columns (sun rising, sun high, sun setting, moon)
SLOT_ICON = {
    "Morning": "morning",
    "सुबह": "morning",
    "Afternoon": "noon",
    "दोपहर": "noon",
    "Evening": "evening",
    "शाम": "evening",
    "Night": "night",
    "रात": "night",
    PT.SLOTS["Morning"]: "morning",
    PT.SLOTS["Afternoon"]: "noon",
    PT.SLOTS["Evening"]: "evening",
    PT.SLOTS["Night"]: "night",
}

SLOT_LABELS = {
    "en": {3: ["Morning", "Afternoon", "Night"], 4: ["Morning", "Afternoon", "Evening", "Night"]},
    "hi": {3: ["सुबह", "दोपहर", "रात"], 4: ["सुबह", "दोपहर", "शाम", "रात"]},
    "te": {
        3: [PT.SLOTS["Morning"], PT.SLOTS["Afternoon"], PT.SLOTS["Night"]],
        4: [PT.SLOTS[k] for k in ("Morning", "Afternoon", "Evening", "Night")],
    },
}
PER_DAY = {"OD": 1, "HS": 1, "BD": 2, "TDS": 3, "QID": 4}
FIXED_SLOTS = {
    "en": ["Morning", "Afternoon", "Evening", "Night"],
    "hi": ["सुबह", "दोपहर", "शाम", "रात"],
    "te": [PT.SLOTS[k] for k in ("Morning", "Afternoon", "Evening", "Night")],
}

UI = {
    "en": {
        "title": "My medicines - fridge sheet",
        "warning": "GO TO HOSPITAL IMMEDIATELY IF",
        "emergency_phone": "Emergency phone",
        "medicines": "My medicines",
        "medicine": "Medicine",
        "how_much": "How much",
        "food": "Food",
        "how_long": "How long",
        "when": "When",
        "only_when_needed": "Only when needed",
        "stop": "STOP these medicines",
        "visits": "Next hospital visits",
        "phone": "Hospital phone: ____________________",
        "approved": "Checked and approved by clinician",
        "not_approved": "NOT YET APPROVED - a clinician must review this plan first",
        "print": "Print / Save as PDF",
        "listen": "Listen (read aloud)",
        "continue": "Keep taking your earlier medicines as before",
        "week": "My week",
        "sos": "Take only when needed (not every day)",
        "day": "Day",
        "years": "years",
        "this_week": "once this week",
        "see_back": "advice on the back",
        "back_title": "Back of the sheet: advice for home",
        "front_only": "Print the 1-page sheet only",
        "with_back": "Show the back page too",
        "week_done": "— = the course is over: do not take it that day",
        "week_unclear": "Follow the dose-reduction plan written in your discharge summary; ask your doctor.",
        "pending": "Test results not ready yet",
        "short_words": "Short words used on this sheet",
        "ask_time": "(time not written: ask your doctor when)",
        "packet": "Before taking a medicine, match the name printed on its strip or box with the name below.",
        "advice_title": "Advice for home",
        "qr_caption": "Scan with a phone to open this sheet and listen to it",
        "code_title": "Type the family PIN",
        "code_help": "Type the day and month the patient went home, as 4 digits: 5 March is 0503.",
        "code_wrong": "Wrong PIN. Try again.",
        "code_locked": "5 wrong PINs: try again in 5 minutes.",
        "open": "Open",
        "link_gone": "This link no longer works. Ask the hospital for a new sheet.",
        "save_copy": "Save on this phone (opens without internet)",
        "audio_title": "Listen (voice)",
    },
    "hi": {
        "title": "मेरी दवाइयाँ - फ़्रिज पर लगाने वाली शीट",
        "warning": "इनमें से कुछ भी हो तो तुरंत अस्पताल जाएँ",
        "emergency_phone": "इमरजेंसी फ़ोन",
        "medicines": "मेरी दवाइयाँ",
        "medicine": "दवा",
        "how_much": "कितनी",
        "food": "खाना",
        "how_long": "कितने दिन",
        "when": "कब",
        "only_when_needed": "सिर्फ़ ज़रूरत होने पर",
        "stop": "ये दवाइयाँ बंद करें",
        "visits": "अगली बार अस्पताल कब आना है",
        "phone": "अस्पताल का फ़ोन: ____________________",
        "approved": "डॉक्टर/नर्स ने जाँच कर मंज़ूरी दी",
        "not_approved": "अभी मंज़ूरी नहीं मिली - पहले डॉक्टर/नर्स इसे जाँचें",
        "print": "प्रिंट / PDF सेव करें",
        "listen": "सुनें (पढ़कर सुनाएँ)",
        "continue": "पहले से चल रही दवाइयाँ पहले की तरह लेते रहें",
        "week": "मेरा हफ़्ता",
        "sos": "सिर्फ़ ज़रूरत होने पर लें (रोज़ नहीं)",
        "day": "दिन",
        "years": "साल",
        "this_week": "इस हफ़्ते 1 बार",
        "see_back": "घर के लिए सलाह पीछे के पन्ने पर",
        "back_title": "पीछे का पन्ना: घर के लिए सलाह",
        "front_only": "केवल 1 पन्ने की शीट प्रिंट करें",
        "with_back": "पीछे का पन्ना भी दिखाएँ",
        "week_done": "— = दवा का कोर्स पूरा हो गया: उस दिन यह दवा न लें",
        "week_unclear": "खुराक घटाने का प्लान अपनी डिस्चार्ज समरी में देखें और अपने डॉक्टर से पूछें।",
        "pending": "जिन जाँचों की रिपोर्ट अभी नहीं आई",
        "short_words": "इस शीट पर लिखे छोटे शब्दों का मतलब",
        "ask_time": "(समय नहीं लिखा: कब लें, डॉक्टर से पूछें)",
        "packet": "दवा लेने से पहले उसके पत्ते या डिब्बे पर छपा अंग्रेज़ी नाम नीचे लिखे नाम से मिला लें।",
        "advice_title": "घर के लिए सलाह",
        "qr_caption": "फ़ोन से स्कैन करें: यही शीट और हिंदी आवाज़",
        "code_title": "परिवार का PIN लिखें",
        "code_help": "मरीज़ को जिस दिन छुट्टी मिली, उसका दिन और महीना 4 अंकों में लिखें: 5 मार्च = 0503।",
        "code_wrong": "PIN गलत है। फिर से लिखें।",
        "code_locked": "5 बार गलत PIN: 5 मिनट बाद फिर कोशिश करें।",
        "open": "खोलें",
        "link_gone": "यह लिंक अब काम नहीं करता। अस्पताल से नई शीट माँगें।",
        "save_copy": "इस फ़ोन में सेव करें (बिना इंटरनेट के खुलेगी)",
        "audio_title": "सुनें (आवाज़)",
    },
}
UI["te"] = PT.UI  # draft, shown only when telugu_on()


@dataclass
class ReviewItem:
    key: str  # stable id for the approval checkbox
    kind: str  # flag | alarm
    text: str


@dataclass
class MedRow:
    colour: str
    name: str
    dose: str
    slots: list[str] | None  # per slot: '' (no tick) or the amount / tick to take then
    when: str  # words, used when the source states no slots
    food: str
    how_long: str
    is_sos: bool
    per_day: int = 1  # doses a day, for tick boxes when the source states no slots
    weekly: bool = False
    notes: list[str] = field(default_factory=list)  # route + extra instructions from the source line
    source_line: str = ""
    flags: list[str] = field(default_factory=list)
    # 7-day timetable, one mark per day: '' take as usual · a dose ('30 mg') on a taper day · 'done' the
    # course is over (no box: never adds days the source does not give) · 'unclear' taper not readable
    day_marks: list[str] = field(default_factory=lambda: [""] * WEEK_DAYS)
    unclear: bool = False
    num: int = 0  # row number, printed inside the colour dot (same number on the sheet and the week page)
    time_missing: bool = False  # how often is given, but no time of day: the sheet says "ask your doctor"
    stated_slot: str = ""  # once a day at a time the source states: the column the tick goes in


WEEK_DAYS = 7


def week_marks(m: Medicine) -> list[str]:
    """What the 7-day timetable shows for each day of a medicine (day 1 = first day of the course)."""
    if m.taper_unclear:
        return ["unclear"] * WEEK_DAYS
    if m.taper:
        marks: list[str] = []
        for step in m.taper:
            dose = f"{step.dose_value} {step.dose_unit}"
            if step.duration_days is None:  # this step goes on (till review / lifelong)
                marks += [dose] * WEEK_DAYS
                break
            marks += [dose] * step.duration_days
        if len(marks) < WEEK_DAYS:  # after the last step: stop if the source says so, else ask
            marks += ["done" if m.taper_ends_stop else "unclear"] * (WEEK_DAYS - len(marks))
        return marks[:WEEK_DAYS]
    if m.duration_type == "days" and m.duration_days:
        n = min(m.duration_days, WEEK_DAYS)
        return [""] * n + ["done"] * (WEEK_DAYS - n)
    return [""] * WEEK_DAYS


def review_items(res: Result) -> list[ReviewItem]:
    """Plan-level flags, per-medicine flags (each once, named by medicine) and accounting alarms."""
    items = [ReviewItem(f"flag-{i}", "flag", f.message) for i, f in enumerate(res.flags) if not f.medicine]
    for m in res.plan.medicines:
        for j, f in enumerate(m.flags):
            items.append(ReviewItem(f"med-{m.generic}-{j}", "flag", f"{m.generic}: {f.message}"))
    for i, a in enumerate(res.accounting.get("alarms", [])):
        where = f"line {a['line']}: " if a.get("line") is not None else ""
        items.append(
            ReviewItem(
                f"alarm-{i}", "alarm", f"{a.get('type')} - {where}{a.get('text') or a.get('detail') or ''}"
            )
        )
    return items


def _slots(m: Medicine) -> list[str] | None:
    """Ticks only when the source states slots (a slot pattern or per-meal insulin doses)."""
    if m.slot_doses:
        return [f"{d} {m.dose_unit}" if d not in ("0", "") else "" for d in m.slot_doses]
    if m.slot_pattern and re.fullmatch(r"[0-9½.]+(?:-[0-9½.]+){2,3}", m.slot_pattern):
        return ["" if p in ("0", "0.0") else ("✔" if p == "1" else p) for p in m.slot_pattern.split("-")]
    return None


def med_rows(res: Result, lang: str) -> list[MedRow]:
    rows = []
    for i, m in enumerate(res.plan.medicines):
        if lang == "te":
            rows.append(_med_row_te(i, m))
            continue
        if lang == "hi":
            dose = writer_hi.dose_hi(m) or ""
            if m.is_sos:
                ind = P.SOS_FOR.get((m.sos_indication_as_written or "").lower().strip())
                when = f"सिर्फ़ {ind}" if ind else P.FREQ["SOS"]
            else:
                when = P.FREQ.get(m.frequency_code or "", "")
            food = writer_hi.timing_hi(m) or ""
            how_long = writer_hi.duration_hi(m) or ""
        else:
            dose = cp.dose_string(m) or ""
            when = cp.FREQ_WORDS.get(m.frequency_code or "", "")
            if m.is_sos and m.sos_indication_as_written:
                when += f" ({m.sos_indication_as_written})"
            food = cp.timing_string(m) or ""
            how_long = cp.duration_string(m) or ""
        notes = []
        if m.route == "SL":
            notes.append(P.SL_VERB if lang == "hi" else "Put it under the tongue and let it melt there.")
        strength = sheet_notes.strength_hi(m) if lang == "hi" else sheet_notes.strength_en(m)
        if strength:
            notes.append(strength)
        steps = sheet_notes.taper_steps_hi(m) if lang == "hi" else sheet_notes.taper_steps_en(m)
        if steps:
            notes.append(steps)
        for e in m.extra_as_written:
            notes.append(writer_hi.extra_hi(e, []) if lang == "hi" else extras.english(e))
        if m.max_per_day:
            limit = writer_hi.max_hi(m.max_per_day) if lang == "hi" else writer_en.max_line(m.max_per_day)
            when = f"{when}. {limit}" if when else limit
        rows.append(
            MedRow(
                colour=COLOURS[i % len(COLOURS)],
                name=cp.display_name(m),
                dose=dose,
                slots=_slots(m),
                when=when,
                food=food,
                how_long=how_long,
                is_sos=m.is_sos,
                per_day=PER_DAY.get(m.frequency_code or "", 1),
                notes=notes,
                weekly=m.frequency_code == "WEEKLY",
                source_line=m.source_line,
                flags=[f.message for f in m.flags],
                day_marks=week_marks(m),
                unclear=m.taper_unclear,
                num=i + 1,
                time_missing=time_missing(m),
                stated_slot=stated_slot(m),
            )
        )
    return rows


def _med_row_te(i: int, m: Medicine) -> MedRow:
    """One Telugu medicine row: the same fields as the Hindi row, from writer_te (no other wording)."""
    if m.is_sos:
        ind = PT.SOS_FOR.get((m.sos_indication_as_written or "").lower().strip())
        when = writer_te._only(ind) if ind else PT.FREQ["SOS"]
    else:
        when = PT.FREQ.get(m.frequency_code or "", "")
    notes = []
    if m.route == "SL":
        notes.append(PT.SL_VERB)
    strength = writer_te.strength_te(sheet_notes.strength_label(m))
    if strength:
        notes.append(strength)
    steps = writer_te.taper_steps_te(m)
    if steps:
        notes.append(steps)
    notes += [writer_te.extra_te(e, []) for e in m.extra_as_written]
    if m.max_per_day:
        limit = writer_te.max_te(m.max_per_day)
        when = f"{when}. {limit}" if when else limit
    return MedRow(
        colour=COLOURS[i % len(COLOURS)],
        name=cp.display_name(m),
        dose=writer_te.dose_te(m) or "",
        slots=_slots(m),
        when=when,
        food=writer_te.timing_te(m) or "",
        how_long=writer_te.duration_te(m) or "",
        is_sos=m.is_sos,
        per_day=PER_DAY.get(m.frequency_code or "", 1),
        notes=notes,
        weekly=m.frequency_code == "WEEKLY",
        source_line=m.source_line,
        flags=[f.message for f in m.flags],
        day_marks=week_marks(m),
        unclear=m.taper_unclear,
        num=i + 1,
        time_missing=time_missing(m),
        stated_slot=stated_slot(m),
    )


# once a day, at a time the summary itself states -> the column of the tick (the words stay beside it)
_STATED_TIME = {
    "before_breakfast": "morning",
    "after_breakfast": "morning",
    "after_lunch": "noon",
    "with_evening_meal": "evening",
    "after_dinner": "night",
    "at_10pm": "night",
}


def stated_slot(m: Medicine) -> str:
    """The one column for a once-a-day medicine whose summary states when: HS (bedtime) or a meal/clock time.
    '' when the source gives slots already, gives no time, or gives more than one dose a day."""
    if m.is_sos or _slots(m):
        return ""
    if m.frequency_code == "HS":
        return "night"
    if m.frequency_code == "OD":
        return _STATED_TIME.get(m.timing or "", "")
    return ""


def time_missing(m: Medicine) -> bool:
    """A regular medicine (once to four times a day) whose source line names no time of day and no slots.
    Nothing is guessed: the sheet only says the time was not written."""
    if m.is_sos or m.frequency_code not in ("OD", "BD", "TDS", "QID") or _slots(m):
        return False
    return not _TIME_OF_DAY_RE.search(" ".join([m.source_line or "", *m.extra_as_written]))


READING_TARGET = 8  # the plan should be readable by an 8th-class student


def reading_level(line: dict) -> dict | None:
    """The submission's readability score, for display: Flesch-Kincaid grade of the English plan (school
    grade, about the same as the Indian class). None when the score could not be computed."""
    score = (line or {}).get("readability", {}).get("score")
    if score is None:
        return None
    return {
        "score": score,
        "class": max(1, round(score)),
        "ok": score <= READING_TARGET,
        "target": READING_TARGET,
    }


def readable_date(iso: str | None, lang: str) -> str:
    """'2026-02-13' -> '13 फ़रवरी 2026' / '13 February 2026'; anything else is shown as written."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    if not m or not 1 <= int(m.group(2)) <= 12:
        return iso or ""
    months = {"hi": P.MONTHS, "te": PT.MONTHS}.get(lang, writer_en.MONTHS)
    return f"{int(m.group(3))} {months[int(m.group(2)) - 1]} {m.group(1)}"


_ISO_VISIT_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2}) \(([^,()]+), (\d{1,2}) (\S+) (\d{4})\)")


def readable_visit(line: str, lang: str) -> str:
    """'2026-06-05 (शुक्रवार, 5 जून 2026): …' -> '5 जून 2026 (शुक्रवार): …' on the sheet: the date as people
    write it, said once. Kept as it was if the two forms of the date ever disagree."""
    m = _ISO_VISIT_RE.match(line)
    if not m:
        return line
    y, mo, d, weekday, d2, month, y2 = m.groups()
    months = {"hi": P.MONTHS, "te": PT.MONTHS}.get(lang, writer_en.MONTHS)
    if month not in months or (int(y), int(mo), int(d)) != (int(y2), months.index(month) + 1, int(d2)):
        return line
    return f"{int(d2)} {month} {y2} ({weekday})" + line[m.end() :]


def slot_header(rows: list[MedRow], lang: str) -> list[str]:
    n = max((len(r.slots) for r in rows if r.slots), default=3)
    return SLOT_LABELS[lang].get(n, FIXED_SLOTS[lang][:n])


def sheet_model(res: Result, lang: str) -> dict:
    with writer_hi.machine_context(res.plan):  # the checked machine Hindi is on the sheet too
        return _sheet_model(res, lang)


def _sheet_model(res: Result, lang: str) -> dict:
    plan = res.plan
    missing: list = []
    if lang == "te":
        warnings, stops, visits, cont, advice = _sheet_parts_te(plan, missing)
    elif lang == "hi":
        warnings = [writer_hi.advice_hi(x, missing) for x in plan.warning_signs]
        take = {m.generic for m in plan.medicines}
        stops = [" ".join(x.strip().lstrip("- ") for x in writer_hi.stop_hi(s, take)) for s in plan.stops]
        stops += [writer_hi.do_not_hi(s).lstrip("- ") for s in plan.do_not_take]
        visits = [writer_hi.follow_up_hi(f).lstrip("- ") for f in plan.follow_ups]
        visits += [writer_hi.advice_hi(x, missing) for x in plan.follow_up_notes]
        cont = writer_hi.continue_hi(plan.continue_previous) if plan.continue_previous else None
        advice = [
            (title, [writer_hi.advice_hi(x, missing) for x in items])
            for title, items in (
                (P.DIET, plan.diet),
                (P.ACTIVITY, plan.activity),
                (P.WOUND, plan.wound_care),
                (P.OTHER, plan.other_advice),
            )
        ]
    else:
        warnings = [plain_en.sentence(x) for x in plan.warning_signs]
        take = {m.generic for m in plan.medicines}
        stops = [" ".join(x.strip().lstrip("- ") for x in writer_en.stop_line(s, take)) for s in plan.stops]
        stops += [writer_en.do_not_line(s).lstrip("- ") for s in plan.do_not_take]
        visits = [writer_en.follow_up_line(f).lstrip("- ") for f in plan.follow_ups]
        visits += [plain_en.sentence(x) for x in plan.follow_up_notes]
        cont = (
            writer_en.continue_line(plan.continue_previous).lstrip("- ") if plan.continue_previous else None
        )
        advice = [
            (title, [plain_en.sentence(x) for x in items])
            for title, items in (
                ("Food", plan.diet),
                ("Activity", plan.activity),
                ("Wound care", plan.wound_care),
                ("Other advice", plan.other_advice),
            )
        ]
    rows = med_rows(res, lang)
    return {
        "ui": UI[lang],
        "lang": lang,
        "patient": plan.patient_name or "",
        "age": plan.age or "",
        "dod": readable_date(plan.dod, lang),
        "hospital": writer_en.hospital_name(plan),
        "warnings": warnings,
        "phones": writer_en.emergency_phones(plan),
        "rows": rows,
        "slot_header": slot_header(rows, lang),
        "slot_icons": [SLOT_ICON.get(s, "") for s in slot_header(rows, lang)],
        "stops": stops,
        "visits": [readable_visit(v, lang) for v in visits],
        "continue_previous": cont,
        "advice": [(t, items) for t, items in advice if items],
        "pending": [
            writer_te.pending_te(x)
            if lang == "te"
            else sheet_notes.pending_hi(x)
            if lang == "hi"
            else sheet_notes.pending_en(x)
            for x in plan.pending_results
        ],
        "short_words": short_words(res, lang),
        "has_back": bool(any(items for _, items in advice) or short_words(res, lang)),
        "speech_text": res.line["translation"]["text"] if lang == "hi" else res.line["plain_text_en"],
        "draft": lang == "te",  # Telugu: not yet checked by a Telugu reader
        "missing": missing,
    }


def _sheet_parts_te(plan, missing: list):
    """Telugu (warnings, stops, visits, continue line, advice boxes) from writer_te."""
    take = {m.generic for m in plan.medicines}
    warnings = [writer_te.advice_te(x, missing) for x in plan.warning_signs]
    stops = [
        " ".join(x.strip().lstrip("- ") for x in writer_te.stop_te(s, take, missing)) for s in plan.stops
    ]
    stops += [writer_te.do_not_te(s).lstrip("- ") for s in plan.do_not_take]
    visits = [writer_te.follow_up_te(f, missing).lstrip("- ") for f in plan.follow_ups]
    visits += [writer_te.advice_te(x, missing) for x in plan.follow_up_notes]
    cont = writer_te.continue_te(plan.continue_previous) if plan.continue_previous else None
    advice = [
        (title, [writer_te.advice_te(x, missing) for x in items])
        for title, items in (
            (PT.DIET, plan.diet),
            (PT.ACTIVITY, plan.activity),
            (PT.WOUND, plan.wound_care),
            (PT.OTHER, plan.other_advice),
        )
    ]
    return warnings, stops, visits, cont, advice


def short_words(res: Result, lang: str) -> list[str]:
    """'mg: milligram (amount of medicine)' lines for the units and medicine forms the plan uses."""
    if lang == "te":
        text = writer_te.write_te(res.plan).split(PT.SHORT_WORDS_TITLE)[0]
        return [f"{a}: {PT.SHORT_WORDS[a]}" for a, _ in plain_en.short_words(text) if a in PT.SHORT_WORDS]
    if lang == "hi":
        text = res.line["translation"]["text"].split(P.SHORT_WORDS_TITLE)[0]
        return [f"{a}: {P.SHORT_WORDS[a]}" for a, _ in plain_en.short_words(text) if a in P.SHORT_WORDS]
    text = res.line["plain_text_en"].split(writer_en.LEGEND_TITLE)[0]
    return [f"{a}: {p}" for a, p in plain_en.short_words(text)]


def week_model(res: Result, lang: str) -> dict:
    rows = med_rows(res, lang)
    daily = [r for r in rows if not r.is_sos]
    sos = [r for r in rows if r.is_sos]
    return {
        "ui": UI[lang],
        "lang": lang,
        "patient": res.plan.patient_name or "",
        "hospital": writer_en.hospital_name(res.plan),
        "daily": daily,
        "sos": sos,
        "slot_header": slot_header(daily, lang),
        "days": list(range(1, WEEK_DAYS + 1)),
    }


def highlighted_source(res: Result) -> list[dict]:
    """Source lines for the review screen; medicine / stop lines are marked."""
    med_lines = {m.source_line.strip() for m in res.plan.medicines if m.source_line}
    stop_lines = {s.source_line.strip() for s in res.plan.stops + res.plan.do_not_take if s.source_line}
    sec = res.sections
    in_med = set()
    if sec is not None:
        for key in ("medications", "stop"):
            in_med |= {ln.no for ln in sec.get(key)}
    out = []
    for no, text in enumerate(res.text.split("\n")):
        t = text.strip()
        cls = "med" if t in med_lines else "stop" if t in stop_lines else "medsec" if no in in_med else ""
        out.append({"no": no + 1, "text": text, "cls": cls})
    return out


def remarks(res: Result) -> list[str]:
    """Information for the reviewer and the sheet; needs no tick (e.g. a test result not ready yet)."""
    return [sheet_notes.pending_en(x) for x in res.plan.pending_results]


def sample_model(res: Result, split: str) -> dict:
    """Everything the engine produced for one summary, for the /samples slider."""
    line, plan = res.line, res.plan
    cpl = line["care_plan"]
    return {
        "sid": plan.summary_id,
        "split": split,
        "template": plan.template or "",
        "patient": plan.patient_name or "",
        "source": highlighted_source(res),
        "medicines": cpl["medicines"],
        "stops": cpl["stop_medicines"],
        "follow_ups": cpl["follow_ups"],
        "continue_previous": cpl.get("continue_previous"),
        "n_advice": {k: len(cpl.get(k) or []) for k in ("warning_signs", "diet", "activity")},
        "checks": review_items(res),
        "remarks": remarks(res),
        "text_en": line["plain_text_en"],
        "text_hi": line["translation"]["text"],
        "grade": line["readability"]["score"],
    }
