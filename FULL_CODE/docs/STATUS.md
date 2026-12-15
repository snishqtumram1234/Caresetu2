# STATUS — CareSetu 2.0

Newest entry first. Read this first.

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
