"""A printable Hindi checking sheet for a person who reads Hindi well (the plan's 'Hindi speaker check').

Usage (repo root):
    python FULL_CODE/scripts/hindi_check_sheet.py                 # all 2,000 summaries, top 40 lines
    python FULL_CODE/scripts/hindi_check_sheet.py --top 60 --limit 200

Writes outputs/hindi_check/hindi_check_sheet.html (print it, A4) and hindi_check.csv (to type the answers in).
Part A: the words printed on every fridge sheet, and the audio's first and last sentence.
Part B: the Hindi lines families see most often, each as a real example with its English, counted over the
pack's fridge sheets. Numbers and medicine names count as blanks, so 'दिन में 2 बार' and 'दिन में 3 बार' are
one line to check. Nothing in the engine changes: corrections come back to us, and we put them in the phrase
bank by hand, with the checker's name in STATUS.md.
"""

from __future__ import annotations

import argparse
import csv
import html
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import _bootstrap  # noqa: F401

from app import views
from caresetu import config, speech_hi
from caresetu import phrases_hi as P
from caresetu.pipeline import process

_NUM_RE = re.compile(r"\d+(?:[.,/]\d+)*")
# the fridge-sheet words of views.UI that are printed or spoken (buttons of the app are left out)
SHEET_UI_KEYS = [
    "title", "warning", "medicines", "packet", "medicine", "how_much", "food", "how_long", "ask_time", "sos",
    "stop", "pending", "visits", "phone", "continue", "approved", "see_back", "back_title", "short_words",
    "week", "week_done", "this_week",
]  # fmt: skip
ADVICE_TITLES = [
    (P.DIET, "Food"),
    (P.ACTIVITY, "Activity"),
    (P.WOUND, "Wound care"),
    (P.OTHER, "Other advice"),
]


def fixed_lines() -> list[tuple[str, str, str]]:
    """Part A: (where, English, Hindi) for the words on every sheet and the audio's own sentences."""
    rows = [("sheet", views.UI["en"][k], views.UI["hi"][k]) for k in SHEET_UI_KEYS]
    rows += [
        ("sheet", en, hi) for en, hi in zip(views.FIXED_SLOTS["en"], views.FIXED_SLOTS["hi"], strict=True)
    ]
    rows += [("sheet (advice box)", en, hi) for hi, en in ADVICE_TITLES]
    rows += [("audio", speech_hi.INTRO_EN, speech_hi.INTRO), ("audio", speech_hi.OUTRO_EN, speech_hi.OUTRO)]
    return rows


def _blank(s: str, names: list[str]) -> str:
    for n in sorted({n for n in names if n}, key=len, reverse=True):
        s = s.replace(n, "[MED]")
    return _NUM_RE.sub("N", s).strip()


def sheet_pairs(res) -> list[tuple[str, str, str]]:
    """(part of the sheet, English, Hindi) for every changing line of one plan's fridge sheet. The English
    and Hindi sheets are built from the same plan items in the same order; a list whose lengths differ is
    left out."""
    hi, en = views.sheet_model(res, "hi"), views.sheet_model(res, "en")
    out: list[tuple[str, str, str]] = []

    def pair(part: str, a: list[str], b: list[str]) -> None:
        if len(a) == len(b):
            out.extend((part, x, y) for x, y in zip(a, b, strict=True))

    pair("danger sign", en["warnings"], hi["warnings"])
    pair("stop", en["stops"], hi["stops"])
    pair("visit", en["visits"], hi["visits"])
    pair("test not ready", en["pending"], hi["pending"])
    if en["continue_previous"] and hi["continue_previous"]:
        out.append(("earlier medicines", en["continue_previous"], hi["continue_previous"]))
    pair("advice", [x for _, it in en["advice"] for x in it], [x for _, it in hi["advice"] for x in it])
    if len(en["rows"]) == len(hi["rows"]):
        for e, h in zip(en["rows"], hi["rows"], strict=True):
            for part, f in (
                ("medicine: when", "when"),
                ("medicine: food", "food"),
                ("medicine: how long", "how_long"),
            ):
                if getattr(e, f) and getattr(h, f):
                    out.append((part, getattr(e, f), getattr(h, f)))
            pair("medicine: note", e.notes, h.notes)
    return out


def most_shown(texts: dict[str, str], top: int) -> tuple[list[dict], dict]:
    """Part B: the `top` most-shown Hindi lines (blanks for numbers and medicine names), with one real example
    each; and the counts (how many lines in all, how many the chosen ones cover)."""
    shown, sheets, example, part_of = Counter(), Counter(), {}, {}
    total = 0
    for sid, text in texts.items():
        res = process(sid, text)
        names = [r.name for r in views.med_rows(res, "en")] + [r.name for r in views.med_rows(res, "hi")]
        seen = set()
        for part, en, hi in sheet_pairs(res):
            key = _blank(hi, names)
            shown[key] += 1
            total += 1
            example.setdefault(key, (en, hi))
            part_of.setdefault(key, part)
            if key not in seen:
                sheets[key] += 1
                seen.add(key)
    chosen = [
        {"part": part_of[k], "en": example[k][0], "hi": example[k][1], "shown": n, "sheets": sheets[k]}
        for k, n in shown.most_common(top)
    ]
    covered = sum(c["shown"] for c in chosen)
    return chosen, {"summaries": len(texts), "lines": total, "distinct": len(shown), "covered": covered}


CSS = """
@font-face { font-family: "CS Devanagari"; src: url("{font}") format("woff2"); font-weight: 100 900; }
body { font-family: "CS Devanagari", "Segoe UI", "Nirmala UI", sans-serif; font-size: 11.5pt; margin: 0; }
h1 { font-size: 16pt; margin: 0 0 4px; } h2 { font-size: 13pt; margin: 14px 0 4px; }
p { margin: 3px 0; } .who td { padding: 4px 6px; } .muted { color: #555; font-size: 10.5pt; }
table.check { width: 100%; border-collapse: collapse; table-layout: fixed; }
table.check th, table.check td { border: 1px solid #999; padding: 3px 5px; vertical-align: top; }
table.check th { text-align: left; }
table.check th { background: #eef2f5; }
td.hi { font-weight: 500; font-size: 12.5pt; } td.box { text-align: center; font-size: 14pt; }
col.no { width: 3%; } col.en { width: 27%; } col.hi { width: 29%; } col.where { width: 9%; }
col.box { width: 5.5%; } col.fix { width: 15.5%; }
tr { break-inside: avoid; }
@page { size: A4 landscape; margin: 9mm; }
"""


def write_html(path: Path, fixed: list, lines: list, stats: dict) -> None:
    font = (_bootstrap.FULL_CODE / "app" / "static" / "fonts" / "NotoSansDevanagari.woff2").resolve().as_uri()
    e = html.escape
    pct = 100 * stats["covered"] / stats["lines"] if stats["lines"] else 0

    def table(rows: list[tuple], first: int) -> str:
        head = (
            "<tr><th>#</th><th>English (what it must say)</th><th>हिंदी (जाँचें)</th>"
            + "<th>where</th><th>सही<br>right</th><th>गलत<br>wrong</th><th>समझना मुश्किल<br>hard</th>"
            "<th>आपका सुधार / your correction</th></tr>"
        )
        body = "".join(
            f"<tr><td class='no'>{first + i}</td><td>{e(r[1])}</td><td class='hi' lang='hi'>{e(r[2])}</td>"
            + f"<td class='muted'>{e(r[0])}</td>"
            + "<td class='box'>☐</td><td class='box'>☐</td><td class='box'>☐</td><td class='fix'></td></tr>"
            for i, r in enumerate(rows)
        )
        cols = (
            "<colgroup><col class='no'><col class='en'><col class='hi'><col class='where'>"
            + ("<col class='box'>" * 3)
            + "<col class='fix'></colgroup>"
        )
        return f"<table class='check'>{cols}{head}{body}</table>"

    part_b = [(f"{c['part']} · {c['sheets']} sheets", c["en"], c["hi"]) for c in lines]
    doc = f"""<!DOCTYPE html><html lang="hi"><head><meta charset="utf-8">
<title>CareSetu - Hindi checking sheet</title><style>{CSS.replace("{font}", font)}</style></head><body>
<h1>CareSetu · हिंदी जाँच शीट (Hindi checking sheet)</h1>
<table class="who"><tr><td>जाँचने वाले का नाम (name): ______________________</td>
<td>तारीख़ (date): ____________</td></tr>
<tr><td colspan="2">हिंदी आपकी पहली भाषा है? (Is Hindi your first language?) ☐ हाँ yes ☐ नहीं no</td></tr></table>
<p lang="hi">कृपया हर हिंदी वाक्य पढ़ें और उसके अंग्रेज़ी वाक्य से मिलाएँ। सोचिए कि इसे 70 साल के बुज़ुर्ग या
8वीं कक्षा का बच्चा पढ़ेगा।</p>
<p lang="hi">• मतलब सही है और भाषा ठीक है: <b>सही</b> ☐ &nbsp;• मतलब अलग है, कोई बात छूटी या जुड़ी है, या कोई संख्या
अलग है: <b>गलत</b> ☐ और अपना वाक्य लिखें &nbsp;• मतलब सही पर भाषा कठिन या अटपटी है: <b>समझना मुश्किल</b>
☐ और आसान वाक्य लिखें।</p>
<p lang="hi">दवा के नाम अंग्रेज़ी में ही रहेंगे (पत्ते पर अंग्रेज़ी में छपे होते हैं)। N = कोई भी संख्या।</p>
<p class="muted">Read each Hindi line against its English. Tick one box. For "wrong" or "hard", write a better
Hindi line. Medicine names stay in English on purpose (the strip is printed in English).</p>
<h2>भाग A: हर शीट पर छपे शब्द (Part A: words on every sheet, and the audio's own sentences)</h2>
{table(fixed, 1)}
<h2>भाग B: सबसे ज़्यादा दिखने वाली {len(lines)} लाइनें (Part B: the {len(lines)} lines families see most)</h2>
<p class="muted">Counted over {stats["summaries"]} fridge sheets: these {len(lines)} lines are
{stats["covered"]:,} of the {stats["lines"]:,} changing lines shown ({pct:.0f}%),
out of {stats["distinct"]:,} different lines.
"N sheets" = on how many sheets it appears.</p>
{table(part_b, len(fixed) + 1)}
<p class="muted">Made {date.today().isoformat()} by FULL_CODE/scripts/hindi_check_sheet.py.
Return the filled sheet: corrections go into the Hindi phrase bank by hand, with your name in STATUS.md.</p>
</body></html>"""
    path.write_text(doc, encoding="utf-8")


def write_csv(path: Path, fixed: list, lines: list) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:  # -sig: Excel opens the Hindi correctly
        w = csv.writer(f)
        w.writerow(
            ["no", "part", "where", "sheets", "english", "hindi", "right", "wrong", "hard", "correction"]
        )
        for i, (where, en, hi) in enumerate(fixed, 1):
            w.writerow([i, "A", where, "", en, hi, "", "", "", ""])
        for i, c in enumerate(lines, len(fixed) + 1):
            w.writerow([i, "B", c["part"], c["sheets"], c["en"], c["hi"], "", "", "", ""])


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--top", type=int, default=40, help="how many of the most-shown lines (default 40)")
    ap.add_argument("--limit", type=int, default=0, help="only the first N summaries")
    ap.add_argument("--out", type=Path, default=config.OUTPUTS_DIR / "hindi_check")
    args = ap.parse_args()
    texts = config.load_summaries()
    if args.limit:
        texts = dict(list(texts.items())[: args.limit])
    fixed = fixed_lines()
    lines, stats = most_shown(texts, args.top)
    args.out.mkdir(parents=True, exist_ok=True)
    write_html(args.out / "hindi_check_sheet.html", fixed, lines, stats)
    write_csv(args.out / "hindi_check.csv", fixed, lines)
    pct = 100 * stats["covered"] / stats["lines"] if stats["lines"] else 0
    print(
        f"Part A: {len(fixed)} fixed lines · Part B: {len(lines)} lines = {pct:.1f}% "
        f"of the {stats['lines']:,} lines"
    )
    print(f"shown on {stats['summaries']} sheets ({stats['distinct']:,} different) -> {args.out}")


if __name__ == "__main__":
    main()
