"""Staff accounts: doctors and nurses sign in with a username and password that the admin gives them, and
approve a plan with their own PIN. The admin adds and removes accounts on the admin page (/admin).

Stored in outputs/accounts.json (git-ignored; never in the zip): a random account id ("U-3f9a1c"), the
username, the role (admin | doctor | nurse) and salted PBKDF2-SHA256 hashes of the password and the PIN.
Neither the password nor the PIN is ever kept, logged or shown. Approvals and logs record the account id.

A server with no lasting disk (Render's free plan) loses outputs/ on every restart: the admin page shows a
CARESETU_ACCOUNTS value (hashes only) to paste into the server's secret settings; the accounts in it are
loaded at every start.

The first admin: on this computer, /setup (shown when there are no accounts); on a server, the
CARESETU_ACCOUNTS secret made with `python FULL_CODE/scripts/add_account.py`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time

from caresetu import config

ACCOUNTS_PATH = config.OUTPUTS_DIR / "accounts.json"
ITERATIONS = 200_000
ROLES = ("doctor", "nurse", "admin")
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")
PIN_RE = re.compile(r"^\d{4,8}$")
MIN_PASSWORD = 8
MAX_FAILS = 5  # wrong passwords or PINs in a row (per browser address) before entry is locked
MAX_FAILS_ALL = 30  # wrong entries from all addresses together before every entry is locked (guessing)
LOCK_SECONDS = 300
_FAILS: dict[
    str, list[float]
] = {}  # who (client address) -> times of recent wrong entries (this process only)


def _hash(secret: str, salt: bytes, iterations: int = ITERATIONS) -> str:
    return hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, iterations).hex()


def _hashed(secret: str) -> dict:
    salt = os.urandom(16)
    return {"salt": salt.hex(), "iterations": ITERATIONS, "hash": _hash(secret, salt)}


def _same(secret: str, rec: dict) -> bool:
    got = _hash(secret, bytes.fromhex(rec["salt"]), int(rec.get("iterations", ITERATIONS)))
    return hmac.compare_digest(rec["hash"], got)


def load() -> dict[str, dict]:
    try:
        data = json.loads(ACCOUNTS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data: dict[str, dict]) -> None:
    ACCOUNTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    ACCOUNTS_PATH.write_text(json.dumps(data, indent=1), encoding="utf-8")


def enabled() -> bool:
    """True when at least one account exists: then every staff page needs a sign-in."""
    return bool(load())


def get(uid: str | None) -> dict | None:
    return load().get(uid or "")


def by_username(username: str) -> str | None:
    name = (username or "").strip().lower()
    return next((uid for uid, rec in load().items() if rec.get("username") == name), None)


def _new_id(data: dict) -> str:
    while True:
        uid = "U-" + os.urandom(3).hex()
        if uid not in data:
            return uid


def problem(username: str, password: str, role: str, pin: str) -> str | None:
    """Why this account cannot be made (None if it can)."""
    if not USERNAME_RE.match((username or "").strip().lower()):
        return "The username must be 3 to 32 letters, digits, dots, dashes or underscores."
    if by_username(username):
        return "This username is taken."
    if len(password or "") < MIN_PASSWORD:
        return f"The password must be at least {MIN_PASSWORD} characters."
    if role not in ROLES:
        return "Choose doctor, nurse or admin."
    if not PIN_RE.match(pin or ""):
        return "The approval PIN must be 4 to 8 digits."
    if pin in password:
        return "The PIN must not be part of the password."
    return None


def add(username: str, password: str, role: str, pin: str) -> str:
    """A new account -> its id. ValueError with the reason if it cannot be made."""
    why = problem(username, password, role, pin)
    if why:
        raise ValueError(why)
    data = load()
    uid = _new_id(data)
    data[uid] = {
        "username": username.strip().lower(),
        "role": role,
        "password": _hashed(password),
        "pin": _hashed(pin),
        "created": time.strftime("%Y-%m-%d"),
    }
    _save(data)
    return uid


def admins() -> list[str]:
    return [uid for uid, rec in load().items() if rec.get("role") == "admin"]


def remove(uid: str) -> bool:
    """Remove an account. The last admin cannot be removed (nobody could manage accounts then)."""
    data = load()
    if uid not in data or admins() == [uid]:
        return False
    data.pop(uid)
    _save(data)
    return True


def _locked(who: str) -> bool:
    now = time.time()
    recent = [t for t in _FAILS.get(who, []) if now - t < LOCK_SECONDS]
    everyone = [t for t in _FAILS.get("*", []) if now - t < LOCK_SECONDS]
    _FAILS[who], _FAILS["*"] = recent, everyone
    return len(recent) >= MAX_FAILS or len(everyone) >= MAX_FAILS_ALL


def _failed(who: str) -> None:
    now = time.time()
    _FAILS.setdefault(who, []).append(now)
    _FAILS.setdefault("*", []).append(now)


def sign_in(username: str, password: str, who: str = "") -> tuple[str | None, str]:
    """-> (account id, "") or (None, why): password | locked. The same answer for an unknown username and a
    wrong password, so that usernames cannot be guessed."""
    if _locked(who):
        return None, "locked"
    uid = by_username(username)
    rec = load().get(uid or "")
    if not rec or not _same(str(password or ""), rec["password"]):
        _failed(who)
        return None, "password"
    _FAILS.pop(who, None)
    return uid, ""


def pin_ok(uid: str | None, pin: str, who: str = "") -> tuple[bool, str]:
    """Is this the signed-in account's own approval PIN? -> (ok, why): pin | locked."""
    if _locked(who):
        return False, "locked"
    rec = load().get(uid or "")
    pin = str(pin or "").strip()
    if not rec or not PIN_RE.match(pin) or not _same(pin, rec["pin"]):
        _failed(who)
        return False, "pin"
    _FAILS.pop(who, None)
    return True, ""


def export() -> str:
    """The CARESETU_ACCOUNTS value: every account, hashes only, as one line of text."""
    raw = json.dumps(load(), separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def from_env(value: str | None = None) -> int:
    """Accounts from the CARESETU_ACCOUNTS secret (made by export() or scripts/add_account.py). An account
    whose username is already here is left as it is. -> how many were added."""
    value = (os.environ.get("CARESETU_ACCOUNTS", "") if value is None else value).strip()
    if not value:
        return 0
    try:
        incoming = json.loads(base64.urlsafe_b64decode(value.encode("ascii")))
    except (ValueError, UnicodeError):
        return 0
    if not isinstance(incoming, dict):
        return 0
    data = load()
    names = {rec.get("username") for rec in data.values()}
    added = 0
    for uid, rec in incoming.items():
        ok = (
            isinstance(rec, dict)
            and rec.get("role") in ROLES
            and USERNAME_RE.match(str(rec.get("username", "")))
        )
        if not ok or rec["username"] in names or not {"password", "pin"} <= set(rec):
            continue
        data[uid if uid not in data else _new_id(data)] = rec
        names.add(rec["username"])
        added += 1
    if added:
        _save(data)
    return added
