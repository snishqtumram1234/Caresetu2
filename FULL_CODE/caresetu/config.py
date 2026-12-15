"""Paths: repo root, official pack data, evaluate.py, outputs and submission."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FULL_CODE = ROOT / "FULL_CODE"
DATA_DIR = ROOT / "data"
EVALUATE_PY = ROOT / "evaluate.py"
OUTPUTS_DIR = ROOT / "outputs"
SUBMISSION = ROOT / "submission" / "H2_predictions.jsonl"

SUMMARIES_JSONL = DATA_DIR / "summaries.jsonl"
DRUG_REFERENCE = DATA_DIR / "drug_reference.csv"
GLOSSARY = DATA_DIR / "abbreviation_glossary.csv"
DEV_FACT_KEY = DATA_DIR / "dev_fact_key.jsonl"
SPLITS = DATA_DIR / "splits.csv"
GOLD_DIR = DATA_DIR / "gold_examples"
DEV_SPLIT_JSON = FULL_CODE / "docs" / "dev_split.json"
DOCS_DIR = FULL_CODE / "docs"


def load_summaries() -> dict[str, str]:
    """summary_id -> text, in file order (from the official summaries.jsonl)."""
    out: dict[str, str] = {}
    with open(SUMMARIES_JSONL, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                out[rec["summary_id"]] = rec["text"]
    return out


def load_split_ids(split: str) -> list[str]:
    """Ids of one official split ('test', 'dev', 'unlabelled') or 'all', sorted."""
    with open(SPLITS, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if split == "all":
        return sorted(r["summary_id"] for r in rows)
    return sorted(r["summary_id"] for r in rows if r["split"] == split)


def load_dev_subset(subset: str) -> list[str]:
    """Ids of a dev subset: 'build', 'holdout', 'gold' or 'all' (all 200 dev ids)."""
    if subset == "all":
        return load_split_ids("dev")
    with open(DEV_SPLIT_JSON, encoding="utf-8") as f:
        return sorted(json.load(f)[subset])


def load_fact_key() -> dict[str, dict]:
    out: dict[str, dict] = {}
    with open(DEV_FACT_KEY, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                out[rec["summary_id"]] = rec
    return out
