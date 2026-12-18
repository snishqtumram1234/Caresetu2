"""Family link to an approved fridge sheet: a QR code on the printed sheet opens it on the family's phone.

- The link holds a random token (128 bits from `secrets`): it cannot be guessed and holds no name or id.
- The link works only while the plan is still approved for the exact same summary text; an edit, a new
  Hindi line or a new approval of a changed text makes it stop working (the sheet says so, nothing else).
- Family PIN, always on: the day and month of discharge (DDMM, app/familypin.py), stored only as a salted
  hash; 5 wrong PINs in a row lock the link for 5 minutes.
- Pages are marked noindex / no-preview and carry no patient data in their title; link-preview robots
  (WhatsApp, iMessage, Telegram, Slack, ...) get an empty page (see main.py).
Kept in outputs/share_links.json (git-ignored, like approvals)."""

import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import time
from pathlib import Path

from caresetu import config

LINKS_PATH: Path = config.OUTPUTS_DIR / "share_links.json"
MAX_FAILS = 5
LOCK_SECONDS = 300
CODE_RE = re.compile(r"\d{4}")
_FAILS: dict[str, tuple[int, float]] = {}  # token -> (wrong codes in a row, locked until)

# robots that fetch a link to draw a preview in a chat app; they get a page with no plan on it
PREVIEW_BOTS = re.compile(
    r"whatsapp|facebookexternalhit|facebot|twitterbot|slackbot|telegrambot|discordbot|linkedinbot|skypeuripreview"
    r"|applebot|redditbot|pinterest|embedly|vkshare|googlebot|bingbot|duckduckbot|yandex|baiduspider|bot\b|crawler"
    r"|spider|preview",
    re.I,
)


def _load() -> dict:
    if LINKS_PATH.exists():
        return json.loads(LINKS_PATH.read_text(encoding="utf-8"))
    return {"secret": secrets.token_hex(32), "links": {}}


def _save(data: dict) -> None:
    LINKS_PATH.parent.mkdir(parents=True, exist_ok=True)
    LINKS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def _hash(code: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", code.encode(), bytes.fromhex(salt), 200_000).hex()


def code_problem(code: str) -> str | None:
    """None if the code can be used: exactly 4 digits (the family PIN, DDMM)."""
    return None if CODE_RE.fullmatch(code or "") else "code"


def for_summary(sid: str, text_sha256: str) -> tuple[str, dict] | None:
    """The live link of this summary for this exact text, if one was made."""
    for token, rec in _load()["links"].items():
        if rec["sid"] == sid and rec["text_sha256"] == text_sha256:
            return token, rec
    return None


def create(sid: str, text_sha256: str, reviewer: str, code: str = "") -> str:
    """A new link for this summary; any older link of the same summary stops working. `reviewer` is the
    random id of the reviewer's PIN (no names are kept)."""
    data = _load()
    data["links"] = {t: r for t, r in data["links"].items() if r["sid"] != sid}
    token = secrets.token_urlsafe(16)
    data["links"][token] = {
        "sid": sid,
        "text_sha256": text_sha256,
        "reviewer": reviewer,
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "code": None,
    }
    _save(data)
    if code:
        set_code(token, code)
    return token


def set_code(token: str, code: str) -> None:
    """Switch the code on (4 digits) or off (empty)."""
    data = _load()
    rec = data["links"].get(token)
    if rec is None:
        return
    if code:
        salt = secrets.token_hex(16)
        rec["code"] = {"salt": salt, "hash": _hash(code, salt)}
    else:
        rec["code"] = None
    _save(data)
    _FAILS.pop(token, None)


def has_code(token: str, code: str) -> bool:
    """True when the link's family PIN is already exactly this code (so setting it again changes nothing and
    phones that typed it stay open)."""
    rec = lookup(token)
    if not rec or not rec.get("code"):
        return False
    return hmac.compare_digest(_hash(code or "", rec["code"]["salt"]), rec["code"]["hash"])


def revoke(sid: str) -> None:
    data = _load()
    data["links"] = {t: r for t, r in data["links"].items() if r["sid"] != sid}
    _save(data)


def lookup(token: str) -> dict | None:
    if not token or len(token) > 64:
        return None
    return _load()["links"].get(token)


def check_code(token: str, code: str) -> str | None:
    """None when the code is right; else 'locked' or 'wrong'. Never logged."""
    rec = lookup(token)
    if rec is None:
        return "wrong"
    if not rec.get("code"):
        return None
    n, until = _FAILS.get(token, (0, 0.0))
    if until > time.time():
        return "locked"
    if hmac.compare_digest(_hash(code or "", rec["code"]["salt"]), rec["code"]["hash"]):
        _FAILS.pop(token, None)
        return None
    n += 1
    _FAILS[token] = (0, time.time() + LOCK_SECONDS) if n >= MAX_FAILS else (n, 0.0)
    return "locked" if n >= MAX_FAILS else "wrong"


def cookie_name(token: str) -> str:
    return "cs_" + hashlib.sha256(token.encode()).hexdigest()[:16]


def cookie_value(token: str) -> str:
    """Proof that this browser typed the right code: tied to the token and to the code now set."""
    data = _load()
    rec = data["links"].get(token) or {}
    code_hash = (rec.get("code") or {}).get("hash", "")
    return hmac.new(bytes.fromhex(data["secret"]), (token + code_hash).encode(), "sha256").hexdigest()


def unlocked(token: str, cookie: str | None) -> bool:
    rec = lookup(token)
    if rec is None:
        return False
    if not rec.get("code"):
        return True
    return bool(cookie) and hmac.compare_digest(cookie, cookie_value(token))


def lan_ip() -> str | None:
    """This computer's address on the Wi-Fi / hotspot (no packet is sent), or None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


def base_url(request_base: str) -> tuple[str, str]:
    """(base URL for the QR, where it came from). CARESETU_PUBLIC_URL wins; a localhost address is
    swapped for this computer's Wi-Fi / hotspot address so that a phone can reach it."""
    # Render sets RENDER_EXTERNAL_URL (https://<name>.onrender.com) on every web service
    env = os.environ.get("CARESETU_PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or ""
    env = env.strip().rstrip("/")
    if env:
        return env, "set"
    base = request_base.rstrip("/")
    m = re.match(r"(https?)://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$", base)
    if m:
        ip = lan_ip()
        if ip:
            return f"{m.group(1)}://{ip}{m.group(3) or ''}", "lan"
        return base, "local"
    return base, "request"


def qr_svg(url: str) -> str | None:
    """The QR code as inline SVG (black on white, prints in black and white), or None without segno."""
    try:
        import segno
    except ImportError:
        return None
    return segno.make(url, error="m").svg_inline(
        scale=3, border=2, dark="#000", light="#fff", omitsize=True, svgclass="qrimg"
    )
