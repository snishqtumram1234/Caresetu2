"""CareSetu web app. The flow: 1 sign in (username and password from the admin) -> 2 upload a summary (PDF,
TXT, MD or JSON) and choose the patient's language (Hindi or Telugu; English is always included) -> 3 review
and approve with your PIN -> 4 the fridge sheet, week timetable and voice in that language and English only.

Run from FULL_CODE:   uvicorn app.main:app --reload
Same engine as the submission (caresetu.pipeline.process). No database (demo tool, synthetic data). Staff
accounts are kept in outputs/accounts.json (app/accounts.py); an approval needs the signed-in person's own
PIN. Approvals are kept in outputs/approvals.json under the account's random id, tied to a
fingerprint of the summary text (a changed text loses its approval), and every approval or edit is appended
to outputs/approvals_log.jsonl. Pasted and edited summaries live in memory for the running process only.
"""

from __future__ import annotations

import base64
import contextvars
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import sys
import threading
import time
import urllib.parse
from contextlib import asynccontextmanager
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # FULL_CODE on the path when started from anywhere

from caresetu import config, mt_hi, speech_en, speech_hi, speech_te, writer_hi  # noqa: E402
from caresetu import phrases_hi as P  # noqa: E402
from caresetu.pipeline import process  # noqa: E402

from . import accounts, audio, familypin, share, uploads, views  # noqa: E402

MT_CACHE_PATH = config.OUTPUTS_DIR / "mt_cache.json"  # checked machine Hindi, kept across restarts
MT_STATUS = {"state": "not started", "saved": 0, "seconds": None}


def _warm_translator() -> None:
    MT_STATUS["state"] = "loading"
    MT_STATUS["saved"] = mt_hi.use_disk_cache(MT_CACHE_PATH)
    secs = mt_hi.warm_up()
    MT_STATUS.update(state="not installed" if secs is None else "ready", seconds=secs)


@asynccontextmanager
async def _lifespan(_app):
    """At start-up, load the optional translator in the background, so the first pasted summary need not."""
    threading.Thread(target=_warm_translator, daemon=True).start()
    yield


app = FastAPI(title="CareSetu 2.0", lifespan=_lifespan)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

# Who may open the staff pages (upload, review, approve, edit, sheet tools, admin):
# - accounts exist (outputs/accounts.json, or the CARESETU_ACCOUNTS secret on Render): only a browser signed
#   in with a username and password (/login). The login page is always the first page.
# - no accounts yet, on this computer: demo mode (the default, so a judge can open it with no account): no
#   sign-in and no approval PIN. With CARESETU_DEMO=0, /login sends to /setup (make the first admin account)
#   instead. From anywhere else the staff pages are closed. A request through a proxy or tunnel
#   (X-Forwarded-For, Forwarded, CF-Connecting-IP, X-Real-IP) is never "this computer".
# Family links (/f/...) and the style files are open; a family link has its own PIN.
LOCAL_CLIENTS = {"127.0.0.1", "::1", "localhost", "testclient"}
FAMILY_PATHS = ("/f/", "/static/")
OPEN_PATHS = ("/login", "/logout", "/setup")
PROXY_HEADERS = ("x-forwarded-for", "forwarded", "cf-connecting-ip", "x-real-ip")
SESSION_COOKIE = "cs_staff"
SESSION_IDLE_MINUTES = 30  # a sign-in ends after 30 minutes with no click, or when the browser closes
_SESSION_KEY = secrets.token_bytes(32)  # a restart signs everybody out
CLIENT: contextvars.ContextVar[str] = contextvars.ContextVar("client", default="")
ACCOUNT: contextvars.ContextVar[str | None] = contextvars.ContextVar("account", default=None)


def _client_id(request: Request) -> str:
    """Who a PIN lockout applies to. Behind a proxy (Render) the last X-Forwarded-For entry is the address the
    proxy itself saw; the entries before it are typed by the visitor and could be faked."""
    fwd = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    return fwd or (request.client.host if request.client else "")


def _sign(value: str) -> str:
    return hmac.new(_SESSION_KEY, value.encode(), hashlib.sha256).hexdigest()


def session_cookie(rid: str) -> str:
    value = f"{rid}|{int(time.time()) + SESSION_IDLE_MINUTES * 60}"
    return f"{value}|{_sign(value)}"


def session_reviewer(request: Request) -> str | None:
    """The signed-in account's id, or None (bad, old or forged cookie, or an account removed since)."""
    raw = request.cookies.get(SESSION_COOKIE, "")
    rid, _, rest = raw.partition("|")
    expiry, _, sig = rest.partition("|")
    if not (rid and expiry.isdigit() and hmac.compare_digest(sig, _sign(f"{rid}|{expiry}"))):
        return None
    if int(expiry) < time.time() or rid not in accounts.load():
        return None
    return rid


def _set_session(response, request: Request, rid: str) -> None:
    """The sign-in cookie: a browser-session cookie (no max age, so closing the browser ends it), signed, with
    an expiry 30 minutes ahead that every staff page view moves forward (idle sign-out)."""
    https = request.headers.get("x-forwarded-proto") == "https" or request.url.scheme == "https"
    response.set_cookie(SESSION_COOKIE, session_cookie(rid), httponly=True, samesite="lax", secure=https)


def _this_computer(request: Request) -> bool:
    client = request.client.host if request.client else ""
    return client in LOCAL_CLIENTS and not any(h in request.headers for h in PROXY_HEADERS)


def demo_mode() -> bool:
    """No accounts and CARESETU_DEMO not "0" (the default): this computer only, no sign-in and no PIN.
    Once any staff account exists, sign-in is required again."""
    return not accounts.enabled() and os.environ.get("CARESETU_DEMO", "1").strip() != "0"


def _staff_allowed(request: Request) -> str:
    """ "ok", "login" (sign in first, or make the first admin account on this computer) or "closed"."""
    if accounts.enabled():
        return "ok" if session_reviewer(request) else "login"
    if _this_computer(request):
        return "ok" if demo_mode() else "login"
    return "closed"


@app.middleware("http")
async def _guard(request: Request, call_next):
    path = request.url.path
    family = path.startswith(FAMILY_PATHS)
    CLIENT.set(_client_id(request))
    rid = None
    request.state.signed_in = False
    request.state.account = None
    if not family and not path.startswith(OPEN_PATHS):
        state = _staff_allowed(request)
        rid = session_reviewer(request) if state == "ok" and accounts.enabled() else None
        request.state.signed_in = rid is not None
        request.state.account = accounts.get(rid)
        if state == "login":
            if request.method == "GET":
                return RedirectResponse("/login?next=" + urllib.parse.quote(path), status_code=303)
            return PlainTextResponse("Sign in first (/login).", status_code=401)
        if state == "closed":
            return PlainTextResponse(
                "Not available from this network: no staff accounts are set up.", status_code=403
            )
    ACCOUNT.set(rid)
    response = await call_next(request)
    cookies_set = b" ".join(v for k, v in response.raw_headers if k == b"set-cookie")
    if rid and SESSION_COOKIE.encode() not in cookies_set:
        _set_session(response, request, rid)  # still active: the 30 idle minutes start again
    response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive, nosnippet"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if family and not path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response


templates = Jinja2Templates(directory=HERE / "templates")
templates.env.globals["UI"] = views.UI  # the locked notice shows both languages
templates.env.globals["telugu_on"] = views.telugu_on  # the Telugu draft's links show only when switched on
templates.env.globals["LANG_WORDS"] = {"en": "English", "hi": "हिंदी", "te": "తెలుగు"}
templates.env.globals["demo_mode"] = demo_mode  # the stepper names no sign-in or PIN in demo mode

PASTED: dict[str, str] = {}  # id -> pasted summary text
# a pasted or edited summary: the pack's longest is 5,341 characters; anything far longer is refused
MAX_SUMMARY_CHARS = 50_000


def summary_text_problem(text: str) -> str | None:
    """Why a pasted or edited summary text is refused, or None when it is fine."""
    if not text.strip():
        return "The summary is empty: paste the discharge summary text."
    if len(text) > MAX_SUMMARY_CHARS:
        return f"The summary is too long ({len(text):,} characters; at most {MAX_SUMMARY_CHARS:,})."
    return None


EDITED_FROM: dict[str, tuple[str, str]] = {}  # edited id -> (original id, reviewer)
APPROVED: dict[
    str, set[str]
] = {}  # id -> approved review-item keys (+ "plan" when the whole plan is signed off)
APPROVAL_INFO: dict[str, dict] = {}  # id -> {"reviewer", "time", "text_sha256"}
APPROVALS_PATH = config.OUTPUTS_DIR / "approvals.json"
APPROVAL_LOG = config.OUTPUTS_DIR / "approvals_log.jsonl"
HINDI_MEMORY_PATH = (
    config.OUTPUTS_DIR / "hindi_memory.json"
)  # key(sentence) -> {"en", "hi", "reviewer", "time"}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _log(entry: dict) -> None:
    APPROVAL_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(APPROVAL_LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def save_approvals() -> None:
    data = {sid: {**APPROVAL_INFO.get(sid, {}), "keys": sorted(keys)} for sid, keys in APPROVED.items()}
    APPROVALS_PATH.parent.mkdir(parents=True, exist_ok=True)
    APPROVALS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def _named(who) -> bool:
    return bool(who) and not str(who).startswith(("R-", "demo"))


def forget_saved_names() -> None:
    """Approvals and family links saved before v2.26 kept the reviewer's typed name: drop it (PIN only now).
    Every entry is kept; only the name is replaced. The append-only audit log is not rewritten."""
    if APPROVALS_PATH.exists():
        data = json.loads(APPROVALS_PATH.read_text(encoding="utf-8"))
        if any(_named(rec.get("reviewer")) for rec in data.values()):
            for rec in data.values():
                if _named(rec.get("reviewer")):
                    rec["reviewer"] = "R-before-pin-only"
            APPROVALS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    links = share._load()
    if any(_named(rec.get("reviewer")) for rec in links["links"].values()):
        for rec in links["links"].values():
            if _named(rec.get("reviewer")):
                rec["reviewer"] = "R-before-pin-only"
        share._save(links)


def load_approvals() -> None:
    """Approvals from disk; one whose summary text has changed since (or is unknown now) is dropped."""
    if not APPROVALS_PATH.exists():
        return
    for sid, rec in json.loads(APPROVALS_PATH.read_text(encoding="utf-8")).items():
        try:
            text = _text(sid)
        except HTTPException:
            continue
        if rec.get("text_sha256") != _sha(text):
            continue
        APPROVED[sid] = set(rec.get("keys", []))
        APPROVAL_INFO[sid] = {k: rec[k] for k in ("reviewer", "time", "text_sha256") if k in rec}


def load_hindi_memory() -> None:
    """Hindi typed by reviewers earlier; used by the Hindi writer in this app only."""
    if HINDI_MEMORY_PATH.exists():
        for k, rec in json.loads(HINDI_MEMORY_PATH.read_text(encoding="utf-8")).items():
            P.LEARNED[k] = rec["hi"]


_NUM_RE = re.compile(r"\d+(?:[.,/]\d+)*")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def hindi_problem(en: str, hi: str) -> str | None:
    """Why typed Hindi cannot be kept (None if it can): it must be Hindi script and keep every number."""
    letters = [c for c in hi if c.isalpha()]
    deva = sum("\u0900" <= c <= "\u097f" for c in letters)
    if not letters or deva < len(letters) / 2:
        return "script"
    if sorted(_NUM_RE.findall(en)) != sorted(_NUM_RE.findall(hi.translate(_DEVANAGARI_DIGITS))):
        return "numbers"
    return None


REFUSED = {
    "pin": "Wrong PIN: type your own approval PIN. After 5 wrong tries in a row, entry is locked for"
    " 5 minutes.",
    "locked": "Too many wrong tries: entry is locked for 5 minutes.",
}


def _reviewer(form, sid: str) -> tuple[str | None, str]:
    """The signed-in account's random id if the PIN is that account's own approval PIN ("demo" in demo
    mode). A refused attempt is logged with the reason, never the PIN."""
    if demo_mode():
        return "demo", ""
    uid = ACCOUNT.get()
    ok, why = accounts.pin_ok(uid, str(form.get("pin", "")), CLIENT.get())
    if not ok:
        _log({"action": "pin_refused", "summary_id": sid, "reviewer": uid, "why": why, "time": _now()})
        return None, why
    return uid, ""


def untranslated(sid: str) -> list[str]:
    return writer_hi.fallbacks(_result(sid).plan)


@lru_cache(maxsize=1)
def _summaries() -> dict[str, str]:
    try:
        return config.load_summaries()
    except FileNotFoundError:
        return {}


@lru_cache(maxsize=1)
def _splits() -> dict[str, list[str]]:
    out = {}
    for split in ("dev", "test", "unlabelled"):
        try:
            out[split] = config.load_split_ids(split)
        except (FileNotFoundError, KeyError):
            out[split] = []
    return out


def _text(sid: str) -> str:
    if sid in PASTED:
        return PASTED[sid]
    text = _summaries().get(sid)
    if text is None:
        raise HTTPException(status_code=404, detail=f"Unknown summary id {sid}")
    return text


@lru_cache(maxsize=256)
def _result_cached(sid: str, text: str):
    return process(sid, text)


def _result(sid: str):
    return _result_cached(sid, _text(sid))


def is_approved(sid: str) -> bool:
    res = _result(sid)
    done = APPROVED.get(sid, set())
    return "plan" in done and all(item.key in done for item in views.review_items(res))


LOGIN_MESSAGES = {
    "password": "Wrong username or password.",
    "locked": REFUSED["locked"],
    "out": "Signed out. Sign in to go on.",
    "none": "No staff accounts are set up on this server yet: the admin adds them (CARESETU_ACCOUNTS).",
}


def _safe_next(target: str) -> str:
    return target if target.startswith("/") and not target.startswith("//") and "\\" not in target else "/"


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, next: str = "/", msg: str = ""):
    """Page 1: every visit starts here. Username and password, given by the admin."""
    if not accounts.enabled():
        if demo_mode():
            return RedirectResponse(_safe_next(next), status_code=303)
        if _this_computer(request):
            return RedirectResponse("/setup", status_code=303)
        msg = "none"
    ctx = {"next": _safe_next(next), "message": LOGIN_MESSAGES.get(msg, ""), "mode": "staff"}
    return templates.TemplateResponse(request, "login.html", ctx)


@app.post("/login")
async def login(request: Request):
    form = await request.form()
    target = _safe_next(str(form.get("next", "/")))
    uid, why = accounts.sign_in(str(form.get("username", "")), str(form.get("password", "")), CLIENT.get())
    if not uid:
        _log({"action": "sign_in_refused", "why": why, "time": _now()})
        q = urllib.parse.urlencode({"next": target, "msg": why})
        return RedirectResponse(f"/login?{q}", status_code=303)
    _log({"action": "sign_in", "reviewer": uid, "time": _now()})
    r = RedirectResponse(target, status_code=303)
    _set_session(r, request, uid)
    return r


@app.post("/logout")
def logout():
    """The sign-out button (top right): ends this browser's sign-in and goes back to the login page."""
    r = RedirectResponse("/login?msg=out", status_code=303)
    r.delete_cookie(SESSION_COOKIE)
    return r


def _setup_open(request: Request) -> bool:
    return not accounts.enabled() and _this_computer(request)


@app.get("/setup", response_class=HTMLResponse)
def setup_page(request: Request, error: str = ""):
    """First start on this computer: make the first admin account. Gone once any account exists."""
    if not _setup_open(request):
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(request, "setup.html", {"error": error, "mode": "staff"})


@app.post("/setup")
async def setup(request: Request):
    if not _setup_open(request):
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    pw, pin = str(form.get("password", "")), str(form.get("pin", ""))
    if pw != str(form.get("password2", "")):
        return RedirectResponse("/setup?" + urllib.parse.urlencode({"error": "The passwords differ."}), 303)
    try:
        uid = accounts.add(str(form.get("username", "")), pw, "admin", pin)
    except ValueError as e:
        return RedirectResponse("/setup?" + urllib.parse.urlencode({"error": str(e)}), 303)
    _log({"action": "account_added", "account": uid, "role": "admin", "by": "setup", "time": _now()})
    r = RedirectResponse("/admin", status_code=303)
    _set_session(r, request, uid)
    return r


def _admin_only(request: Request) -> None:
    acc = request.state.account
    if not acc or acc.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admins only.")


ADMIN_MESSAGES = {
    "added": ("ok", "✔ Account added. Give the person their username, password and PIN in private."),
    "removed": ("ok", "✔ Account removed. That person can no longer sign in."),
    "last-admin": ("err", "✖ Not removed: this is the last admin account."),
    "self": ("err", "✖ Not removed: you cannot remove the account you are signed in with."),
    "pin": ("err", "✖ Not done: " + REFUSED["pin"]),
    "locked": ("err", "✖ Not done: " + REFUSED["locked"]),
}


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request, msg: str = "", error: str = ""):
    """Admin: add and remove doctor, nurse and admin accounts. Passwords and PINs are never shown."""
    _admin_only(request)
    people = sorted(accounts.load().items(), key=lambda kv: (kv[1]["role"], kv[1]["username"]))
    kind, text = ADMIN_MESSAGES.get(msg, ("err", error) if error else ("", ""))
    ctx = {
        "people": people,
        "me": ACCOUNT.get(),
        "message": text,
        "message_kind": kind,
        "export": accounts.export(),
        "mode": "staff",
    }
    return templates.TemplateResponse(request, "admin.html", ctx)


@app.post("/admin/add")
async def admin_add(request: Request):
    _admin_only(request)
    form = await request.form()
    ok, why = accounts.pin_ok(ACCOUNT.get(), str(form.get("admin_pin", "")), CLIENT.get())
    if not ok:
        return RedirectResponse(f"/admin?msg={why}", 303)
    try:
        uid = accounts.add(
            str(form.get("username", "")),
            str(form.get("password", "")),
            str(form.get("role", "")),
            str(form.get("pin", "")),
        )
    except ValueError as e:
        return RedirectResponse("/admin?" + urllib.parse.urlencode({"error": f"✖ Not added: {e}"}), 303)
    role = accounts.get(uid)["role"]
    _log({"action": "account_added", "account": uid, "role": role, "by": ACCOUNT.get(), "time": _now()})
    return RedirectResponse("/admin?msg=added", 303)


@app.post("/admin/remove")
async def admin_remove(request: Request):
    _admin_only(request)
    form = await request.form()
    ok, why = accounts.pin_ok(ACCOUNT.get(), str(form.get("admin_pin", "")), CLIENT.get())
    if not ok:
        return RedirectResponse(f"/admin?msg={why}", 303)
    uid = str(form.get("account", ""))
    if uid == ACCOUNT.get():
        return RedirectResponse("/admin?msg=self", 303)
    if not accounts.remove(uid):
        return RedirectResponse("/admin?msg=last-admin", 303)
    _log({"action": "account_removed", "account": uid, "by": ACCOUNT.get(), "time": _now()})
    return RedirectResponse("/admin?msg=removed", 303)


@app.get("/", response_class=HTMLResponse)
def index(request: Request, error: str = ""):
    """Page 2: upload the discharge summary and choose the patient's language."""
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "error": error,
            "mt": MT_STATUS,
            "kinds": ", ".join(k.lstrip(".").upper() for k in uploads.KINDS),
            "accept": ",".join(uploads.KINDS),
            "telugu": views.telugu_on(),
        },
    )


@app.get("/samples", response_class=HTMLResponse)
def samples(request: Request, n: int = 10, seed: int | None = None):
    """A slider of n random summaries: source on the left, what the engine produced on the right.

    Random on every visit; the seed is shown and can be passed back (?seed=...) to see the same set again."""
    ids = sorted(_summaries())
    if seed is None:
        seed = random.SystemRandom().randrange(1, 1_000_000)
    n = max(1, min(n, 30, len(ids))) if ids else 0
    pick = random.Random(seed).sample(ids, n) if n else []
    split_of = {i: s for s, lst in _splits().items() for i in lst}
    slides = [views.sample_model(_result(sid), split_of.get(sid, "")) for sid in pick]
    return templates.TemplateResponse(request, "samples.html", {"slides": slides, "seed": seed, "n": n})


@app.post("/open")
def open_summary(summary_id: str = Form(...)):
    sid = summary_id.strip()
    _text(sid)  # 404 if unknown
    return RedirectResponse(f"/review/{sid}", status_code=303)


LANG_PREF: dict[str, str] = {}  # summary id -> the patient's language chosen at upload: Hindi or Telugu


def pref_lang(sid: str) -> str:
    """The patient's language: Hindi or Telugu (English is always given as well). Hindi when none was chosen
    (a pack id), and Hindi again if Telugu is switched off after the upload."""
    return _lang(LANG_PREF.get(sid, "hi"))


def _new_summary(text: str, lang) -> str:
    sid = f"PASTED-{len(PASTED) + 1:04d}"
    PASTED[sid] = text
    LANG_PREF[sid] = _lang(lang) if lang in ("hi", "te") else "hi"
    return sid


@app.post("/paste")
def paste(text: str = Form(...), lang: str = Form("hi")):
    problem = summary_text_problem(text)
    if problem:
        return PlainTextResponse(problem, status_code=413 if text.strip() else 400)
    return RedirectResponse(f"/review/{_new_summary(text, lang)}", status_code=303)


@app.post("/upload")
async def upload(
    file: Annotated[UploadFile | None, File()] = None, text: str = Form(""), lang: str = Form("hi")
):
    """Page 2 -> page 3: read the uploaded file (or the pasted text), keep the language, open the review."""
    back = "/?"
    try:
        if file is not None and file.filename:
            data = await file.read(uploads.MAX_BYTES + 1)
            text = await run_in_threadpool(uploads.read_upload, file.filename, data)
        elif not text.strip():
            raise uploads.UploadError("Choose a file to upload (or paste the summary text).")
    except uploads.UploadError as e:
        return RedirectResponse(back + urllib.parse.urlencode({"error": str(e)}), status_code=303)
    problem = summary_text_problem(text)
    if problem:
        return RedirectResponse(back + urllib.parse.urlencode({"error": problem}), status_code=303)
    sid = _new_summary(text, lang)
    _log(
        {
            "action": "upload",
            "summary_id": sid,
            "language": LANG_PREF[sid],
            "reviewer": ACCOUNT.get(),
            "time": _now(),
        }
    )
    return RedirectResponse(f"/review/{sid}", status_code=303)


@app.get("/review/{sid}", response_class=HTMLResponse)
def review(request: Request, sid: str, error: str = ""):
    res = _result(sid)
    rows = views.med_rows(res, "en")
    return templates.TemplateResponse(
        request,
        "review.html",
        {
            "sid": sid,
            "res": res,
            "plan": res.plan,
            "line": res.line,
            "reading": views.reading_level(res.line),
            "rows": rows,
            "items": views.review_items(res),
            "remarks": views.remarks(res),
            "approved": APPROVED.get(sid, set()),
            "is_approved": is_approved(sid),
            "info": APPROVAL_INFO.get(sid, {}),
            "error": error,
            "edited_from": EDITED_FROM.get(sid),
            "untranslated": untranslated(sid),
            "machine": list(res.plan.machine_hi.items()),
            "pin_needed": not demo_mode(),
            "text": _text(sid),
            "pref": pref_lang(sid),
            "source": views.highlighted_source(res),
        },
    )


@app.post("/review/{sid}/approve")
async def approve(request: Request, sid: str):
    res = _result(sid)
    form = await request.form()
    keys = {item.key for item in views.review_items(res)}
    reviewer, why = _reviewer(form, sid)
    if not reviewer:
        return RedirectResponse(f"/review/{sid}?error=reviewer-{why}", 303)
    ticked = {k for k in form.keys() if k in keys or k == "plan"}
    APPROVED[sid] = ticked
    APPROVAL_INFO[sid] = {"reviewer": reviewer, "time": _now(), "text_sha256": _sha(_text(sid))}
    save_approvals()
    _log(
        {
            "action": "approve",
            "language": pref_lang(sid),
            "summary_id": sid,
            "reviewer": reviewer,
            "time": APPROVAL_INFO[sid]["time"],
            "ticked": sorted(ticked),
            "approved": is_approved(sid),
            "text_sha256": APPROVAL_INFO[sid]["text_sha256"],
        }
    )
    if is_approved(sid):  # page 3 -> page 4: the fridge sheet in the patient's language
        return RedirectResponse(f"/sheet/{sid}?lang={pref_lang(sid)}", status_code=303)
    return RedirectResponse(f"/review/{sid}", status_code=303)


@app.post("/review/{sid}/hindi")
async def teach_hindi(request: Request, sid: str):
    """The reviewer types the Hindi for lines the Hindi sheet kept in English, or corrects a line the offline
    translator made. Kept (with their name) in outputs/hindi_memory.json and used for every later summary with
    the same sentence, before any machine Hindi. Hindi script only, and every number must match."""
    form = await request.form()
    reviewer, why = _reviewer(form, sid)
    if not reviewer:
        return RedirectResponse(f"/review/{sid}?error=reviewer-{why}", 303)
    machine = dict(_result(sid).plan.machine_hi)
    known = set(untranslated(sid)) | set(machine)
    memory = json.loads(HINDI_MEMORY_PATH.read_text(encoding="utf-8")) if HINDI_MEMORY_PATH.exists() else {}
    problems, saved = [], 0
    for name in form.keys():
        if not name.startswith("en_"):
            continue
        en, hi = str(form.get(name, "")).strip(), str(form.get("hi_" + name[3:], "")).strip()
        if not hi or en not in known or hi.rstrip("।. ") == machine.get(en):
            continue  # empty, not a line of this plan, or the machine Hindi left as it was
        why = hindi_problem(en, hi)
        if why:
            problems.append(why)
            continue
        rec = {"en": en, "hi": hi.rstrip("।. "), "reviewer": reviewer, "time": _now()}
        if en in machine:
            rec["replaces_machine"] = machine[en]
        memory[P.key(en)] = rec
        P.LEARNED[P.key(en)] = rec["hi"]
        _log({"action": "hindi_correction" if en in machine else "hindi", "summary_id": sid, **rec})
        saved += 1
    if saved:
        HINDI_MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        HINDI_MEMORY_PATH.write_text(json.dumps(memory, ensure_ascii=False, indent=1), encoding="utf-8")
        _result_cached.cache_clear()
        APPROVED.pop(sid, None)  # the Hindi sheet changed: approve it again
        save_approvals()
    if problems:
        return RedirectResponse(f"/review/{sid}?error=hindi-{problems[0]}", status_code=303)
    return RedirectResponse(f"/review/{sid}", status_code=303)


@app.post("/review/{sid}/edit")
def edit(sid: str, text: str = Form(...), pin: str = Form("")):
    """The reviewer corrects the source text and the engine runs again; values still come only from text."""
    _text(sid)  # 404 if unknown
    problem = summary_text_problem(text)
    if problem:
        return PlainTextResponse(problem, status_code=413 if text.strip() else 400)
    name, why = _reviewer({"pin": pin}, sid)
    if not name:
        return PlainTextResponse(REFUSED[why], status_code=403)
    new = f"EDIT-{len(PASTED) + 1:04d}"
    PASTED[new] = text
    LANG_PREF[new] = pref_lang(sid)
    EDITED_FROM[new] = (sid, name)
    _log({"action": "edit", "summary_id": new, "from": sid, "reviewer": name, "time": _now()})
    return RedirectResponse(f"/review/{new}", status_code=303)


LANG_NAMES = {"hi": "Hindi", "en": "English", "te": "Telugu"}
SPEECH = {"hi": speech_hi, "en": speech_en, "te": speech_te}


def _lang(value) -> str:
    """'en', 'te' (only while the Telugu draft is switched on) or 'hi'."""
    if value == "en":
        return "en"
    return "te" if value == "te" and views.telugu_on() else "hi"


def _langs(sid: str = "") -> tuple[str, ...]:
    """The two languages of a plan: the patient's language (Hindi or Telugu, chosen at upload) and English,
    which is always given. Only these two get a sheet, a week page and a voice: no ElevenLabs credits are
    spent on a third language."""
    return (pref_lang(sid), "en")


def _plan_lang(sid: str, value) -> str:
    """A language this plan is shown in: the one asked for if it is one of its two, else the patient's."""
    lang = _lang(value) if value else ""
    return lang if lang in _langs(sid) else pref_lang(sid)


def _speech(res, lang: str) -> tuple[str, list[str]]:
    """The checked speech text of the approved sheet in this language -> (text, problems)."""
    return SPEECH[lang].build(views.sheet_model(res, lang))


def _audio_file(res, lang: str = "hi", cloud_only: bool = False):
    """(path, engine) of the audio made from this plan's exact checked speech text, or None.
    cloud_only: the ElevenLabs file only (what a family link plays)."""
    text, problems = _speech(res, lang)
    if problems:
        return None
    found = audio.existing(text)
    if found and cloud_only and found[1] != "cloud":
        p = audio.path_for(text, "cloud")
        return (p, "cloud") if p.exists() and p.stat().st_size > 0 else None
    return found


VOICE_NOTES: dict[str, tuple[str, str]] = {}  # sid -> (kind, message) after the last family-link press


def _make_voice(sid: str, res, who: str, consent: bool) -> tuple[str, str]:
    """The ElevenLabs audio of the approved plan, Hindi and English, made when the family link is made or
    changed. Never the offline voice (the family link plays ElevenLabs only). Each file is made once: a plan
    already voiced costs nothing. -> (kind, message) for the family-link card."""
    todo = []
    for lang in _langs(sid):
        text, problems = _speech(res, lang)
        if problems:
            return "err", "✖ Voice not made: the spoken words did not match the sheet. Nothing was sent."
        if _audio_file(res, lang, cloud_only=True) is None:
            todo.append((lang, text))
    names = " and ".join(LANG_NAMES[lg] for lg in _langs(sid))
    if not todo:
        return "ok", f"✔ The voice ({names}, ElevenLabs) is ready on the family link."
    if not audio.cloud_ready():
        return "warn", "⚠ Voice not made: no ElevenLabs key is set (ELEVENLABS_API_KEY)."
    if not consent:
        return "warn", "⚠ Voice not made: tick the box to agree that the plan's text is sent to ElevenLabs."
    for lang, text in todo:
        try:
            audio.make(text, "cloud", lang, fallback=False)
        except audio.AudioError as e:
            _log(
                {
                    "action": "audio_failed",
                    "summary_id": sid,
                    "language": lang,
                    "reviewer": who,
                    "why": str(e),
                    "time": _now(),
                }
            )
            return "err", f"✖ Voice not made ({LANG_NAMES[lang]}): {e}"
        _log(
            {
                "action": "audio_made",
                "summary_id": sid,
                "language": lang,
                "reviewer": who,
                "engine": "cloud",
                "sent_to_elevenlabs": True,
                "characters": len(text),
                "speech_sha256": _sha(text),
                "time": _now(),
            }
        )
    return "ok", f"✔ Voice made in {names} (ElevenLabs). The family hears it on the link."


@app.get("/audio/{sid}")
def get_audio(sid: str, download: int = 0, lang: str = ""):
    """The audio file, only for an approved plan and only if it was made from today's exact text."""
    lang = _plan_lang(sid, lang)
    if not is_approved(sid):
        raise HTTPException(status_code=403, detail="The plan is not approved.")
    found = _audio_file(_result(sid), lang)
    if not found:
        raise HTTPException(status_code=404, detail="No audio has been made for this plan yet.")
    path, engine = found
    ext = path.suffix
    name = LANG_NAMES[lang].lower()
    return FileResponse(
        path,
        media_type="audio/mpeg" if ext == ".mp3" else "audio/wav",
        filename=f"care-plan-{name}{ext}" if download else None,
        content_disposition_type="attachment" if download else "inline",
    )


def _speech_text(res, lang: str) -> str:
    """What the Listen button reads: for Hindi the checked speech text of the approved plan (numbers as words,
    no name, no ids; empty when the check fails, and then there is no Listen button), for English the plain
    English plan."""
    if lang in ("hi", "te"):
        text, problems = SPEECH[lang].build(views.sheet_model(res, lang))
        return "" if problems else text
    return res.line["plain_text_en"]


def _sheet_ctx(sid: str, lang: str, mode: str):
    res = _result(sid)
    ctx = views.sheet_model(res, lang)
    ctx.update(
        {
            "sid": sid,
            "approved": is_approved(sid),
            "info": APPROVAL_INFO.get(sid, {}),
            "mode": mode,
            "langs": ("en", pref_lang(sid)),
        }
    )
    ctx["speech_text"] = _speech_text(res, lang) if ctx["approved"] else ""
    return res, ctx


SHARE_MESSAGES = {
    "made": ("ok", "✔ Family link made. Print the sheet: its QR code is at the top."),
    "changed": ("ok", "✔ Family link updated."),
    "revoked": ("ok", "✔ The link was stopped. Printed QR codes no longer open the sheet."),
    "no-date": ("err", "✖ Not done: the summary has no discharge date, so there is no family PIN."),
    "no-link": ("err", "✖ Not done: make the family link first."),
    "not-approved": ("err", "✖ Not done: the plan must be approved first."),
    **{f"reviewer-{k}": ("err", f"✖ Not done. {v}") for k, v in REFUSED.items()},
}


def _share_state(request: Request, sid: str, msg: str, lang: str = "hi") -> dict:
    base, src = share.base_url(str(request.base_url))
    note = {
        "set": f"Link address (CARESETU_PUBLIC_URL): {base}.",
        "lan": f"Link address: {base}, this computer on the Wi-Fi or phone hotspot. Phones on the same"
        " network can open it only if the app was started with --host 0.0.0.0. Review pages still answer"
        " only on this"
        " computer.",
        "local": "No Wi-Fi or hotspot address found: the link opens on this computer only. Join a Wi-Fi or a"
        " phone hotspot, or set CARESETU_PUBLIC_URL; or use the offline copy below.",
        "request": f"Link address: {base}.",
    }[src]
    res = _result(sid)
    st = {
        "pin_needed": not demo_mode(),
        "base_note": note,
        "token": None,
        "qr": None,
        "code_on": False,
        "family_pin": familypin.pin(res.plan),
        "cloud": audio.cloud_ready(),
        "voice": [
            {"lang": lg, "made": _audio_file(res, lg, cloud_only=True) is not None} for lg in _langs(sid)
        ],
    }
    st["voice_ready"] = all(v["made"] for v in st["voice"])
    found = share.for_summary(sid, _sha(_text(sid)))
    if found:
        token, rec = found
        url = f"{base}/f/{token}" + (
            "" if lang == "hi" else f"?lang={lang}"
        )  # the QR opens the sheet's language
        st.update(token=token, url=url, qr=share.qr_svg(url), code_on=bool(rec.get("code")))
    if msg in SHARE_MESSAGES:
        st["message_kind"], st["message"] = SHARE_MESSAGES[msg]
    if msg in ("made", "changed") and sid in VOICE_NOTES:
        st["voice_kind"], st["voice_message"] = VOICE_NOTES[sid]
    return st


@app.get("/sheet/{sid}", response_class=HTMLResponse)
def sheet(
    request: Request,
    sid: str,
    lang: str = "",
    share_msg: str = Query("", alias="share"),
):
    """The fridge sheet: one A4 page with warnings, medicines (morning / afternoon / night columns), stops,
    pending tests, visits and the home advice. Locked until the plan is approved. With no ?lang=, the
    patient's language chosen at upload."""
    lang = _plan_lang(sid, lang)
    res, ctx = _sheet_ctx(sid, lang, "staff")
    approved = ctx["approved"]
    ctx["reading"] = views.reading_level(res.line)
    ctx["share"] = _share_state(request, sid, share_msg, lang) if approved else None
    return templates.TemplateResponse(request, "sheet.html", ctx)


@app.post("/sheet/{sid}/share")
async def share_link(request: Request, sid: str):
    """Make, change or stop the family link of an approved plan. Needs the reviewer PIN. Making or changing
    it sets the family PIN to the discharge day and month (DDMM) and makes the voice (Hindi + English,
    ElevenLabs) when the consent box is ticked. The family PIN is never logged."""
    form = await request.form()
    lang = _plan_lang(sid, form.get("lang"))
    back = f"/sheet/{sid}?lang={lang}&share="
    if not is_approved(sid):
        return RedirectResponse(back + "not-approved", 303)
    reviewer, why = _reviewer(form, sid)
    if not reviewer:
        return RedirectResponse(back + "reviewer-" + why, 303)
    action = str(form.get("action", ""))
    res = _result(sid)
    sha = _sha(_text(sid))
    found = share.for_summary(sid, sha)
    if action == "revoke":
        if not found:
            return RedirectResponse(back + "no-link", 303)
        share.revoke(sid)
        result = "revoked"
    elif action in ("create", "change"):
        code = familypin.pin(res.plan)
        if not code:
            return RedirectResponse(back + "no-date", 303)
        if found and action == "change":
            if not share.has_code(found[0], code):  # the same PIN is kept: phones already open stay open
                share.set_code(found[0], code)
            result = "changed"
        else:
            share.create(sid, sha, reviewer, code)  # reviewer = the random id of the PIN, never a name
            result = "made"
        VOICE_NOTES[sid] = await run_in_threadpool(_make_voice, sid, res, reviewer, bool(form.get("consent")))
    else:
        return RedirectResponse(back, 303)
    _log({"action": f"family_link_{result}", "summary_id": sid, "reviewer": reviewer, "time": _now()})
    return RedirectResponse(back + result, 303)


def _offline_html(request: Request, sid: str, lang: str, with_audio: bool = True) -> str:
    """One self-contained HTML file: the approved sheet, the style and the Hindi font inside, and the audio
    made from this exact plan in that language (when made, and with_audio). Opens with no internet."""
    res, ctx = _sheet_ctx(sid, lang, "offline")
    css = (HERE / "static" / "style.css").read_text(encoding="utf-8")
    font = base64.b64encode((HERE / "static" / "fonts" / "NotoSansDevanagari.woff2").read_bytes()).decode()
    css = css.replace(
        'url("/static/fonts/NotoSansDevanagari.woff2")', f'url("data:font/woff2;base64,{font}")'
    )
    ctx.update({"inline_css": css, "share": None, "audio_src": None, "request": request})
    found = _audio_file(res, lang, cloud_only=True) if with_audio else None
    if found:
        path, _engine = found
        mime = "audio/mpeg" if path.suffix == ".mp3" else "audio/wav"
        ctx["audio_src"] = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()
    return templates.get_template("sheet.html").render(ctx)


def _offline_response(request: Request, sid: str, lang: str, with_audio: bool = True) -> HTMLResponse:
    name = f"care-sheet-{LANG_NAMES[lang].lower()}.html"
    return HTMLResponse(
        _offline_html(request, sid, lang, with_audio),
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@app.get("/sheet/{sid}/offline")
def sheet_offline(request: Request, sid: str, lang: str = ""):
    """The offline copy, for staff to send when there is no Wi-Fi. Approved plans only."""
    lang = _plan_lang(sid, lang)
    if not is_approved(sid):
        raise HTTPException(status_code=403, detail="The plan is not approved.")
    return _offline_response(request, sid, lang)


def _family_sid(token: str) -> str | None:
    """The summary of a family link, only while its plan is approved for the exact same text. A link made
    before v2.27 with no family PIN no longer works: the clinician makes it again (the PIN is always on)."""
    rec = share.lookup(token)
    if rec is None or not rec.get("code"):
        return None
    sid = rec["sid"]
    try:
        same = rec["text_sha256"] == _sha(_text(sid))
    except HTTPException:
        return None
    return sid if same and is_approved(sid) else None


def _family_page(
    request: Request, token: str, lang: str, state: str, error: str = "", status: int = 200, langs=None
):
    ctx = {
        "state": state,
        "token": token,
        "lang": lang,
        "ui": views.UI[lang],
        "error": error,
        "mode": "family",
        "langs": langs or ("en", lang),
    }
    return templates.TemplateResponse(request, "family_gate.html", ctx, status_code=status)


def _family_open(request: Request, token: str) -> bool:
    return share.unlocked(token, request.cookies.get(share.cookie_name(token)))


@app.get("/f/{token}", response_class=HTMLResponse)
def family(request: Request, token: str, lang: str = ""):
    """The family's view of the approved sheet (from the QR code). Link-preview robots get an empty page.
    Only the plan's two languages: the patient's (Hindi or Telugu) and English."""
    if share.PREVIEW_BOTS.search(request.headers.get("user-agent", "")):
        return _family_page(request, token, _lang(lang or "hi"), "bot")
    sid = _family_sid(token)
    if sid is None:
        return _family_page(request, token, _lang(lang or "hi"), "gone", status=404)
    lang = _plan_lang(sid, lang)
    if not _family_open(request, token):
        return _family_page(request, token, lang, "gate", langs=("en", pref_lang(sid)))
    res, ctx = _sheet_ctx(sid, lang, "family")
    ctx["token"] = token
    ctx["speech_text"] = ""  # a family link plays the ElevenLabs voice only, never the phone's own voice
    made = _audio_file(res, lang, cloud_only=True) is not None
    ctx["audio_src"] = f"/f/{token}/audio?lang={lang}" if made else None
    return templates.TemplateResponse(request, "sheet.html", ctx)


@app.post("/f/{token}/unlock")
async def family_unlock(request: Request, token: str):
    form = await request.form()
    sid = _family_sid(token)
    if sid is None:
        return _family_page(request, token, _lang(form.get("lang") or "hi"), "gone", status=404)
    lang = _plan_lang(sid, form.get("lang"))
    why = share.check_code(token, str(form.get("code", "")).strip())
    if why:
        return _family_page(request, token, lang, "gate", error=why, status=403, langs=("en", pref_lang(sid)))
    r = RedirectResponse(f"/f/{token}?lang={lang}", status_code=303)
    r.set_cookie(
        share.cookie_name(token),
        share.cookie_value(token),
        max_age=30 * 24 * 3600,
        path=f"/f/{token}",
        httponly=True,
        samesite="lax",
    )
    return r


@app.get("/f/{token}/audio")
def family_audio(request: Request, token: str, lang: str = ""):
    """The ElevenLabs audio, after the family typed the family PIN (discharge day and month)."""
    sid = _family_sid(token)
    if sid is None or not _family_open(request, token):
        raise HTTPException(status_code=404)
    lang = _plan_lang(sid, lang)
    found = _audio_file(_result(sid), lang, cloud_only=True)
    if not found:
        raise HTTPException(status_code=404)
    path, _engine = found
    return FileResponse(path, media_type="audio/mpeg" if path.suffix == ".mp3" else "audio/wav")


@app.get("/f/{token}/offline")
def family_offline(request: Request, token: str, lang: str = ""):
    sid = _family_sid(token)
    if sid is None or not _family_open(request, token):
        raise HTTPException(status_code=404)
    lang = _plan_lang(sid, lang)
    return _offline_response(request, sid, lang)


@app.get("/week/{sid}", response_class=HTMLResponse)
def week(request: Request, sid: str, lang: str = ""):
    lang = _plan_lang(sid, lang)
    res = _result(sid)
    ctx = views.week_model(res, lang)
    ctx.update({"sid": sid, "approved": is_approved(sid), "langs": ("en", pref_lang(sid))})
    return templates.TemplateResponse(request, "week.html", ctx)


forget_saved_names()  # older approvals and family links kept names
accounts.from_env()  # a hosted server's staff accounts come from the CARESETU_ACCOUNTS secret
load_approvals()  # approvals saved by an earlier run of the app
load_hindi_memory()  # Hindi typed by reviewers in an earlier run
