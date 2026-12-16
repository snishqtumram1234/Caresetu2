# CareSetu 2.0 — discharge summary → faithful care plan (English + Hindi)

Zenith '26 · HC-02 · H2 "Discharge Summary to Care Plan".

CareSetu turns a plain-text hospital discharge summary into a care plan a patient can follow at home:
medicines (what, how much, when, how long), medicines to stop, warning signs, food, activity, wound care and
follow-up visits. It writes the plan in plain English and in Hindi, scores its readability, and prints a
one-page fridge sheet. A clinician reviews and approves every plan before it is printed.

**Faithfulness comes before fluency.** The engine is deterministic Python rules: no AI model, no API call,
nothing to download. Every medicine, dose, duration and date in the output comes from the summary itself.
When the engine is unsure, it says so on the review screen. It never guesses quietly.

## Results (official `evaluate.py`)

| Subset | PRIMARY score | Hard penalties | Hindi texts failing the checks |
|---|---|---|---|
| Official baseline, dev 200 | 0.5198 | 79 summaries | 200 |
| **CareSetu, dev 200** (build 150 + holdout 50) | **1.0000** | **0** | **0** |
| CareSetu, holdout 50 (never tuned on) | 1.0000 | 0 | 0 |

All 2,000 summaries: 0 crashes, 0 no-drop accounting alarms, English copy share ≤ 0.27 (limit 0.50),
Flesch-Kincaid grade 6.6 on average, and every Hindi text passes the official translation check by a wide margin.
`FULL_CODE/docs/SCORES.md` explains what these numbers do and do not mean.

## Repository layout

```
README.md                      this file
submission/H2_predictions.jsonl   the 300 test predictions (one JSON line per test id)
FULL_CODE/
  caresetu/      the engine (one function: caresetu.pipeline.process)
  scripts/       get_pack, make_submission, score_dev, check_all, failure_report, compare_fields, ...
  app/           FastAPI web app: clinician review, fridge sheet, week timetable
  tests/         pytest (pattern snippets, not whole summaries)
  docs/          STATUS, SCORES, DECISIONS, ASSUMPTIONS, RESPONSIBILITY, DEMO_SCRIPT, scorer + data notes
  requirements.txt, pyproject.toml
```

## Setup

Python 3.10 or newer. Run every command from the repository root.

```
python -m venv .venv
```
Windows: `.venv\Scripts\activate` · Linux / macOS: `source .venv/bin/activate`
```
python -m pip install -r FULL_CODE/requirements.txt
```

### Get the official pack

The pack is not committed. Unzip it into the **repository root**, so that `data/`, `evaluate.py`, `baseline/`
and `sample_submission.jsonl` sit next to `FULL_CODE/`. Keep our `README.md`: the pack's README becomes
`PACK_README.md`. The script below does exactly that:

```
python FULL_CODE/scripts/get_pack.py
```
If you already have the zip, run `python FULL_CODE/scripts/get_pack.py --zip H2_Discharge_Summary_to_Care_Plan.zip`.

## Run it

Regenerate the test submission (300 lines, validated against the official format and translation checks):
```
python FULL_CODE/scripts/make_submission.py
```

Score on dev with the official commands:
```
python FULL_CODE/scripts/make_submission.py --split dev --out dev_predictions.jsonl
python evaluate.py --submission dev_predictions.jsonl --truth data/dev_fact_key.jsonl
python -m json.tool score.json
```

Our own checks:
```
python -m pytest -q FULL_CODE/tests
python FULL_CODE/scripts/score_dev.py --subset all --no-record
python FULL_CODE/scripts/check_all.py
```
`score_dev.py` scores the build / holdout / all dev subsets. `check_all.py` runs all 2,000 summaries and reports
crashes, accounting alarms, copy share, foreign drug names and the Hindi checks (about 3 minutes).

### Web app

```
cd FULL_CODE
python -m uvicorn app.main:app --port 8000
```
Open http://localhost:8000. Pick a summary id or paste a summary. The review screen shows the source and the
plan side by side. Tick each flagged item and the final check box, and the fridge sheet unlocks in Hindi or
English, with "Print / Save as PDF" and "Listen" (the browser reads the plan aloud). The week page gives a 7-day
tick timetable.

## How it works

```
summary.txt ─► normalize ─► sections ─► find_meds ─► fields ─► advice / follow-ups
                                              │                       │
                                              └──► no-drop accounting ◄┘
                                                          │
                    care_plan (scorer-safe strings) ─► writer_en ─► writer_hi ─► readability
                                                          │
                                   self-check (official scorer rules) ─► one JSON line
```

- **sections**: recognises the five summary styles of the pack by their headings.
- **find_meds**: reads medicines only from the discharge-medication section. Hospital-only drugs are never
  take-home medicines. STOP lines go only to the stop list. "Continue previous medicines for X" is repeated
  as written and never expanded into drug names.
- **fields**: dose (mg, mcg, IU, units, ml, puffs, drops, half tablets, brand numbers such as `Pan 40`),
  frequency and slot pattern, timing, duration (`x 5/7` → 5 days), tapers, split insulin, SOS with daily maximum.
- **accounting**: every line of the medication section must be used exactly once, and every reference drug
  mentioned anywhere gets a label. Anything left over raises an alarm.
- **writer_en / writer_hi**: plain-language templates. Advice lines are reworded by phrase rules plus the
  official glossary. Hindi comes from a phrase bank that keeps drug names, doses and digits in Latin script
  and dates as YYYY-MM-DD. A line the bank does not know is kept, inside a Hindi frame, and flagged.
- **selfcheck**: runs the official scorer's own format, copy-share and translation checks on every line.

## Limitations

- The rules are fitted to the five summary styles and the closed advice vocabulary of this synthetic pack.
  A new hospital format needs new section and phrase rules. Unknown lines are flagged, never dropped.
- Hindi is a phrase bank, not open translation. It covers every advice sentence in the 2,000 summaries;
  anything new is shown in English inside a Hindi frame for a human to translate.
- Approvals in the web app live in memory: it is a demo and review tool for synthetic data, with no login
  and no database.
- Not medical advice. Every plan must be checked by the treating clinician (see
  `FULL_CODE/docs/RESPONSIBILITY.md`).

More: `FULL_CODE/docs/ASSUMPTIONS.md`, `RESPONSIBILITY.md`, `DEMO_SCRIPT.md`, `DECISIONS.md`, `STATUS.md`.
The build rules and work plan we followed are in `FULL_CODE/docs/build/` (CLAUDE.md, ROADMAP.md).
