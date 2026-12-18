"""Reviewer PINs: who may sign in, approve a plan, save Hindi, edit a summary or make a family link.

PIN only: no names are stored or shown anywhere. The list lives in outputs/reviewers.json (git-ignored;
never in the zip). Each PIN is kept only as a salted PBKDF2-SHA256 hash under a random reviewer id
("R-3f9a1c"), which is what approvals and logs record. Add reviewers with:

    python FULL_CODE/scripts/add_reviewer.py --add        (asks for the PIN twice)

With no list (a fresh clone), the app runs in demo mode on this computer only: no sign-in, no PIN checked,
and every page says so. This is a demo safeguard, not hospital sign-in.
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
MAX_FAILS = 5  # wrong PINs in a row (per browser address) before PIN entry is locked
MAX_FAILS_ALL = 30  # wrong PINs from all addresses together before every PIN entry is locked (guessing)
LOCK_SECONDS = 300
PIN_RE = re.compile(r"^\d{4,8}$")
_FAILS: dict[str, list[float]] = {}  # who (client address) -> times of recent wrong PINs (this process only)


def _hash(pin: str, salt: bytes, iterations: int = ITERATIONS) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, iterations).hex()


def load() -> dict[str, dict]:
    try:
        data = json.loads(REVIEWERS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data: dict[str, dict]) -> None:
    clean = {rid: {k: v for k, v in rec.items() if k != "name"} for rid, rec in data.items()}
    REVIEWERS_PATH.parent.mkdir(parents=True, exist_ok=True)
    REVIEWERS_PATH.write_text(json.dumps(clean, indent=1), encoding="utf-8")


def forget_names() -> bool:
    """Lists made before v2.26 kept each reviewer's name: give every entry a random id and drop the name.
    The PIN hashes are kept, so every PIN still works. -> True if the file was changed."""
    data = load()
    if not any("name" in rec or not rid.startswith("R-") for rid, rec in data.items()):
        return False
    _save({(rid if rid.startswith("R-") else _new_id(data)): rec for rid, rec in data.items()})
    return True


def _new_id(data: dict) -> str:
    while True:
        rid = "R-" + os.urandom(3).hex()
        if rid not in data:
            return rid


def enabled() -> bool:
    """True when a reviewer list exists: sign-in and PINs are then checked."""
    return bool(load())


def _match(pin: str, data: dict[str, dict]) -> str | None:
    for rid, rec in data.items():
        got = _hash(pin, bytes.fromhex(rec["salt"]), int(rec.get("iterations", ITERATIONS)))
        if hmac.compare_digest(rec["hash"], got):
            return rid
    return None


def add(pin: str) -> str:
    """Add a reviewer PIN -> its new reviewer id. Two reviewers never share a PIN."""
    if not PIN_RE.match(pin):
        raise ValueError("the PIN must be 4 to 8 digits")
    data = load()
    if _match(pin, data):
        raise ValueError("this PIN is already on the list")
    salt = os.urandom(16)
    rid = _new_id(data)
    data[rid] = {"salt": salt.hex(), "iterations": ITERATIONS, "hash": _hash(pin, salt)}
    _save(data)
    return rid


def from_env(value: str | None = None) -> int:
    """Reviewer PINs from the CARESETU_REVIEWERS secret, for a server with no shell (Render):
    "2580; 7391" (older "Name=2580" entries work too: the name is ignored). A PIN already on the list is
    skipped. -> how many were added. PINs are never printed."""
    value = os.environ.get("CARESETU_REVIEWERS", "") if value is None else value
    added = 0
    for entry in value.split(";"):
        pin = entry.rpartition("=")[2].strip()
        if not PIN_RE.match(pin) or _match(pin, load()):
            continue
        add(pin)
        added += 1
    return added


def remove(pin: str) -> bool:
    data = load()
    rid = _match(pin, data)
    if rid is None:
        return False
    data.pop(rid)
    _save(data)
    return True


def check(pin: str, who: str = "") -> tuple[str | None, str]:
    """-> (reviewer id, "") if the PIN is on the list, else (None, why): pin | locked.
    `who` (the browser's address) is what a lockout applies to. Demo mode (no list): ("demo", "")."""
    data = load()
    if not data:
        return "demo", ""
    now = time.time()
    recent = [t for t in _FAILS.get(who, []) if now - t < LOCK_SECONDS]
    everyone = [t for t in _FAILS.get("*", []) if now - t < LOCK_SECONDS]
    _FAILS[who], _FAILS["*"] = recent, everyone
    if len(recent) >= MAX_FAILS or len(everyone) >= MAX_FAILS_ALL:
        return None, "locked"
    rid = _match(str(pin).strip(), data) if PIN_RE.match(str(pin).strip()) else None
    if rid is None:
        recent.append(now)
        everyone.append(now)
        return None, "pin"
    _FAILS.pop(who, None)
    return rid, ""
