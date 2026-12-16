# CLAUDE.md — CareSetu 2.0 (Zenith '26 · HC-02 · TEAM BHEEM)

This file is the law for this repository. ROADMAP.md is the work order.
Read both completely at the start of every session.

---

## 0. Autonomy protocol (read first, follow exactly)

You work **unattended**. The user is not available.

1. **Never ask the user anything.** Decide using this file, ROADMAP.md and the
   official pack. Write every non-obvious decision to
   `FULL_CODE/docs/DECISIONS.md` (date · chunk · decision · reason).
2. **Work strictly in ROADMAP order.** Open ROADMAP.md, find the first chunk not
   ticked `[x]`, do only that chunk, verify it, commit (local only, **never push**),
   tick it, then go on to the next chunk. Continue until every chunk is ticked or you are blocked.
3. **Blocked?** (download fails, a package won't install, a target
   can't be reached.) Try the fallback written in the chunk **once**. If still
   blocked, write a `BLOCKED` entry in `FULL_CODE/docs/STATUS.md` (what, why,
   what the user must do), then continue with the next chunk that does not depend
   on it. **Never repeat the same failing action more than 3 times.**
4. **Fix loops are capped.** When a chunk has a score target, do at most the
   number of fix rounds the chunk allows. If the target is still missed, record
   the numbers and the top remaining failure types in STATUS.md and move on.
5. **Status report.** At the end of every chunk, update `FULL_CODE/docs/STATUS.md`:
   chunk · what was done · scores · tests · open issues · next chunk.
   This is the first thing the user reads in the morning. Keep it short and true.
6. **Do not build anything that is not in ROADMAP.md.** Explicitly forbidden:
   LLM / AI API calls, GLiNER, Med7, spaCy models, OCR, PDF parsing of inputs,
   databases (SQLite, Supabase…), React / Node frontends, Docker, auth/logins.
   Inputs are plain `.txt` summaries; the pipeline is deterministic Python rules.
7. **Never hard-code a summary id, a patient name or a whole sentence from one
   summary to make a test pass.** Every fix must be a general rule (a pattern,
   a table entry, a mapping) and must come with a unit test written as a
   pattern, not as a copy of one file.
8. **Never edit the official pack files** (`data/`, `evaluate.py`, `baseline/`,
   `sample_submission.jsonl`, `PACK_README.md`). Read only.
9. **Never weaken a test or a check to make it pass.** Fix the code instead.
10. Be honest in STATUS.md. A smaller true number beats a big claimed one.

---

## 1. The task in one paragraph

Turn each synthetic discharge summary (plain `.txt`, fictional "Chandrapuri
District Hospital") into a faithful, plain-language care plan: medicines
(what, how much, when, how long), stop list, warning signs, diet, activity,
follow-up appointments — in English **and Hindi** (`hi`), plus a readability
score, plus a one-page fridge sheet in a web app. **Never add, drop or change a
medical instruction.** Faithfulness beats fluency.

### Official data (the pack)

Download: `https://www.zenith2k26.tech/packs/H2_Discharge_Summary_to_Care_Plan.zip`
We build **inside the pack folder**, as the official instructions allow: the zip is
extracted into the **repository root**, so every path is exactly the official one.
The pack's own README.md is renamed to `PACK_README.md`. All pack files are git-ignored,
so a fresh clone holds only our files. Expected contents (confirm in Chunk 1):
- `data/summaries/<summary_id>.txt` (2,000) and `data/summaries.jsonl`
- `data/splits.csv` — test 300 (hidden keys), dev 200 (public keys), unlabelled 1,500
- `data/test_ids.csv`, `data/dev_ids.csv`
- `data/dev_fact_key.jsonl` — answer keys for dev (same format as hidden test key)
- `data/drug_reference.csv` — 81 drugs: generic_name, common_brands (`;`-separated),
  dose_forms, typical_strengths, drug_class, plain_language_purpose, also_known_as,
  used_at_discharge (`no` = hospital-only, must NEVER be a take-home medicine)
- `data/abbreviation_glossary.csv` — 257 rows: abbreviation, expansion, plain_language, category
- `data/gold_examples/` — 50 reference plans (from dev) that score 1.0
  (`<summary_id>/source_summary.txt, care_plan_en.txt, care_plan_hi.txt, care_plan.json`,
  plus `gold_examples.jsonl`, `index.csv`)
- `sample_submission.jsonl`, `evaluate.py`, `baseline/baseline.py` (repo root)

Official commands (run from the repo root, exactly as in the instructions):
```
python baseline/baseline.py --split dev --out dev_predictions.jsonl
python evaluate.py --submission dev_predictions.jsonl --truth data/dev_fact_key.jsonl
python -m json.tool score.json
```

### How we are scored (evaluate.py)

Per summary: `score = 0.80 × max(0, structured − penalties) + 0.20 × text`, averaged.

Structured part weights: medicine recall 0.30 · dose exactness 0.20 ·
frequency 0.15 · duration 0.10 · follow-up date recall 0.15 · stop recall 0.10.

**Hard penalties, −1 each** (one penalty wipes out the 80% share):
1. a dropped source medicine;
2. a matched medicine with an altered **or missing** dose;
3. an invented medicine (incl. a hospital-only drug, or a STOPPED medicine listed as "take");
4. a `stop_medicines` entry that is not a source STOP instruction;
5. an invented follow-up date.

Name matching: generic, brand (via drug_reference), alias, or difflib ratio ≥ 0.88.
An entry is **invented** if its name also mentions another drug that is not a source
medicine, or if it is a second entry for the same medicine (except taper / split insulin).

Text part (English `plain_text_en` and `translation.text`, 0.5 each): coverage of
every medicine name **with its dose number within 200 characters after the name**
(no other amount of the same unit between the name and the end of that line / next
drug / 200 chars; a count of "1" tablet/capsule/puff/drop is always allowed) and
every follow-up date; −0.25 per drug name that is not in the source.
A language text scores **0** if more than 50% of its words are in runs of ≥4 words
copied from the source. The translation scores 0 unless: ≥50% of letters are
Devanagari; ≤35% foreign words; no native word >15% of native words; length
0.4–3.0× the English; ≥3 different Hindi function words (है, और, के, में, लें, दिन…).
In the translation, **drug names, doses and numbers stay in Latin script with
Western digits; dates as YYYY-MM-DD**.

Judging rubric (score is only 20%): framing 20 · technical soundness 25 ·
hidden-test score 20 · fridge-sheet usability 15 · responsibility 15 · demo 5.
Responsibility: clinician-assisting, human-in-the-loop, safety/escalation path.
Warning signs, diet, activity are read by judges: never drop or invent one.

### What we submit (exact)

`teamID_H2.zip` = a zip of a fresh git clone containing at top level ONLY:
```
teamID_H2.zip
├── README.md
├── submission/
│   └── H2_predictions.jsonl
└── FULL_CODE/        (all our code: core engine, scripts, web app, tests, docs)
(+ .gitignore, optional LICENSE)
```
`submission/H2_predictions.jsonl` must be committed: never git-ignore `*.jsonl` or `submission/`
globally; ignore the pack's jsonl files by their exact paths instead.
`.gitignore` must list `data/`, `models/`, `.env`, `.venv/`, `node_modules/`, plus the pack
files at the root (`evaluate.py`, `baseline/`, `sample_submission.jsonl`, `PACK_README.md`,
`score.json`, `dev_predictions.jsonl`) and `outputs/`.

---

## 2. Golden rules (faithfulness)

- Medicines come **only from the discharge-medications section**. Hospital course,
  history, investigations and advice never produce take-home medicines.
- A drug with `used_at_discharge = no` is never a take-home medicine.
- A line that says STOP → `stop_medicines` only. Never also in `medicines`.
- "Continue previous medications for X as before" → say exactly that in the plan
  text; never name or invent those medicines.
- Every number we print (dose, count, duration, date) must exist in the source
  line it came from, or be a documented conversion (x 5/7 → 5 days; Pan 40 → 40 mg).
- Unsure field → still output the best rule-based value for the submission, and
  mark `flags` on that medicine so the web app shows it for clinician review.
- Unsure whether something is a medicine → if it is a reference drug inside the
  discharge-medications section, include it; otherwise exclude it and log it in
  the accounting report. Both decisions are visible in the review screen.

---

## 3. Architecture (keep it this simple)

```
summary.txt ─► normalize ─► sections ─► find_meds ─► fields ─► advice/follow-ups
                                              │                     │
                                              └──► accounting check ◄┘
                                                         │
                                 care_plan builder ─► writer_en ─► writer_hi ─► readability
                                                         │
                                       self-check (scorer rules) ─► one JSON line
```

One function does everything for one summary:
`caresetu.pipeline.process(summary_id, text) -> Result` where `Result` holds the
submission line (dict), the internal `Plan` (dataclasses), `flags`, and the
accounting report. It **never raises**: any exception is caught, logged to
`outputs/errors.log`, and a valid fallback line is produced from whatever was parsed.

Both the CLI (`make_submission.py`) and the web app call this same function.

### Module map (`FULL_CODE/caresetu/`)

| Module | Job |
|---|---|
| `config.py` | Paths: `ROOT` (repo root), `DATA_DIR = ROOT/"data"`, `EVALUATE_PY = ROOT/"evaluate.py"`, `OUTPUTS_DIR = ROOT/"outputs"`, `SUBMISSION = ROOT/"submission"/"H2_predictions.jsonl"` |
| `reference.py` | Load drug_reference + glossary once; brand/alias/generic → canonical generic; `used_at_discharge` |
| `models.py` | Dataclasses: `Medicine`, `StopItem`, `FollowUp`, `Plan`, `Result`, `Flag` |
| `normalize.py` | Unicode/whitespace cleanup that keeps ½, slots and numbers intact |
| `sections.py` | Split into sections by heading patterns learned in Chunk 2 |
| `find_meds.py` | Medicine lines/rows in the medicines section → drug match; STOP; continue-previous |
| `fields.py` | Dose, strength, half tablets, slot pattern, split insulin, taper, frequency, timing, duration, SOS + max |
| `dates.py` | Day-first Indian date formats → ISO |
| `advice.py` | Warning signs, diet, activity, wound care, other advice, follow-ups |
| `accounting.py` | No-drop checks (see §4) |
| `care_plan.py` | Build the submission `care_plan` with scorer-safe strings (§6) |
| `writer_en.py` | English plain-language plan from templates |
| `writer_hi.py` | Hindi plan from a phrase bank (Latin drug names / digits / ISO dates) |
| `readability.py` | Flesch-Kincaid grade of `plain_text_en` (textstat) |
| `selfcheck.py` | Run the scorer's format, copy-share and translation checks on our own line |
| `pipeline.py` | `process()` — glue + never-raise wrapper |

Scripts (`FULL_CODE/scripts/`): `make_submission.py` · `score_dev.py` ·
`compare_fields.py` · `check_all.py` · `failure_report.py` · `inventory.py`.
Web app (`FULL_CODE/app/`): FastAPI + Jinja2 templates + one CSS file. No JS framework.

---

## 4. No-drop accounting (runs on every summary)

1. Every non-empty line/row in the discharge-medications section must be consumed
   as exactly one of: medicine · STOP · continue-previous · known non-medicine
   (heading, column header, separator, note). **A leftover line = alarm.**
2. Every reference drug mentioned anywhere must get a label: discharge medicine ·
   stopped · hospital-only · mentioned elsewhere (course/history/advice). **An
   unlabelled drug = alarm.**
3. On dev: our medicine count must equal the fact key count for every summary.

Alarms go into `Result.accounting` and `outputs/accounting_report.json`.
Target before the final submission: 0 alarms on all 2,000 summaries, or each
remaining alarm explained in DECISIONS.md.

---

## 5. Repository layout (exact)

```
<repo root>/
├── README.md                      # OUR project README (written in Chunk 13)
├── .gitignore
├── submission/
│   └── H2_predictions.jsonl       # committed
├── FULL_CODE/                     # ALL our code
│   ├── caresetu/                  # the core package (modules in §3)
│   ├── scripts/                   # make_submission, score_dev, compare_fields, check_all, ...
│   ├── app/                       # FastAPI app: main.py, templates/, static/
│   ├── tests/                     # pytest; tests/fixtures/ holds SHORT pattern snippets only
│   ├── docs/                      # STATUS, DECISIONS, SCORES, SCORER_NOTES, DATA_NOTES,
│   │                              # ASSUMPTIONS, RESPONSIBILITY, DEMO_SCRIPT, dev_split.json
│   ├── requirements.txt
│   └── pyproject.toml             # ruff + pytest config
│
│   --- official pack, extracted here, git-ignored, read-only ---
├── data/                          # summaries/, summaries.jsonl, splits.csv, test_ids.csv,
│                                  # dev_ids.csv, dev_fact_key.jsonl, abbreviation_glossary.csv,
│                                  # drug_reference.csv, gold_examples/
├── evaluate.py
├── baseline/baseline.py
├── sample_submission.jsonl
├── PACK_README.md                 # the pack's README, renamed
│
│   --- local only, git-ignored ---
├── outputs/                       # run outputs, reports, logs
├── .venv/
│
│   --- build instructions; moved into FULL_CODE/docs/build/ in the final chunk ---
├── CLAUDE.md
├── ROADMAP.md
└── .claude/settings.json
```

---

## 6. Writing rules for the submission line (scorer-safe)

Line format (one JSON object per line, UTF-8, `ensure_ascii=False`, no newlines inside):
`{"summary_id","care_plan":{"medicines":[{name,dose,frequency,timing,duration,how_to_take_plain}],
"stop_medicines":[],"warning_signs":[],"diet":[],"activity":[],"follow_ups":[{date,with_whom,purpose}]},
"plain_text_en","translation":{"language_code":"hi","text"},"readability":{"metric":"flesch_kincaid_grade","score"}}`
Extra keys allowed (we add `wound_care`, `other_advice`, `continue_previous`, `flags`).

- **name**: `"<Generic> (<Brand as written>)"`, e.g. `"Metformin (Glycomet)"`; generic only if
  no brand. Never mention a second drug. Combination products: use the reference row's
  generic name exactly.
- **dose**: the source number + unit. `"500 mg"`, `"1 tablet (500 mg)"`, `"2 puffs"`,
  `"½ tablet of 6.25 mg (3.125 mg)"`, `"16 units before breakfast, 10 units before dinner"`,
  taper `"40 mg, then 30 mg, then 20 mg, then 10 mg"`. Brand numbers hide the unit:
  `T. Pan 40` → `40 mg`. **Never** write a tablet count other than 1 for a mg prescription
  ("2 tablets" reads as a doubled dose). Never add options ("or 2 puffs"). A stated daily
  max may be added in `dose` (e.g. `"2 puffs (max 8 puffs/day)"`). Ointments: no number.
  **Never leave dose empty when the source has one** (missing = penalty).
- **frequency**: canonical code, plus slots when shown: `"BD (1-0-1)"`, `"OD"`, `"HS"`,
  `"TDS"`, `"QID"`, `"SOS"`, `"once weekly"`.
- **timing**: plain words from the fact-key vocabulary (after food, before breakfast…) or null.
- **duration**: `"5 days"`, `"2 weeks"`, `"1 month"`, `"till next review"`, `"lifelong"`;
  null for SOS medicines. Exactly one duration value per medicine. If a medicine is split
  over several entries (taper / split insulin only), all entries share frequency + duration.
- **stop_medicines**: `"<Generic> <strength as written>"`, only for source STOP lines.
- **follow_ups**: only dates from the follow-up part; `date` = YYYY-MM-DD.
- **warning_signs / diet / activity**: every source line, simplified but with the same meaning;
  never drop, never add.
- **plain_text_en**: from templates (Chunk 9). Each medicine on its own line:
  name + dose first. Any daily maximum goes on the **next line** (keeps the 200-char dose
  window clean). Never write a drug name that is not a source medicine. Must stay under
  the 50% copy limit (target ≤ 30%).
- **translation.text** (Hindi): same content and order as English; drug names, doses,
  numbers in Latin script with Western digits; dates YYYY-MM-DD; Devanagari everywhere else.
- **readability**: `{"metric": "flesch_kincaid_grade", "score": <float>}` from textstat.

Reuse the scorer to stay safe: `selfcheck.py` imports `evaluate.py` at the repo root (via importlib,
read-only) and calls its format/copy/translation helpers on each line. If an import is not
possible, re-implement the documented rule and test it.

---

## 7. Conventions

- Python ≥ 3.10. Standard library first. Allowed extra packages: `pandas`, `numpy`
  (evaluate.py needs them), `textstat`, `fastapi`, `uvicorn`, `jinja2`,
  `python-multipart`, `pytest`, `ruff`, `httpx` (tests). Nothing else without a
  DECISIONS.md entry explaining why it is unavoidable.
- `encoding="utf-8"` on **every** open/read/write; `pathlib` for paths; must run on
  Windows (Git Bash / PowerShell) and Linux. Download and unzip with Python
  (`urllib.request`, `zipfile`), not curl/unzip.
- Deterministic: same input → same output. No network at runtime.
- Type hints on public functions; small functions; no class hierarchies.
- Tests: every rule in `fields.py`, `dates.py`, `find_meds.py`, `sections.py` has a test
  (pattern snippets, not whole summaries).

## 8. Verification commands (run before every commit)

From the repo root (activate `.venv` first):
```
python -m pytest -q FULL_CODE/tests
python -m ruff check FULL_CODE
python FULL_CODE/scripts/score_dev.py            # from Chunk 3 on: prints PRIMARY SCORE + penalties
python FULL_CODE/scripts/check_all.py            # from Chunk 5 on: 2,000 summaries, crashes + alarms
```
A chunk is done only when its "Done when" checks pass (or the fix-round cap is reached
and the shortfall is recorded).

## 9. Dev split discipline

- `FULL_CODE/docs/dev_split.json`: dev 200 → **build 150** (includes all 50 gold
  examples) and **holdout 50** (deterministic: sort the non-gold dev ids, take every 3rd
  until 50).
- Build failures may be read in detail and fixed.
- Holdout: only overall numbers until Chunk 11. In Chunk 11 you may read holdout
  failures to name failure **types**, then fix them only with general rules.
- Report build and holdout scores separately in `docs/SCORES.md` every time.

## 10. Git protocol (local only)

- **Never push, never add or change a remote.** The user pushes to GitHub himself.
- Single branch `main`. One or more commits per chunk; message:
  `chunk NN: <what>` (e.g. `chunk 06: dose parser handles half tablets`).
- After each finished chunk: tick it in ROADMAP.md, update STATUS.md, commit,
  `git tag chunk-NN`.
- Before every commit run `git status` and make sure no pack file (`data/`, `evaluate.py`,
  `baseline/`, `sample_submission.jsonl`, `PACK_README.md`), `outputs/`, `.env` or `.venv/`
  is staged.

---

## 11. Learned facts (append here as you discover them — Chunk 2 fills most)

- Pack layout matches §1. `data/summaries/` also holds 16 byte-identical `* (2).txt` copies and
  `gold_examples/index (2).csv`: always iterate by id (`summaries.jsonl` / `splits.csv`), never glob.
- `used_at_discharge` values are `yes` / `no (hospital use only)` → test with `startswith("no")`.
- Exactly 5 templates, identified by the med heading: `DISCHARGE MEDICATIONS:` (ASCII table, 445),
  `Medications at Discharge:` (slot lists, 406), `Rx on discharge:` (terse numbered, 459), `ADV ON DISCHARGE -`
  (bullets •, 389), `TREATMENT ADVISED ON DISCHARGE:` (narrative numbered, 301). Details in docs/DATA_NOTES.md.
- STOP instructions sit inside the med section or in `MEDICINES TO BE STOPPED` / `PLEASE STOP` blocks.
- Only non-ASCII chars in sources: `•` and `½`. All dates day-first: dd/mm/yyyy, dd-mm-yyyy, dd.mm.yyyy,
  dd-Mon-yy, dd Month yyyy, ddth Month yyyy.
- Scorer reads dose amounts from the dose field **and the name field**: never put a strength in `name`.
- Scorer: `max N …` in dose is ignored only when the source states the same max; any other amount = altered dose.
- Scorer: in free text, from each drug-name mention to end of line / next drug / 200 chars, any other amount of
  the same unit family loses that item → one medicine per line; daily max on its own line.
- Scorer: duplicate entries for one generic are invented unless the key has `taper` or `slot_doses`.
- Translation words in Latin are allowed only if in ALLOWED_LATIN or a word of a lexicon drug name; Devanagari share
  must stay ≥ 0.5 → keep Latin to drug names, units, codes, digits.
- Fact key: duration `none` ⇔ SOS; months = 30 days; 2-alternative doses exist for Shelcal, IFA, Augmentin,
  tiotropium, Vymada, vitamin D3 and half tablets (see SCORER_NOTES.md).
- Gold plans: name = generic/combination + `(Brand)` when written; FK grade ≈ 5.8; copy share ≤ 0.28.
- dev split: `FULL_CODE/docs/dev_split.json` (build 150 incl. 50 gold, holdout 50 = non-gold sorted, index 2,5,8…).
