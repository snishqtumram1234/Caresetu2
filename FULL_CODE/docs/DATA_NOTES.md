# DATA NOTES

## Pack tree (Chunk 01, extracted into the repo root; zip top folder `H2_Discharge_Summary_to_Care_Plan/` flattened)

| Path | Rows / files | Notes |
|---|---|---|
| `data/summaries/*.txt` | 2,016 files | 2,000 `H2S-XXXXXXXX.txt` + 16 `H2S-… (2).txt` byte-identical duplicates (shipped in the zip). Always iterate by id from `splits.csv` / `summaries.jsonl`, never by globbing the folder. |
| `data/summaries.jsonl` | 2,000 | `{summary_id, text}` |
| `data/splits.csv` | 2,000 | `summary_id, split`: test 300, dev 200, unlabelled 1,500 |
| `data/test_ids.csv` | 300 | `summary_id` |
| `data/dev_ids.csv` | 200 | `summary_id` |
| `data/dev_fact_key.jsonl` | 200 | conditions: postop 47, cardiac 42, respiratory 40, diabetes 38, maternity 33. 895 medicines, 48 stops, 312 follow-ups. |
| `data/drug_reference.csv` | 81 | 71 `yes`, 10 `no (hospital use only)` (value is the full string, not just `no`) |
| `data/abbreviation_glossary.csv` | 257 | `abbreviation, expansion, plain_language, category` |
| `data/gold_examples/` | 50 folders + `gold_examples.jsonl` + `index.csv` + `index (2).csv` (identical duplicate) | |
| `evaluate.py`, `baseline/baseline.py`, `sample_submission.jsonl` (300), `PACK_README.md` | | at the repo root |

Paths match CLAUDE.md §1 exactly; `config.py` needs no change.
