# ROADMAP.md — CareSetu 2.0

Work top to bottom. One chunk at a time. Follow CLAUDE.md §0 (autonomy) exactly.
Each chunk: **Goal · Steps · Done when · Fallback**. Tick `[x]` only when "Done when" passes
(or the fix-round cap is reached and the shortfall is written to STATUS.md).

Score targets used below:
- **T-build**: build-150 → 0 hard penalties and PRIMARY SCORE ≥ 0.97
- **T-hold**: holdout-50 → PRIMARY SCORE ≥ 0.95, hard penalties ≤ 2
- **T-all**: all 2,000 summaries → 0 crashes, 0 unexplained accounting alarms

---

## Phase A — Foundation

### [x] Chunk 00 — Bootstrap the repo
**Goal:** an empty but correct project skeleton, committed locally.
**Steps:**
1. Create the layout in CLAUDE.md §5 (empty package files with docstrings only).
2. `.gitignore` (exact paths; NOT `*.jsonl`, NOT `submission/`):
   `data/ models/ outputs/ .env .venv/ node_modules/ __pycache__/ .pytest_cache/ .ruff_cache/`
   `/evaluate.py /baseline/ /sample_submission.jsonl /PACK_README.md /score.json /dev_predictions.jsonl`
3. `FULL_CODE/requirements.txt` (CLAUDE.md §7 list) and `pyproject.toml` (ruff line length 110, pytest testpaths).
4. Create `.venv`, install requirements. Record Python version in STATUS.md.
5. Create docs: `STATUS.md`, `DECISIONS.md`, `SCORES.md` (empty tables).
6. One smoke test (`test_import.py`) that imports `caresetu`.
7. `git init` (if needed), first commit. **No remote, no push** (CLAUDE.md §10).
**Done when:** pytest + ruff pass; `git log` shows the commit.
**Fallback:** if `.venv` creation fails, use the system Python and note it.

### [x] Chunk 01 — Get the official pack and run the baseline
**Goal:** official files at the repo root (official paths), baseline score reproduced.
**Steps:**
1. Download the pack ZIP (URL in CLAUDE.md §1) with `urllib.request` to `outputs/pack.zip`
   (skip the download if that file already exists). Extract with `zipfile` into a temp folder
   under `outputs/`, then move its contents to the **repo root** (flatten one top-level folder
   if the zip has one). Never overwrite our files: rename the pack's `README.md` to
   `PACK_README.md`; if the pack contains a `.gitignore`, keep ours and note it.
2. Run `git status`: no pack file may show as untracked/staged (fix `.gitignore` if needed).
3. List the actual tree into `docs/DATA_NOTES.md` (paths, row counts). If paths differ from
   CLAUDE.md §1, update `config.py` and CLAUDE.md §11, and note it in DECISIONS.md.
4. Run the official commands from the repo root, exactly as in CLAUDE.md §1:
   `python baseline/baseline.py --split dev --out dev_predictions.jsonl`
   `python evaluate.py --submission dev_predictions.jsonl --truth data/dev_fact_key.jsonl`
   Expect PRIMARY SCORE ≈ 0.52. Copy `score.json` to `outputs/baseline_score.json`.
5. Score `data/gold_examples/gold_examples.jsonl` against the dev key (expect 1.0 on those 50).
5. Write both numbers to `docs/SCORES.md`.
**Done when:** baseline ≈ 0.52 and gold ≈ 1.0 reproduced and recorded.
**Fallback:** if the download fails, write BLOCKED ("download the pack zip from the problem page and
save it as outputs/pack.zip, then restart") and STOP the session after updating STATUS.md —
every later chunk needs the pack.

### [x] Chunk 02 — Study the data and the scorer (no pipeline code)
**Goal:** know exactly what we are graded on and what the summaries look like.
**Steps:**
1. Read `evaluate.py` completely. Write `docs/SCORER_NOTES.md`: every function used for
   name matching, dose matching (units, `dose_alternatives`, `requires_half`, taper, slots),
   frequency, duration, follow-ups, stop matching, the text checks (copy share, dose window,
   translation checks, FUNCTION_WORDS for `hi`), the format validator, and NON_REFERENCE_DRUGS.
   Note which helpers `selfcheck.py` can import.
2. Read `baseline/baseline.py`; note what it does and where it loses points.
3. Write `scripts/inventory.py` and run it on all 2,000 summaries: count heading lines
   (normalized), medicine-section layouts (table / list / slot / narrative / mixed), date
   formats, duration notations (x 5/7, 2/52, 1/12, till review, lifelong), drug prefixes
   (Tab./T./Cap./Inj./Syp./Inh./Oint./Drops…). Save `outputs/inventory.json` and summarize
   in `docs/DATA_NOTES.md`.
4. Read the fact key format on 10 dev examples of each condition; read 5 gold examples
   (source + EN + HI + JSON). Document the gold English and Hindi plan structure.
5. Create `docs/dev_split.json` (CLAUDE.md §9).
6. Append the 10–20 most important facts to CLAUDE.md §11 "Learned facts".
**Done when:** SCORER_NOTES.md, DATA_NOTES.md, dev_split.json exist; CLAUDE.md §11 filled.

---

## Phase B — The core engine

### [x] Chunk 03 — Core skeleton that writes valid lines
**Goal:** end-to-end pipeline producing format-valid lines for every summary (mostly empty).
**Steps:**
1. `config.py`, `models.py`, `reference.py` (load both CSVs; brand/alias/generic index; tests).
2. `pipeline.process()` with the never-raise wrapper; `care_plan.py` returns empty lists;
   `plain_text_en` / translation placeholders that pass the format validator.
3. `FULL_CODE/scripts/make_submission.py --split {dev,test,all} --out <path>` (default: test →
   `submission/H2_predictions.jsonl`, the official path).
4. `FULL_CODE/scripts/score_dev.py --subset {build,holdout,all}` → writes a filtered prediction file and
   a matching filtered truth file under `outputs/`, runs the official `evaluate.py` on them, prints PRIMARY SCORE + penalty counts, appends to SCORES.md.
5. `selfcheck.py`: format validation using evaluate.py's validator (or a faithful re-implementation).
**Done when:** test + dev files are format-valid (evaluate.py exits 0 on dev); tests pass.

### [x] Chunk 04 — Normalize + sections
**Goal:** every summary split into its parts.
**Steps:**
1. `normalize.py` (dashes, spaces, line endings; keep ½, ¼, slot patterns, units).
2. `sections.py`: heading patterns from inventory; sections: header, diagnosis, history, course,
   procedure, investigations, condition, medications, advice (diet/activity/wound/other),
   warning_signs, follow_up. Header fields: DOA, DOD.
3. Tests per heading variant (patterns, not files).
4. `scripts/check_all.py`: runs every summary; reports how many have a medications section found.
**Done when:** medications section found in 2,000/2,000 (or each miss listed and explained);
tests pass.

### [x] Chunk 05 — Find medicines + accounting (no drops)
**Goal:** the exact list of discharge medicines, stopped medicines and continue-previous notes.
**Steps:**
1. `find_meds.py`: iterate table rows / list lines / sentences in the medications section;
   match drugs via `reference.py` (generic, each brand, also_known_as; whole words, longest match;
   difflib ≥ 0.88 only as a fallback); one medicine per line unless the line clearly holds two.
2. STOP lines → `StopItem`; "Continue previous medications…" → `continue_previous` text.
3. Hospital-only drugs (`used_at_discharge = no`) never become medicines.
4. `accounting.py` (CLAUDE.md §4); `check_all.py` reports alarms.
5. `compare_fields.py`: per dev summary, compare our medicine generic list and stop list to the
   fact key (missing / extra / order); print a ranked list of failure types.
**Done when:** build-150: medicine lists and stop lists match the key exactly in 150/150;
holdout overall match rate recorded; all-2,000 alarms listed. **Fix-round cap: 6.**

### [x] Chunk 06 — Read the fields
**Goal:** dose, frequency, timing, duration, taper, split insulin, SOS — exactly like the key.
**Steps:**
1. `fields.py`: dose_value/unit/strength/quantity (brand numbers → strength,
   half tablets ½-0-½, slot_doses, insulin units per meal, ointments), frequency_code + slot_pattern,
   timing (fact-key vocabulary), duration (x N/7, N/52, N/12, days/weeks/months, till review,
   lifelong, none for SOS) → duration_days, taper steps, SOS indication + daily max,
   extra instructions (rinse mouth, both eyes…).
2. One test per notation family (use patterns from DATA_NOTES / inventory).
3. Extend `compare_fields.py` to compare every field to the fact key; rank mismatches by field.
**Done when:** build-150 field match 100% for dose_value/unit, frequency_code, duration_days,
taper, slot_doses (or remaining mismatches listed with reason); holdout numbers recorded.
**Fix-round cap: 8.**

### [x] Chunk 07 — Dates, follow-ups and advice
**Goal:** follow-ups, warnings, diet, activity, wound care, other advice — exactly as the key.
**Steps:**
1. `dates.py`: every day-first format seen in the inventory → ISO; tests per format.
2. `advice.py`: lists exactly as written (the key stores them as written); follow-ups with
   date, with_whom, purpose, tests_to_bring.
3. Extend `compare_fields.py` to these lists.
**Done when:** build-150: follow-up dates 100%; advice lists match (or differences explained).
**Fix-round cap: 4.**

### [x] Chunk 08 — Care plan fields (structured part)
**Goal:** the structured `care_plan` that evaluate.py scores, with zero hard penalties.
**Steps:**
1. `care_plan.py` following CLAUDE.md §6 exactly (names, dose strings, frequency, timing,
   duration, stop list, follow-ups, warning/diet/activity in plain but faithful words, extra keys).
2. Unit tests: one per dose-string shape (plain mg, half tablet, split insulin, taper, puffs,
   drops, ointment, SOS with max, weekly).
3. `score_dev.py --subset build` and `--subset holdout`.
**Done when:** build-150: 0 hard penalties, structured part ≥ 0.98; holdout recorded.
**Fix-round cap: 6.**

---

## Phase C — Plain language, Hindi, score

### [x] Chunk 09 — English plain-language plan + readability
**Goal:** `plain_text_en` that is simple, complete, faithful and passes the text checks.
**Steps:**
1. `writer_en.py`: template modelled on the gold English plans (study ≥10): title, medicines
   (one line each: name + dose first, then when/how long in plain words; daily max on the next
   line), stop list, continue-previous note, warning signs, diet, activity, wound care,
   follow-ups (ISO date + weekday words optional), "show this to your doctor" safety line.
   Short sentences, everyday words (glossary `plain_language` column).
2. `readability.py` (textstat FK grade). Target grade ≤ 8 on dev average.
3. `selfcheck.py`: copy-share (target ≤ 30%), dose-window and no-foreign-drug checks.
**Done when:** build-150 English text score ≥ 0.98 on average; copy share ≤ 0.35 everywhere;
average FK ≤ 8. **Fix-round cap: 5.**

### [x] Chunk 10 — Hindi plan
**Goal:** `translation.text` in Hindi that passes every translation check.
**Steps:**
1. `writer_hi.py`: same structure as English, built from a phrase bank
   (`caresetu/phrases_hi.py`) derived from the 50 gold Hindi plans: frequencies, timings,
   durations, dose forms (गोली, कैप्सूल, पफ, बूंद, यूनिट), sections, warnings phrasing.
   Drug names / doses / numbers in Latin script with Western digits; dates YYYY-MM-DD.
2. Advice lines: translate with phrase-bank patterns where they match; otherwise a safe
   Hindi frame around the original key terms (never drop the line). Record the approach.
3. `selfcheck.py`: native-script share, foreign-word share, top-word share, length ratio,
   function words — all must pass with margin.
**Done when:** build-150 translation text score ≥ 0.95 average; 0 translations scored 0.
**Fix-round cap: 5.**

### [x] Chunk 11 — Full scoring and hardening
**Goal:** best honest score; zero crashes; final test submission.
**Steps:**
1. `score_dev.py --subset build` and `--subset holdout`; `check_all.py` on 2,000.
2. Holdout failure types may now be read (CLAUDE.md §9) and fixed with general rules only.
3. `failure_report.py`: ranked buckets (dropped, invented, dose, freq, duration, follow-up,
   stop, text-EN, text-HI) with one example line each.
4. Generate `submission/H2_predictions.jsonl` for the 300 test ids; validate format with
   evaluate.py helpers; check 300 unique ids; UTF-8; one line each.
5. Write final numbers to SCORES.md (build, holdout, all-dev, baseline for comparison).
**Done when:** T-build, T-hold, T-all met (or shortfall documented); submission valid.
**Fix-round cap: 8.**

---

## Phase D — Product and judging

### [x] Chunk 12 — Web app (clinician review + fridge sheet)
**Goal:** a simple, demo-ready app using the same `pipeline.process()`.
**Steps:**
1. FastAPI + Jinja2 (`FULL_CODE/app/`). Pages:
   - `/` choose a summary id (dev/test/unlabelled) or paste a summary;
   - `/review/<id>`: source text left (medication lines highlighted), plan right; each
     medicine shows its source line; flags and accounting alarms at the top; a clinician
     must tick "Approved" for each flagged item before the fridge sheet unlocks;
   - `/sheet/<id>?lang=hi|en`: one A4 printable fridge sheet (print CSS, "Print / Save as PDF"
     button): red warning box first; one simple medicine table (name, how much, morning /
     noon / evening / night ticks only when the source states slots, food timing, how many
     days); stop list; follow-up dates; hospital phone placeholder; "clinician-approved" stamp;
   - `/week/<id>`: 7-day tick timetable (only stated slots; SOS medicines listed separately);
   - audio: browser Speech Synthesis (`hi-IN` voice if available) reading the Hindi plan —
     no server-side TTS.
2. Use the CareSetu colour per medicine (dot) for packet matching; large fonts (≥ 14 pt print).
3. Tests with FastAPI TestClient for each route (200 OK, contains medicine names).
**Done when:** `uvicorn app.main:app` (from FULL_CODE) serves all pages; tests pass;
screenshots described in STATUS.md (paths of saved HTML outputs in `outputs/`).

### [x] Chunk 13 — Docs for judges
**Goal:** everything the rubric reads, written clearly.
**Steps:** write
- `README.md` (repo root): what it is, setup (venv, requirements), where to put the pack
  (unzip the official pack into the repo root so `data/`, `evaluate.py`, `baseline/` sit next to
  `FULL_CODE/`), how to regenerate `submission/H2_predictions.jsonl`, how to score dev, how to run
  the app, architecture diagram (text), results table, limitations, no models to download.
- `docs/ASSUMPTIONS.md` (problem framing: what we infer and never infer, why rules over AI).
- `docs/RESPONSIBILITY.md` (clinician-assisting, approval gate, flags, escalation, synthetic
  data, "not medical advice", what happens when the engine is unsure).
- `docs/DEMO_SCRIPT.md` (5-minute demo: pick a hard summary → review flags → approve →
  Hindi fridge sheet → audio → show score table).
- `docs/SCORES.md` final.
**Done when:** all files exist and every command in README works as written (run them).

### [ ] Chunk 14 — Final packaging check
**Goal:** a zip that matches the official structure exactly.
**Steps:**
1. Move `CLAUDE.md`, `ROADMAP.md`, `.claude/` into `FULL_CODE/docs/build/` (git mv).
2. Structure check: `git ls-files` top level must be exactly `README.md`, `submission/`,
   `FULL_CODE/`, `.gitignore` (+ LICENSE if any). `submission/H2_predictions.jsonl` is tracked
   and has 300 lines, one per id in `data/test_ids.csv`.
3. Fresh-clone test: `git clone` the local repo into `outputs/fresh/`, copy the pack files in
   (as README says), follow README exactly, regenerate the test submission, confirm it is
   byte-identical to the committed one.
4. Build `outputs/teamID_H2.zip` from the fresh clone (exclude `.git`, the pack files and
   `.venv`). Note in STATUS.md that the user must replace `teamID` with the real team ID.
5. Final STATUS.md summary: scores, tests, what to show in the demo, known limits.
6. Commit, `git tag v2.0`. **Do not push** — the user pushes to GitHub himself.
**Done when:** structure check passes; byte-identical regeneration; zip built; tag created.
