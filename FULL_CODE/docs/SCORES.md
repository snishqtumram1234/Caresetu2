# SCORES

PRIMARY SCORE from the official `evaluate.py`. Build = 150 dev ids, holdout = 50 dev ids
(see `dev_split.json`). Penalties = count of hard penalties.

| Date | Chunk | Subset | PRIMARY | Structured | Text | Penalties | Note |
|---|---|---|---|---|---|---|---|
| 2026-12-16 | 01 | dev-200 (official baseline) | 0.5198 | 0.9464 before / 0.5937 after penalty | 0.2243 | 79 summaries (126 altered doses, 1 dropped, 1 invented) | `baseline/baseline.py`; 200/200 translations fail script check |
| 2026-12-16 | 01 | gold-50 (gold_examples.jsonl) | 1.0000 on the 50 scored | 1.0 | 1.0 | 0 | Official run reports 0.25 because the other 150 dev ids are missing; every scored gold line = 1.0. FK mean 5.82. |
| 2026-12-16 | 03 | build-150 | 0.0000 | 0.0000 / 0.0000 | 0.0000 | 697 (150 summaries) | empty skeleton, format-valid |
| 2026-12-16 | 03 | holdout-50 | 0.0000 | 0.0000 / 0.0000 | 0.0000 | 198 (50 summaries) | empty skeleton |
| 2026-12-16 | 08 | build-150 | 0.8000 | 1.0000 / 1.0000 | 0.0000 | 0 (0 summaries) | structured care_plan |
| 2026-12-16 | 08 | holdout-50 | 0.8000 | 1.0000 / 1.0000 | 0.0000 | 0 (0 summaries) | structured care_plan |
| 2026-12-16 | 09 | build-150 | 0.9000 | 1.0000 / 1.0000 | 0.5000 | 0 (0 summaries) | English writer |
| 2026-12-16 | 09 | holdout-50 | 0.9000 | 1.0000 / 1.0000 | 0.5000 | 0 (0 summaries) | English writer |
| 2026-12-16 | 10 | build-150 | 1.0000 | 1.0000 / 1.0000 | 1.0000 | 0 (0 summaries) | Hindi writer |
| 2026-12-16 | 10 | holdout-50 | 1.0000 | 1.0000 / 1.0000 | 1.0000 | 0 (0 summaries) | Hindi writer |
