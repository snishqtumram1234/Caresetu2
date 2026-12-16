"""Run the scorer's format, copy-share and translation checks on our own line.

`evaluate.py` (official, read-only) is imported from the repo root via importlib; it is never modified.
"""

from __future__ import annotations

import copy
import importlib.util
from functools import lru_cache
from types import ModuleType

from . import config


@lru_cache(maxsize=1)
def scorer() -> ModuleType:
    spec = importlib.util.spec_from_file_location("official_evaluate", config.EVALUATE_PY)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import {config.EVALUATE_PY}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def format_errors(line: dict) -> list[str]:
    """[] if the line passes the official format validator, else the error message."""
    ev = scorer()
    try:
        ev.validate_submission([copy.deepcopy(line)])
    except ev.FormatError as e:
        return [str(e)]
    return []


@lru_cache(maxsize=1)
def _lexicon() -> dict:
    return scorer().load_lexicon(config.DRUG_REFERENCE)


def copy_share(text: str, source: str) -> float:
    """Share of the text's content words in runs of >= 4 words copied from the source (scorer rule)."""
    return scorer().shingle_copy_share(text, source)


def foreign_drugs(text: str, source: str) -> list[str]:
    """Drug names in our text that the source never mentions (each costs 0.25 of the text score).
    'Mentioned' = the scorer's lexicon scan of the source plus our own reference match of the source
    (brand / alias spellings such as 'IFA' or 'Pan 40' map to their generic)."""
    from . import reference

    ev = scorer()
    lex = _lexicon()
    in_source = ev.scan_text_drugs(source, lex) | {d.generic for d in reference.find_drugs(source)}
    return sorted({min(s) for s in ev.scan_mentions(text, lex, skip_negated=True) if not (s & in_source)})


def text_checks(line: dict, source: str) -> dict:
    """Copy share and foreign drug names for the English and Hindi texts of one line."""
    en = line.get("plain_text_en") or ""
    hi = (line.get("translation") or {}).get("text") or ""
    return {
        "copy_en": copy_share(en, source),
        "copy_hi": copy_share(hi, source),
        "foreign_en": foreign_drugs(en, source),
        "foreign_hi": foreign_drugs(hi, source),
    }


def translation_details(line: dict) -> dict:
    """The official translation check on our Hindi text: ok flag + native share, Latin-word share, top-word
    share, length ratio, function words."""
    ev = scorer()
    tr = (line.get("translation") or {}).get("text") or ""
    ok, det = ev.translation_check(tr, "hi", line.get("plain_text_en") or "", _lexicon())
    det["ok"] = ok
    return det
