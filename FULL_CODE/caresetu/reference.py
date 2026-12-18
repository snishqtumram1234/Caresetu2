"""Load drug_reference.csv and abbreviation_glossary.csv; name -> canonical generic."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from . import config


@dataclass
class Drug:
    generic: str
    brands: list[str]
    dose_forms: list[str]
    strengths: list[str]
    drug_class: str
    purpose: str
    aliases: list[str]
    discharge: bool  # False = hospital use only: never a take-home medicine
    components: list[str] = field(default_factory=list)


@dataclass
class DrugMatch:
    start: int
    end: int
    text: str  # the name as it appears in the source
    generic: str
    kind: str  # generic | component | brand | alias


def _split(value: str) -> list[str]:
    return [v.strip() for v in (value or "").split(";") if v.strip()]


@lru_cache(maxsize=4)
def load_drugs(path: Path = config.DRUG_REFERENCE) -> dict[str, Drug]:
    """generic -> Drug, in file order."""
    drugs: dict[str, Drug] = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            g = row["generic_name"].strip().lower()
            drugs[g] = Drug(
                generic=g,
                brands=_split(row["common_brands"]),
                dose_forms=_split(row["dose_forms"]),
                strengths=_split(row["typical_strengths"]),
                drug_class=row["drug_class"].strip(),
                purpose=row["plain_language_purpose"].strip(),
                aliases=[a.lower() for a in _split(row["also_known_as"])],
                discharge=not row["used_at_discharge"].strip().lower().startswith("no"),
                components=[p.strip() for p in g.split(" + ")] if " + " in g else [],
            )
    return drugs


@lru_cache(maxsize=4)
def name_index(path: Path = config.DRUG_REFERENCE) -> dict[str, tuple[str, str]]:
    """lower-case name -> (generic, kind). Generic and brand names win over aliases on a clash."""
    idx: dict[str, tuple[str, str]] = {}
    drugs = load_drugs(path)
    order = [
        ("generic", lambda d: [d.generic]),
        ("brand", lambda d: [b.lower() for b in d.brands]),
        ("alias", lambda d: d.aliases),
        ("component", lambda d: d.components),
    ]
    for kind, get in order:
        for d in drugs.values():
            for n in get(d):
                idx.setdefault(n, (d.generic, kind))
    return idx


@lru_cache(maxsize=4)
def _finder(path: Path = config.DRUG_REFERENCE) -> re.Pattern:
    names = sorted(name_index(path), key=len, reverse=True)
    return re.compile(
        # a space inside a name may be written as several ('Met  XL', 'isosorbide  dinitrate')
        r"(?<![A-Za-z0-9])("
        + "|".join(re.escape(n).replace(r"\ ", r"[ \t]+") for n in names)
        + r")(?![A-Za-z0-9])",
        re.I,
    )


def find_drugs(text: str, path: Path = config.DRUG_REFERENCE) -> list[DrugMatch]:
    """Every reference-drug name in `text` (longest match first, whole words, case-insensitive)."""
    idx = name_index(path)
    out = []
    for m in _finder(path).finditer(text):
        g, kind = idx[" ".join(m.group(1).lower().split())]
        out.append(
            DrugMatch(m.start(), m.end(), " ".join(m.group(1).split()), g, kind)
        )  # 'Seloken  XL' -> 'Seloken XL'
    return out


def lookup(name: str, path: Path = config.DRUG_REFERENCE) -> str | None:
    """Exact (case-insensitive) name -> generic, or None."""
    hit = name_index(path).get(name.strip().lower())
    return hit[0] if hit else None


def is_discharge_drug(generic: str) -> bool:
    d = load_drugs().get(generic)
    return bool(d and d.discharge)


def drug(generic: str) -> Drug | None:
    return load_drugs().get(generic)


@lru_cache(maxsize=2)
def load_glossary(path: Path = config.GLOSSARY) -> list[dict[str, str]]:
    with open(path, encoding="utf-8") as f:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]
