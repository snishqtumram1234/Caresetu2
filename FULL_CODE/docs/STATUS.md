# STATUS — CareSetu 2.0

Newest entry first. Read this first.

## Chunk 05 — Find medicines + accounting (2026-12-16) — DONE (fix rounds used: 1 of 6)
- `find_meds.py`: classifies every med-section / STOP-block line (medicine · stop · continue_previous ·
  taper_step · nonmed); medicine = first reference drug named on the line; name/brand as written;
  hospital-only drugs never become medicines (flag + alarm). `accounting.py`: leftover-line and drug-label
  checks. `scripts/compare_fields.py`.
- Reference fix: aliases now win over combination components (`Vitamin D3` → cholecalciferol, not the
  calcium + D3 combination).
- build-150: medicine lists **150/150** exact, stop lists 150/150, continue-previous 150/150.
  holdout-50: 50/50, 50/50, 50/50. Brand + name as written match the key for 895/895 dev medicines.
- check_all on 2,000: 0 crashes, **0 alarms**.
- Tests: 95 passed; ruff clean. Open issues: none.
- Next: Chunk 06 — read the fields (dose, frequency, timing, duration, taper, insulin, SOS).

## Chunk 04 — Normalize + sections (2026-12-16) — DONE
- `normalize.py` (line endings, spaces, dashes, quotes, bullets; keeps ½ / slots / indentation), `sections.py`
  (heading table for the 5 styles, inline headings, advice sub-headings, footer, header fields: name, age, sex,
  DOA, DOD, department), `dates.py` (day-first dates → ISO; used for DOA/DOD now, extended in Chunk 07),
  `scripts/check_all.py`.
- check_all on 2,000: 0 crashes; medications / advice / warning signs / follow-up / diagnosis / course sections
  found in **2,000/2,000**; header fields found in 2,000/2,000; DOA/DOD = fact key in 200/200 dev.
- Tests: 69 passed; ruff clean. Open issues: none.
- Next: Chunk 05 — find medicines + accounting.

## Chunk 03 — Core skeleton (2026-12-16) — DONE
- `config.py`, `models.py`, `reference.py` (brand/alias/generic/component index, whole-word finder), never-raise
  `pipeline.process()`, placeholder `care_plan`/writers, `readability.fk_grade`, `selfcheck.format_errors`
  (imports the official validator read-only), `scripts/make_submission.py`, `scripts/score_dev.py`.
- Test (300) and dev (200) files are format-valid (evaluate.py exit 0). Score 0.0 as expected (no medicines yet).
- Tests: 8 passed; ruff clean. Open issues: none.
- Next: Chunk 04 — normalize + sections.

## Chunk 02 — Data and scorer study (2026-12-16) — DONE
- `docs/SCORER_NOTES.md` (every scoring rule + importable helpers), `docs/DATA_NOTES.md` (5 templates, dates,
  durations, prefixes, fact-key stats, gold plan structure), `scripts/inventory.py` → `outputs/inventory.json`,
  `docs/dev_split.json` (build 150 / holdout 50), CLAUDE.md §11 filled.
- Key finding: 5 fixed templates; med section found in 2,000/2,000 by heading.
- Tests: 1 passed; ruff clean. Open issues: none.
- Next: Chunk 03 — core skeleton writing valid lines.

## Chunk 01 — Official pack + baseline (2026-12-16) — DONE
- Pack downloaded to `outputs/pack.zip` (5.0 MB), extracted to the repo root; README renamed `PACK_README.md`;
  no pack `.gitignore`. `git status` clean (all pack files ignored).
- Baseline dev PRIMARY **0.5198** (expected ≈ 0.52). Gold 50: every scored line 1.0 (official overall 0.25 = 150 missing).
- Data quirk: 16 duplicate `* (2).txt` summaries in the zip — iterate by id. See DATA_NOTES.md.
- Tests: 1 passed; ruff clean. Open issues: none.
- Next: Chunk 02 — study the data and the scorer.

## Chunk 00 — Bootstrap the repo (2026-12-16) — DONE
- Done: skeleton per CLAUDE.md §5 (`FULL_CODE/caresetu` modules with docstrings only, `scripts/`,
  `app/`, `tests/`, `docs/`), `.gitignore`, `requirements.txt`, `pyproject.toml`, smoke test,
  `.venv` created, `git init`, first local commit (no remote).
- Python: **3.14.0** (system and `.venv`). Installed: pandas 3.1.2, numpy 2.5.5, textstat 0.7.13,
  fastapi 0.168.1, uvicorn 0.57.0, Jinja2 3.1.6, python-multipart 0.0.34, pytest 9.2.0,
  ruff 0.17.7, httpx 0.29.0.
- Tests: 1 passed. Ruff: clean.
- Scores: none yet.
- Open issues: none.
- Next: Chunk 01 — get the official pack and run the baseline.
