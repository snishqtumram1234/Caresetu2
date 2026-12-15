"""Inventory of the 2,000 summaries: headings, medication layouts, date formats, durations, drug prefixes.

Usage (repo root):  python FULL_CODE/scripts/inventory.py
Writes outputs/inventory.json and prints a short summary.
"""

from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = ROOT / "outputs" / "inventory.json"

MED_HEADINGS = [
    "DISCHARGE MEDICATIONS",
    "Medications at Discharge",
    "Rx on discharge",
    "ADV ON DISCHARGE",
    "TREATMENT ADVISED ON DISCHARGE",
]

DATE_FAMILIES = {
    "dd/mm/yyyy": r"\b\d{1,2}/\d{1,2}/\d{4}\b",
    "dd-mm-yyyy": r"\b\d{1,2}-\d{1,2}-\d{4}\b",
    "dd.mm.yyyy": r"\b\d{1,2}\.\d{1,2}\.\d{4}\b",
    "dd/mm/yy": r"\b\d{1,2}/\d{1,2}/\d{2}\b(?!/)",
    "dd-Mon-yy": r"\b\d{1,2}-[A-Z][a-z]{2}-\d{2}\b",
    "dd-Mon-yyyy": r"\b\d{1,2}-[A-Z][a-z]{2}-\d{4}\b",
    "ddth Month yyyy": r"\b\d{1,2}(?:st|nd|rd|th) [A-Z][a-z]+,? \d{4}\b",
    "dd Month yyyy": r"\b\d{1,2} [A-Z][a-z]+,? \d{4}\b",
    "Month dd, yyyy": r"\b[A-Z][a-z]+ \d{1,2}, \d{4}\b",
    "yyyy-mm-dd": r"\b\d{4}-\d{2}-\d{2}\b",
}

DURATION_FAMILIES = {
    "x N/7": r"\bx\s*\d+\s*/\s*7\b",
    "x N/52": r"\bx\s*\d+\s*/\s*52\b",
    "x N/12": r"\bx\s*\d+\s*/\s*12\b",
    "N days": r"\b\d+\s*days?\b",
    "N weeks": r"\b\d+\s*(?:weeks?|wks?)\b",
    "N months": r"\b\d+\s*months?\b",
    "N years": r"\b\d+\s*(?:years?|yrs?)\b",
    "till review": r"(?i)\b(?:till|until)\b[^\n|]{0,20}\b(?:review|visit|follow)",
    "lifelong": r"(?i)life\s*-?\s*long|for life|lifetime",
}

PREFIX_RE = re.compile(
    r"(?<![A-Za-z])(Tab\.|Tablet|T\.|Cap\.|Capsule|C\.|Inj\.|Injection|Syp\.|Syrup|Inh\.|Inhaler|MDI|Rotacap|"
    r"Oint\.|Ointment|E/D|Eye drops?|Drops|Sachet|Neb\.|Gel|Cream|Supp\.)\s"
)
SLOT_RE = re.compile(r"(?<![\d/.])[\d½¼¾.]+\s*-\s*[\d½¼¾.]+\s*-\s*[\d½¼¾.]+(?:\s*-\s*[\d½¼¾.]+)?(?![\d/])")


def load_summaries() -> dict[str, str]:
    out = {}
    with open(DATA / "summaries.jsonl", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            out[rec["summary_id"]] = rec["text"]
    return out


def med_section(text: str) -> tuple[str | None, list[str]]:
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        for h in MED_HEADINGS:
            if ln.strip().startswith(h):
                body = []
                for ln2 in lines[i + 1 :]:
                    if not ln2.strip():
                        if body:
                            # a blank line may separate the STOP block; keep going while lines look like meds
                            continue
                        continue
                    if re.match(r"^[A-Za-z][^|•\-*]*[:\-]\s*$", ln2.strip()) and not ln2.startswith(" "):
                        break
                    body.append(ln2)
                return h, body
    return None, []


def layout(body: list[str]) -> str:
    rows = [b for b in body if b.strip()]
    if any(b.lstrip().startswith("|") for b in rows):
        return "table"
    numbered = sum(bool(re.match(r"\s*\d+[.)]\s", b)) for b in rows)
    bullets = sum(bool(re.match(r"\s*[-•*]\s", b)) for b in rows)
    slots = sum(bool(SLOT_RE.search(b)) for b in rows)
    kind = "numbered" if numbered >= bullets else "bullets"
    if slots and slots >= len(rows) // 2:
        return kind + "+slots"
    return kind


def main() -> None:
    sums = load_summaries()
    inv: dict = {
        "n_summaries": len(sums),
        "med_heading": collections.Counter(),
        "layout": collections.Counter(),
        "heading_by_layout": collections.Counter(),
        "date_formats": collections.Counter(),
        "duration_notations": collections.Counter(),
        "drug_prefixes": collections.Counter(),
        "stop_lines": 0,
        "continue_previous": 0,
        "missing_med_section": [],
        "nonascii_chars": collections.Counter(),
    }
    for sid, text in sums.items():
        h, body = med_section(text)
        if h is None:
            inv["missing_med_section"].append(sid)
            continue
        inv["med_heading"][h] += 1
        lay = layout(body)
        inv["layout"][lay] += 1
        inv["heading_by_layout"][f"{h} | {lay}"] += 1
        for name, pat in DATE_FAMILIES.items():
            n = len(re.findall(pat, text))
            if n:
                inv["date_formats"][name] += n
        btxt = "\n".join(body)
        for name, pat in DURATION_FAMILIES.items():
            n = len(re.findall(pat, btxt))
            if n:
                inv["duration_notations"][name] += n
        for m in PREFIX_RE.finditer(btxt):
            inv["drug_prefixes"][m.group(1)] += 1
        inv["stop_lines"] += sum(bool(re.search(r"\bstop\b", b, re.I)) for b in body)
        cont = re.search(r"(?i)continue (?:all )?(?:previous|prior|old|his|her)", text)
        inv["continue_previous"] += bool(cont)
        for ch in text:
            if ord(ch) > 127:
                inv["nonascii_chars"][f"U+{ord(ch):04X} {ch}"] += 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    serial = {k: (dict(v.most_common()) if isinstance(v, collections.Counter) else v) for k, v in inv.items()}
    OUT.write_text(json.dumps(serial, indent=2, ensure_ascii=False), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for k, v in serial.items():
        print(k, ":", v if not isinstance(v, list) else f"{len(v)} {v[:5]}")
    print(f"written {OUT}")


if __name__ == "__main__":
    main()
