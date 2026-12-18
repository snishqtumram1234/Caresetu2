"""The second Telugu checking sheet: every line of the draft Telugu phrase bank that the first sheet did not hold.

Usage (repo root):
    python FULL_CODE/scripts/telugu_check_sheet.py              # diagnosis examples from all 2,000 summaries
    python FULL_CODE/scripts/telugu_check_sheet.py --limit 200

Writes outputs/telugu_check/telugu_check_sheet_2.html (print it, A4) and telugu_check_2.csv.
Part A: the 4 lines changed after the first sheet. Part B: sentence patterns (N = any number).
Part C: medicines. Part D: hospital visits and tests. Part E: advice and danger signs not on the first sheet.
Part F: the reasons for admission, each as a real diagnosis line from the pack. Part G: words and units.
Nothing in the engine changes: corrections come back to us and go into caresetu/phrases_te.py by hand,
with the checker's name in STATUS.md.
"""

from __future__ import annotations

import argparse
import csv
import html
import re
import sys
from datetime import date
from pathlib import Path

import _bootstrap  # noqa: F401

from app import views
from caresetu import config, plain_en
from caresetu import phrases_te as T
from caresetu.pipeline import process
from caresetu.writer_hi import diag_text

# English of the 72 lines on the first Telugu sheet (2026-12-17): left out here, already checked there
FIRST_SHEET = {
    "Fever higher than 100.4 F (38 C)", "Keep the wound clean and dry", "Do not lift more than 5 kg for 4 weeks",
    "Slowly walk a little more each day as much as you are comfortable with",
    "Food for diabetes: no sugar, sweets, jaggery, honey, fruit juice", "Heart beating fast or unevenly",
    "Shortness of breath or trouble breathing", "Walk around the house many times a day",
    "Redness, swelling, pus or fluid coming out from the wound", "Blood sugar higher than 300 mg/dl two times",
    "Eat small meals often; never miss a meal", "Shortness of breath, trouble breathing",
    "Bleeding from anywhere (gums, urine, black or red stool, blood in vomit)",
    "Do not smoke or use tobacco in any form", "Feed the baby only breast milk for 6 months",
    "Always keep sugar or glucose with you", "Wound redness, swelling, pus or fluid coming out",
    "Lips or fingertips turning blue, too much sleepiness or confusion",
    "Eat your normal food, as much as you are comfortable with",
    "You may bathe after 48 hours; gently dry the wound by patting with a clean cloth",
    "Change the injection spot each time (belly or thigh); keep insulin in the fridge, not in the freezer",
    "Look at your feet every day, always wear footwear and never walk barefoot",
    "A painful, red, hard lump in the breast with fever",
    "Get the baby's vaccines on the dates in the vaccine card",
    "Pain in the calf or a swollen leg (could be a blood clot in a leg vein)",
    "Less than 5 g of salt a day; keep away from pickle, papad or namkeen",
    "Do not stop your blood thinners on your own, even for dental work or small procedures, without asking "
    "the heart doctor",
}  # fmt: skip
FIRST_SHEET_UI = {
    "title", "warning", "medicines", "packet", "medicine", "how_much", "food", "ask_time", "sos", "stop",
    "pending", "phone", "continue", "approved", "see_back", "back_title", "short_words", "week", "week_done",
    "this_week",
}  # fmt: skip

CHANGED = [  # (sheet-1 line, English, sheet-1 Telugu, new Telugu, why)
    (46, "Heart beating fast or unevenly", "గుండె వేగంగా లేదా క్రమం తప్పకుండా కొట్టుకోవడం",
     T._ADVICE["Heart beating fast or unevenly"], "క్రమం తప్పకుండా = regularly (the opposite)"),
    (8, "How long", "ఎన్ని రోజులు", T.UI["how_long"], "also weeks, months, lifelong"),
    (13, "Next hospital visits", "తదుపరి ఆసుపత్రి సందర్శనలు", T.UI["visits"], "plainer words"),
    (37, "till next review", "తదుపరి పరీక్ష (review) వరకు కొనసాగించండి", T.DUR_REVIEW, "పరీక్ష reads as test/exam"),
]  # fmt: skip


def _n(s: str) -> str:
    return s.replace("{n}", "N").replace("{unit}", "[tablets]").replace("{name}", "[MEDICINE]")


def pattern_rows() -> list[tuple[str, str, str]]:
    rows = [("heading", en, te) for en, te in [
        ("My care plan", T.TITLE), ("Name", T.NAME), ("Age", T.AGE), ("Date you went home", T.WENT_HOME),
        ("Why you were admitted", T.WHY), ("You were treated in the [Cardiology] department for:",
         T.TREATED_BY.replace("{dept}", T.DEPARTMENTS["cardiology"])),
        ("Your medicines (take exactly as written)", T.MEDICINES),
        ("No new medicine is written for home.", T.NO_MEDICINES), ("When to come back to hospital", T.VISITS),
        ("In an emergency go to the casualty of [hospital] (open day and night).",
         T.EMERGENCY.replace("{hosp}", T.HOSPITALS["Chandrapuri District Hospital"])),
        ("In an emergency go to the hospital casualty at once.", T.EMERGENCY_GENERIC),
        ("This plan is made from your discharge summary. Show it to your doctor at every check-up.", T.SHOW),
        ("What it is for", T.PURPOSE), ("Bring with you", T.BRING), ("Reason", T.REASON),
        ("Follow this advice of the doctor (written in English; ask the doctor or nurse to explain)",
         T.FALLBACK),
    ]]  # fmt: skip
    freq_en = {"OD": "once a day", "BD": "twice a day", "TDS": "three times a day", "QID": "four times a day",
               "HS": "once a day at bedtime", "WEEKLY": "once a week", "SOS": "only when needed"}  # fmt: skip
    rows += [("medicine: when", freq_en[k], v) for k, v in T.FREQ.items() if k not in ("BD", "HS")]
    rows += [("medicine: food", k.replace("_", " "), v) for k, v in T.TIMING.items()
             if k not in ("after_food", "after_dinner", "empty_stomach")]  # fmt: skip
    rows += [
        ("medicine: slot", en, te)
        for en, te in zip(
            ["before breakfast", "before lunch", "before dinner", "at bedtime"], T.SLOT_MEALS, strict=True
        )
    ]
    rows += [
        ("medicine: how long", "N days", _n(T.DUR_DAYS)),
        ("medicine: how long", "N weeks", _n(T.DUR_WEEKS)),
        ("medicine: how long", "N months", _n(T.DUR_MONTHS)),
        ("medicine: how long", "N years", _n(T.DUR_YEARS)),
    ]
    rows += [("medicine: how long", f"1 {u[:-1]}", v) for u, v in T.DUR_ONE.items()]
    rows += [("medicine: how much", f"1 {w[:-1]} / 2 {w}", f"1 {T.FORM_WORD[w]} / 2 {T.FORM_WORD_PLURAL[w]}")
             for w in T.FORM_WORD]  # fmt: skip
    rows += [
        ("medicine: verb", "take", T.TAKE),
        ("medicine: verb", "put under the tongue (let it melt)", T.SL_VERB),
    ]
    rows += [("medicine: verb", k, v) for k, v in T.VERB.items() if k != "rotacap"]
    rows += [("medicine", en, _n(te)) for en, te in [
        ("then", T.THEN), ("then stop.", T.THEN_STOP),
        ("Do not take more than N times in a day.", T.MAX_DOSES),
        ("Do not take more than N [tablets] in a day.", T.MAX_UNITS),
        ("lifelong (do not stop on your own)", T.DUR_LIFELONG),
        ("Strength on the pack: N mg", T.STRENGTH_NOTE.replace("{s}", "N mg")),
        ("Stop taking [MEDICINE]. Do not take it at all now.", T.STOP_LINE),
        ("Stop the old N mg dose: [MEDICINE]. Do not take it at all now.",
         T.STOP_OLD_DOSE.replace("{strength}", "N mg")),
        ("Do not take [MEDICINE]. Ask your doctor before taking it again.", T.DO_NOT_TAKE),
        ("Now [MEDICINE] is given instead", T.SWITCHED.replace("{new}", "[MEDICINE]")),
        ("Keep taking your earlier [blood pressure] medicines as before; do not change them.",
         T.CONTINUE.replace("{what}", T.CONDITIONS["htn"])),
        ("Keep taking your earlier medicines as before; do not change them.", T.CONTINUE_GENERIC),
        ("The full dose-reduction plan could not be read: follow the plan in your discharge summary and ask "
         "your doctor before changing the dose.", T.TAPER_UNCLEAR),
    ]]  # fmt: skip
    rows += [("medicine: earlier medicines for", k.upper(), v) for k, v in T.CONDITIONS.items()]
    return rows


def table_rows(name: str, where: str, seen: set[str]) -> list[tuple[str, str, str]]:
    rows = []
    for en, te in getattr(T, name).items():
        if en in FIRST_SHEET or te in seen:
            continue
        seen.add(te)
        rows.append((where, en, te))
    return rows


def diagnosis_rows(texts: dict[str, str]) -> tuple[list[tuple[str, str, str]], int, int]:
    """One row per distinct diagnosis line (dates and numbers count as blanks). Lines no rule changes stay
    in English on the sheet, as in Hindi, and are counted, not listed."""
    shown: dict[str, tuple[str, str, int]] = {}
    untouched = total = 0
    for sid, text in texts.items():
        diag = process(sid, text).plan.diagnosis or []
        for d in [diag] if isinstance(diag, str) else diag:
            if not d.strip():
                continue
            total += 1
            d = diag_text(d)
            te = plain_en.apply_rules(d, T.DIAG_COMPILED)
            if te == d:
                untouched += 1
                continue
            k = re.sub(r"\d+", "N", d)
            en0, te0, n = shown.get(k, (d, te, 0))
            shown[k] = (en0, te0, n + 1)
    rows = [(f"diagnosis · {n} sheets", en, te) for en, te, n in sorted(shown.values(), key=lambda x: -x[2])]
    return rows, untouched, total


def other_rows() -> list[tuple[str, str, str]]:
    rows = [("screen", views.UI["en"][k], v) for k, v in T.UI.items() if k not in FIRST_SHEET_UI]
    rows += [("department", k, v) for k, v in T.DEPARTMENTS.items() if k not in ("obg", "medicine")]
    rows += [("short word", k, v) for k, v in T.SHORT_WORDS.items() if k != "XL"]
    rows += [("visit word", k, v) for k, v in T.GLOSS_TE.items()]
    rows += [
        ("months", "January ... December", ", ".join(T.MONTHS)),
        ("days", "Monday ... Sunday", ", ".join(T.DAYS)),
    ]
    nums = [0, 1, 7, 11, 15, 19, 21, 38, 45, 60, 99, 100, 150, 300, 325, 1000, 2500]
    rows += [("spoken number (audio)", str(n), T.int_words(n)) for n in nums]
    rows += [
        ("spoken number (audio)", "0.5 / 1.5 / 2.5", " / ".join(T.HALF.values())),
        ("spoken number (audio)", "100.4", f"{T.int_words(100)} {T.POINT} {T.ONES[4]}"),
    ]
    rows += [("audio", "This is your medicines and care plan. A doctor or nurse has checked and approved it.",
              T.SPEECH_INTRO)]  # fmt: skip
    return rows


CSS = """
body { font-family: "Nirmala UI", "Gautami", "Noto Sans Telugu", "Segoe UI", sans-serif; font-size: 11pt; margin: 0; }
h1 { font-size: 16pt; margin: 0 0 4px; } h2 { font-size: 13pt; margin: 14px 0 4px; break-after: avoid; }
p { margin: 4px 0; } .muted { color: #555; font-size: 9.5pt; }
table.who td { padding: 4px 12px 4px 0; }
table.check { border-collapse: collapse; width: 100%; table-layout: fixed; }
table.check th, table.check td { border: 1px solid #999; padding: 4px 5px; vertical-align: top; }
table.check th { background: #eef2f6; font-size: 9pt; text-align: left; }
tr { break-inside: avoid; }
col.no { width: 5%; } col.en { width: 25%; } col.te { width: 30%; } col.where { width: 11%; }
col.box { width: 7%; } col.fix { width: 11%; }
td.no, td.box { text-align: center; } td.where { color: #555; font-size: 9pt; }
td.old { color: #8a1c1c; text-decoration: line-through; }
@page { size: A4; margin: 12mm; }
"""


def write_html(path: Path, parts: list[tuple[str, list]], untouched: int, total: int) -> int:
    e = html.escape
    head = (
        "<tr><th>#</th><th>English (what it must say)</th><th>తెలుగు (తనిఖీ చేయండి)</th><th>where</th>"
        "<th>సరైనది<br>right</th><th>తప్పు<br>wrong</th><th>కష్టం<br>hard</th><th>మీ సవరణ / your correction</th></tr>"
    )
    cols = "<colgroup><col class='no'><col class='en'><col class='te'><col class='where'>" + (
        "<col class='box'>" * 3) + "<col class='fix'></colgroup>"  # fmt: skip
    n = 0
    body = []
    for title, rows in parts:
        trs = []
        for r in rows:
            n += 1
            trs.append(
                f"<tr><td class='no'>{n}</td><td>{e(r[1])}</td><td lang='te'>{e(r[2])}</td>"
                f"<td class='where'>{e(r[0])}</td><td class='box'>☐</td><td class='box'>☐</td>"
                "<td class='box'>☐</td><td></td></tr>"
            )
        body.append(f"<h2>{e(title)}</h2><table class='check'>{cols}{head}{''.join(trs)}</table>")
    changed = "".join(
        f"<tr><td class='no'>{line}</td><td>{e(en)}</td><td lang='te' class='old'>{e(old)}</td>"
        f"<td lang='te'>{e(new)}</td><td class='where'>{e(why)}</td><td class='box'>☐</td><td class='box'>☐</td></tr>"
        for line, en, old, new, why in CHANGED
    )
    doc = f"""<!DOCTYPE html><html lang="te"><head><meta charset="utf-8">
<title>CareSetu - Telugu checking sheet 2</title><style>{CSS}</style></head><body>
<h1>CareSetu తెలుగు తనిఖీ పత్రం 2 (Telugu checking sheet 2)</h1>
<table class="who"><tr><td>తనిఖీ చేసేవారి పేరు (name): ______________________</td><td>తేదీ (date): ____________</td></tr>
<tr><td colspan="2">తెలుగు మీ మొదటి భాషేనా? (Is Telugu your first language?) ☐ అవును (yes) ☐ కాదు (no)</td></tr></table>
<p lang="te">దయచేసి ప్రతి తెలుగు వాక్యాన్ని చదివి, దాని పక్కన ఉన్న ఇంగ్లీష్ వాక్యంతో సరిపోల్చండి. దీనిని 70 ఏళ్ల వృద్ధుడు
లేదా 8వ తరగతి విద్యార్థి చదువుతారని ఊహించుకోండి. అర్థం సరిగ్గా ఉండి భాష బాగుంటే: <b>సరైనది</b>. అర్థం వేరుగా ఉన్నా,
ఏదైనా మిస్ అయినా, అదనంగా చేరినా, లేదా ఏదైనా సంఖ్య వేరుగా ఉన్నా: <b>తప్పు</b>, మరియు మీ వాక్యం రాయండి. అర్థం సరిగ్గా
ఉన్నా భాష కష్టంగా ఉంటే: <b>కష్టం</b>, మరియు సులభమైన వాక్యం రాయండి. మందుల పేర్లు ఇంగ్లీష్‌లోనే ఉంటాయి. N = ఏదైనా సంఖ్య.</p>
<p class="muted">Read each Telugu line against its English and tick one box; for "wrong" or "hard", write a better
line. This sheet holds the lines that were not on sheet 1 (made 2026-12-17). Nothing here is used on a patient's
sheet until it is checked.</p>
<h2>భాగం A: మొదటి పత్రం తర్వాత మార్చిన 4 వాక్యాలు (Part A: 4 lines changed after sheet 1)</h2>
<table class='check'><colgroup><col class='no'><col class='en'><col class='te'><col class='te'><col class='where'>
<col class='box'><col class='box'></colgroup><tr><th>sheet 1 #</th><th>English</th><th>sheet 1 (old)</th>
<th>new</th><th>why</th><th>new is right</th><th>keep old</th></tr>{changed}</table>
{"".join(body)}
<p class="muted">Part F: {total:,} diagnosis lines on the pack's sheets; {untouched:,} match no rule and stay in
English with a note for the reviewer (as in Hindi). Made {date.today().isoformat()} by
FULL_CODE/scripts/telugu_check_sheet.py from caresetu/phrases_te.py. Return the filled sheet: corrections go into
the Telugu phrase bank by hand, with your name in STATUS.md.</p>
</body></html>"""
    path.write_text(doc, encoding="utf-8")
    return n


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=0, help="only the first N summaries (diagnosis examples)")
    ap.add_argument("--out", type=Path, default=config.OUTPUTS_DIR / "telugu_check")
    args = ap.parse_args()
    texts = config.load_summaries()
    if args.limit:
        texts = dict(list(texts.items())[: args.limit])
    seen: set[str] = set()
    diag, untouched, total = diagnosis_rows(texts)
    parts = [
        ("భాగం B: వాక్య నమూనాలు (Part B: sentence patterns)", pattern_rows()),
        ("భాగం C: మందులు (Part C: medicines - what each is for, why stopped, when needed)",
         table_rows("PURPOSES", "medicine: what for", seen) + table_rows("STOP_REASONS", "stop: why", seen)
         + table_rows("SOS_FOR", "only when needed", seen)),
        ("భాగం D: ఆసుపత్రి సందర్శనలు మరియు పరీక్షలు (Part D: visits and tests)",
         table_rows("PLACES", "visit: where", seen) + table_rows("PURPOSES_FU", "visit: what for", seen)
         + table_rows("TESTS", "test", seen)),
        ("భాగం E: సలహాలు మరియు ప్రమాద సంకేతాలు (Part E: advice and danger signs not on sheet 1)",
         table_rows("_ADVICE", "advice / danger sign", seen)),
        ("భాగం F: ఆసుపత్రిలో చేర్చడానికి కారణం (Part F: why you were admitted - real lines from the pack)", diag),
        ("భాగం G: పదాలు, యూనిట్లు, సంఖ్యలు (Part G: words, units, spoken numbers)", other_rows()),
    ]  # fmt: skip
    args.out.mkdir(parents=True, exist_ok=True)
    n = write_html(args.out / "telugu_check_sheet_2.html", parts, untouched, total)
    with open(args.out / "telugu_check_2.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["no", "part", "where", "english", "telugu", "right", "wrong", "hard", "correction"])
        for line, en, old, new, why in CHANGED:
            w.writerow([f"A{line}", "A", why, en, f"{old} -> {new}", "", "", "", ""])
        i = 0
        for title, rows in parts:
            for where, en, te in rows:
                i += 1
                w.writerow([i, title.split("(Part ")[1][0], where, en, te, "", "", "", ""])
    print(
        "lines to check: "
        + " · ".join(f"{t.split('(Part ')[1][0]} {len(r)}" for t, r in parts)
        + f" · total {n}"
    )
    print(
        f"diagnosis lines: {total:,}; changed by a rule {total - untouched:,}; left in English {untouched:,}"
    )
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
