"""Reviewer list with PINs: who may approve a plan, save Hindi or edit a summary in the web app.

The list lives in outputs/reviewers.json (git-ignored; never in the zip). Each PIN is kept only as a salted
PBKDF2-SHA256 hash. Add reviewers with:

    python FULL_CODE/scripts/add_reviewer.py --name "Dr. A. Sharma"

With no list (a fresh clone), the app runs in demo mode: any typed name is accepted, and every page says that
names are not checked. This is a demo safeguard, not hospital sign-in: there are no sessions or accounts, and
anyone with access to this computer's files can change the list.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import time

from caresetu import config

REVIEWERS_PATH = config.OUTPUTS_DIR / "reviewers.json"
ITERATIONS = 200_000
MAX_FAILS = 5  # wrong PINs in a row before a name is locked
LOCK_SECONDS = 300
PIN_RE = re.compile(r"^\d{4,8}$")
_FAILS: dict[str, list[float]] = {}  # name key -> times of recent wrong PINs (this process only)


def _key(name: str) -> str:
    return " ".join(name.lower().split())


def _hash(pin: str, salt: bytes, iterations: int = ITERATIONS) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, iterations).hex()


def load() -> dict[str, dict]:
    try:
        data = json.loads(REVIEWERS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def enabled() -> bool:
    """True when a reviewer list exists: names and PINs are then checked."""
    return bool(load())


def add(name: str, pin: str) -> None:
    name = " ".join(name.split())
    if not name:
        raise ValueError("the name is empty")
    if not PIN_RE.match(pin):
        raise ValueError("the PIN must be 4 to 8 digits")
    data = load()
    salt = os.urandom(16)
    data[_key(name)] = {"name": name, "salt": salt.hex(), "iterations": ITERATIONS, "hash": _hash(pin, salt)}
    REVIEWERS_PATH.parent.mkdir(parents=True, exist_ok=True)
    REVIEWERS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def from_env(value: str | None = None) -> int:
    """Reviewers from the CARESETU_REVIEWERS secret ("Dr. Rao=2580; Dr. Meena=7391"), for a server
    with no shell (Render). Each entry is added (PIN hashed) unless already listed with the same PIN.
    Returns how many were added or changed; an entry that is not "name=PIN" (4-8 digits) is skipped.
    PINs are never printed."""
    value = os.environ.get("CARESETU_REVIEWERS", "") if value is None else value
    changed = 0
    for entry in value.split(";"):
        name, sep, pin = entry.partition("=")
        name, pin = " ".join(name.split()), pin.strip()
        if not sep or not name or not PIN_RE.match(pin):
            continue
        if _key(name) in load() and check(name, pin)[0] is not None:
            continue
        add(name, pin)
        changed += 1
    return changed


def remove(name: str) -> bool:
    data = load()
    if data.pop(_key(name), None) is None:
        return False
    REVIEWERS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


def check(name: str, pin: str) -> tuple[str | None, str]:
    """-> (the reviewer's name as listed, "") if allowed, else (None, why): name | unknown | pin | locked.

    Demo mode (no list): any non-empty name is allowed, as typed."""
    name = " ".join(name.split())
    if not name:
        return None, "name"
    data = load()
    if not data:
        return name, ""
    rec = data.get(_key(name))
    if rec is None:
        return None, "unknown"
    k = _key(name)
    now = time.time()
    recent = [t for t in _FAILS.get(k, []) if now - t < LOCK_SECONDS]
    _FAILS[k] = recent
    if len(recent) >= MAX_FAILS:
        return None, "locked"
    want = rec["hash"]
    got = _hash(pin, bytes.fromhex(rec["salt"]), int(rec.get("iterations", ITERATIONS)))
    if not hmac.compare_digest(want, got):
        recent.append(now)
        return None, "pin"
    _FAILS.pop(k, None)
    return rec["name"], ""
