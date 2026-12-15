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
