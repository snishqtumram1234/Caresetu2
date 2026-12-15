# DECISIONS

| Date | Chunk | Decision | Reason |
|---|---|---|---|
| 2026-12-16 | 00 | pytest `pythonpath = ["."]` in pyproject plus a `conftest.py` that adds `FULL_CODE/` to `sys.path` | Tests must run from the repo root (`python -m pytest -q FULL_CODE/tests`) without installing the package. |
| 2026-12-16 | 00 | Ruff rule set E, F, W, I, B, line length 110 | Catches real bugs and import order without style noise. |
| 2026-12-16 | 00 | Repo-local `core.autocrlf=false` (LF in the repo, no `.gitattributes`) | Keeps the submission byte-identical across Windows/Linux regeneration (Chunk 14) without adding a top-level file. |
| 2026-12-16 | 00 | `START_HERE.md` git-ignored, not committed | It is the user's own setup note; the submission's top level must hold only README, submission/, FULL_CODE/, .gitignore. |
