"""CareSetu web app: clinician review screen, fridge sheet (EN / HI), weekly tick timetable.

Run from FULL_CODE:   uvicorn app.main:app --reload
Same engine as the submission (caresetu.pipeline.process). No database and no login (demo tool, synthetic
data). An approval needs the reviewer's name; approvals are kept in outputs/approvals.json, tied to a
fingerprint of the summary text (a changed text loses its approval), and every approval or edit is appended
to outputs/approvals_log.jsonl. Pasted and edited summaries live in memory for the running process only.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import random
import re
import sys
import threading
from contextlib import asynccontextmanager
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # FULL_CODE on the path when started from anywhere

from caresetu import config, mt_hi, speech_hi, writer_hi  # noqa: E402
from caresetu import phrases_hi as P  # noqa: E402
from caresetu.pipeline import process  # noqa: E402

from . import audio, reviewers, share, views  # noqa: E402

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

# Who may open the staff pages (review, approve, edit, sheet tools, samples):
# - CARESETU_STAFF_PASSWORD set (a hosted server, e.g. Render): anyone who types that password (the browser
#   asks; any user name). Family links (/f/...) and the style files need no password.
# - not set: this computer only. A request that came through a proxy or tunnel (X-Forwarded-For, Forwarded,
#   CF-Connecting-IP, X-Real-IP) is never "this computer", even when it arrives from 127.0.0.1.
LOCAL_CLIENTS = {"127.0.0.1", "::1", "localhost", "testclient"}
FAMILY_PATHS = ("/f/", "/static/")
PROXY_HEADERS = ("x-forwarded-for", "forwarded", "cf-connecting-ip", "x-real-ip")


def _staff_allowed(request: Request) -> tuple[bool, bool]:
    """(allowed, password in use)."""
    password = os.environ.get("CARESETU_STAFF_PASSWORD", "")
    if password:
        auth = request.headers.get("authorization", "")
        if not auth.lower().startswith("basic "):
            return False, True
        try:
            given = base64.b64decode(auth[6:].strip()).decode("utf-8").partition(":")[2]
        except (ValueError, UnicodeDecodeError):
            return False, True
        return hmac.compare_digest(given.encode(), password.encode()), True
    client = request.client.host if request.client else ""
    proxied = any(h in request.headers for h in PROXY_HEADERS)
    return client in LOCAL_CLIENTS and not proxied, False


@app.middleware("http")
async def _guard(request: Request, call_next):
    family = request.url.path.startswith(FAMILY_PATHS)
    if not family:
        ok, with_password = _staff_allowed(request)
        if not ok and with_password:
            return PlainTextResponse(
                "Staff password needed.",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="CareSetu staff", charset="UTF-8"'},
            )
        if not ok:
            return PlainTextResponse("Not available from this network.", status_code=403)
    response = await call_next(request)
    response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive, nosnippet"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if family and not request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response


templates = Jinja2Templates(directory=HERE / "templates")
templates.env.globals["UI"] = views.UI  # the locked notice shows both languages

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
    "unknown": "This name is not on the reviewer list. Ask the administrator to add it.",
    "pin": "Wrong PIN. After 5 wrong PINs in a row the name is locked for 5 minutes.",
    "locked": "Too many wrong PINs: this name is locked for 5 minutes.",
}


def _reviewer(form, sid: str) -> tuple[str | None, str]:
    """The reviewer's listed name if the name (and the PIN, when a reviewer list exists) is right.
    A refused attempt is logged with the typed name and the reason, never the PIN."""
    typed = str(form.get("reviewer", "")).strip()
    name, why = reviewers.check(typed, str(form.get("pin", "")))
    if why and why != "name":
        _log({"action": "reviewer_refused", "summary_id": sid, "reviewer": typed, "why": why, "time": _now()})
    return name, why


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


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {"splits": {k: v[:200] for k, v in _splits().items()}, "n_total": len(_summaries()), "mt": MT_STATUS},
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


@app.post("/paste")
def paste(text: str = Form(...)):
    problem = summary_text_problem(text)
    if problem:
        return PlainTextResponse(problem, status_code=413 if text.strip() else 400)
    sid = f"PASTED-{len(PASTED) + 1:04d}"
    PASTED[sid] = text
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
            "pin_needed": reviewers.enabled(),
            "text": _text(sid),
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
        return RedirectResponse(f"/review/{sid}?error={'name' if why == 'name' else 'reviewer-' + why}", 303)
    ticked = {k for k in form.keys() if k in keys or k == "plan"}
    APPROVED[sid] = ticked
    APPROVAL_INFO[sid] = {"reviewer": reviewer, "time": _now(), "text_sha256": _sha(_text(sid))}
    save_approvals()
    _log(
        {
            "action": "approve",
            "summary_id": sid,
            "reviewer": reviewer,
            "time": APPROVAL_INFO[sid]["time"],
            "ticked": sorted(ticked),
            "approved": is_approved(sid),
            "text_sha256": APPROVAL_INFO[sid]["text_sha256"],
        }
    )
    return RedirectResponse(f"/review/{sid}", status_code=303)


@app.post("/review/{sid}/hindi")
async def teach_hindi(request: Request, sid: str):
    """The reviewer types the Hindi for lines the Hindi sheet kept in English, or corrects a line the offline
    translator made. Kept (with their name) in outputs/hindi_memory.json and used for every later summary with
    the same sentence, before any machine Hindi. Hindi script only, and every number must match."""
    form = await request.form()
    reviewer, why = _reviewer(form, sid)
    if not reviewer:
        return RedirectResponse(
            f"/review/{sid}?error={'hindi-name' if why == 'name' else 'reviewer-' + why}", 303
        )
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
def edit(sid: str, text: str = Form(...), reviewer: str = Form(""), pin: str = Form("")):
    """The reviewer corrects the source text and the engine runs again; values still come only from text."""
    _text(sid)  # 404 if unknown
    problem = summary_text_problem(text)
    if problem:
        return PlainTextResponse(problem, status_code=413 if text.strip() else 400)
    name, why = _reviewer({"reviewer": reviewer, "pin": pin}, sid)
    if why == "name":
        return PlainTextResponse("Type the reviewer's name to edit the summary.", status_code=400)
    if not name:
        return PlainTextResponse(REFUSED[why], status_code=403)
    new = f"EDIT-{len(PASTED) + 1:04d}"
    PASTED[new] = text
    EDITED_FROM[new] = (sid, name)
    _log({"action": "edit", "summary_id": new, "from": sid, "reviewer": name, "time": _now()})
    return RedirectResponse(f"/review/{new}", status_code=303)


AUDIO_MESSAGES = {
    "made": "Audio made. Play it here, or download it to send to the family's phone.",
    "fallback": "ElevenLabs could not be used, so the audio was made with the offline voice.",
    "consent": "Not made: tick the box to agree that the plan's text is sent to ElevenLabs.",
    "not-approved": "Not made: the plan must be approved first.",
    "check": "Not made: the spoken numbers did not match the sheet. Nothing was sent.",
    "failed": "Not made: the voice service failed. Nothing was saved.",
    "name": "Not made: type the reviewer's name.",
    **{f"reviewer-{k}": f"Not made. {v}" for k, v in REFUSED.items()},
}


def _audio_state(sid: str, res, message: str) -> dict:
    """What the sheet's audio box shows (Hindi sheet, approved plans only)."""
    text, problems = speech_hi.build(views.sheet_model(res, "hi"))
    found = None if problems else audio.existing(text)
    return {
        "cloud": audio.cloud_ready(),
        "offline": audio.offline_ready(),
        "engine": found[1] if found else None,
        "text": text,
        "problems": problems,
        "message": AUDIO_MESSAGES.get(message, ""),
        "pin_needed": reviewers.enabled(),
    }


@app.post("/sheet/{sid}/audio")
async def make_audio(request: Request, sid: str):
    """Make the Hindi audio of an approved plan. Needs the reviewer (and PIN); the cloud voice also needs the
    consent tick. Logged without the PIN, the key or the text."""
    res = _result(sid)
    form = await request.form()
    back = f"/sheet/{sid}?lang=hi&audio="
    if not is_approved(sid):
        return RedirectResponse(back + "not-approved", 303)
    reviewer, why = _reviewer(form, sid)
    if not reviewer:
        return RedirectResponse(back + ("name" if why == "name" else "reviewer-" + why), 303)
    engine = "cloud" if form.get("engine") == "cloud" else "offline"
    if engine == "cloud" and not form.get("consent"):
        return RedirectResponse(back + "consent", 303)
    text, problems = speech_hi.build(views.sheet_model(res, "hi"))
    if problems:
        _log(
            {
                "action": "audio_refused",
                "summary_id": sid,
                "reviewer": reviewer,
                "why": "check",
                "time": _now(),
            }
        )
        return RedirectResponse(back + "check", 303)
    try:
        path, used, note = await run_in_threadpool(audio.make, text, engine)
    except audio.AudioError as e:
        _log(
            {"action": "audio_failed", "summary_id": sid, "reviewer": reviewer, "why": str(e), "time": _now()}
        )
        return RedirectResponse(back + "failed", 303)
    _log(
        {
            "action": "audio_made",
            "summary_id": sid,
            "reviewer": reviewer,
            "engine": used,
            "sent_to_elevenlabs": used == "cloud",
            "characters": len(text),
            "speech_sha256": _sha(text),
            "note": note,
            "time": _now(),
        }
    )
    return RedirectResponse(back + ("fallback" if note else "made"), 303)


@app.get("/audio/{sid}")
def get_audio(sid: str, download: int = 0):
    """The audio file, only for an approved plan and only if it was made from today's exact text."""
    if not is_approved(sid):
        raise HTTPException(status_code=403, detail="The plan is not approved.")
    text, problems = speech_hi.build(views.sheet_model(_result(sid), "hi"))
    found = None if problems else audio.existing(text)
    if not found:
        raise HTTPException(status_code=404, detail="No audio has been made for this plan yet.")
    path, engine = found
    ext = path.suffix
    return FileResponse(
        path,
        media_type="audio/mpeg" if ext == ".mp3" else "audio/wav",
        filename=f"care-plan-hindi{ext}" if download else None,
        content_disposition_type="attachment" if download else "inline",
    )


def _audio_file(res):
    """(path, engine) of the audio made from this plan's exact checked speech text, or None."""
    text, problems = speech_hi.build(views.sheet_model(res, "hi"))
    return None if problems else audio.existing(text)


def _speech_text(res, lang: str) -> str:
    """What the Listen button reads: for Hindi the checked speech text of the approved plan (numbers as words,
    no name, no ids; empty when the check fails, and then there is no Listen button), for English the plain
    English plan."""
    if lang == "hi":
        text, problems = speech_hi.build(views.sheet_model(res, "hi"))
        return "" if problems else text
    return res.line["plain_text_en"]


def _sheet_ctx(sid: str, lang: str, mode: str):
    res = _result(sid)
    ctx = views.sheet_model(res, lang)
    ctx.update({"sid": sid, "approved": is_approved(sid), "info": APPROVAL_INFO.get(sid, {}), "mode": mode})
    ctx["speech_text"] = _speech_text(res, lang) if ctx["approved"] else ""
    return res, ctx


SHARE_MESSAGES = {
    "made": ("ok", "✔ Family link made. Print the sheet: its QR code is at the top."),
    "code-on": ("ok", "✔ The family code is on. Tell the family the 4 digits (not on the sheet)."),
    "code-off": ("warn", "⚠ The family code is off: anyone with the link or the QR code can open the sheet."),
    "revoked": ("ok", "✔ The link was stopped. Printed QR codes no longer open the sheet."),
    "code-bad": ("err", "✖ Not done: the family code must be exactly 4 digits."),
    "no-link": ("err", "✖ Not done: make the family link first."),
    "not-approved": ("err", "✖ Not done: the plan must be approved first."),
    "name": ("err", "✖ Not done: type the reviewer's name."),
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
    st = {"pin_needed": reviewers.enabled(), "base_note": note, "token": None, "qr": None, "code_on": False}
    found = share.for_summary(sid, _sha(_text(sid)))
    if found:
        token, rec = found
        url = f"{base}/f/{token}" + ("?lang=en" if lang == "en" else "")  # the QR opens the sheet's language
        st.update(token=token, url=url, qr=share.qr_svg(url), code_on=bool(rec.get("code")))
    if msg in SHARE_MESSAGES:
        st["message_kind"], st["message"] = SHARE_MESSAGES[msg]
    return st


@app.get("/sheet/{sid}", response_class=HTMLResponse)
def sheet(
    request: Request,
    sid: str,
    lang: str = "hi",
    msg: str = Query("", alias="audio"),
    share_msg: str = Query("", alias="share"),
):
    """The fridge sheet: one A4 page with warnings, medicines (morning / afternoon / night columns), stops,
    pending tests, visits and the home advice. Locked until the plan is approved."""
    lang = "en" if lang == "en" else "hi"
    res, ctx = _sheet_ctx(sid, lang, "staff")
    approved = ctx["approved"]
    ctx["reading"] = views.reading_level(res.line)
    ctx["audio"] = _audio_state(sid, res, msg) if (approved and lang == "hi") else None
    ctx["share"] = _share_state(request, sid, share_msg, lang) if approved else None
    return templates.TemplateResponse(request, "sheet.html", ctx)


@app.post("/sheet/{sid}/share")
async def share_link(request: Request, sid: str):
    """Make, re-code or stop the family link of an approved plan. Needs the reviewer (and PIN). The family
    code is never logged."""
    form = await request.form()
    lang = "en" if form.get("lang") == "en" else "hi"
    back = f"/sheet/{sid}?lang={lang}&share="
    if not is_approved(sid):
        return RedirectResponse(back + "not-approved", 303)
    reviewer, why = _reviewer(form, sid)
    if not reviewer:
        return RedirectResponse(back + ("name" if why == "name" else "reviewer-" + why), 303)
    action = str(form.get("action", ""))
    code = str(form.get("code", "")).strip()
    sha = _sha(_text(sid))
    found = share.for_summary(sid, sha)
    if action == "create":
        if code and share.code_problem(code):
            return RedirectResponse(back + "code-bad", 303)
        share.create(sid, sha, reviewer, code)
        result = "made"
    elif action in ("code", "nocode", "revoke") and not found:
        return RedirectResponse(back + "no-link", 303)
    elif action == "code":
        if share.code_problem(code):
            return RedirectResponse(back + "code-bad", 303)
        share.set_code(found[0], code)
        result = "code-on"
    elif action == "nocode":
        share.set_code(found[0], "")
        result = "code-off"
    elif action == "revoke":
        share.revoke(sid)
        result = "revoked"
    else:
        return RedirectResponse(back, 303)
    _log({"action": f"family_link_{result}", "summary_id": sid, "reviewer": reviewer, "time": _now()})
    return RedirectResponse(back + result, 303)


def _offline_html(request: Request, sid: str, lang: str) -> str:
    """One self-contained HTML file: the approved sheet, the style and the Hindi font inside, and (Hindi) the
    audio made from this exact plan. Opens in any browser with no internet."""
    res, ctx = _sheet_ctx(sid, lang, "offline")
    css = (HERE / "static" / "style.css").read_text(encoding="utf-8")
    font = base64.b64encode((HERE / "static" / "fonts" / "NotoSansDevanagari.woff2").read_bytes()).decode()
    css = css.replace(
        'url("/static/fonts/NotoSansDevanagari.woff2")', f'url("data:font/woff2;base64,{font}")'
    )
    ctx.update({"inline_css": css, "share": None, "audio_src": None, "request": request})
    found = _audio_file(res) if lang == "hi" else None
    if found:
        path, _engine = found
        mime = "audio/mpeg" if path.suffix == ".mp3" else "audio/wav"
        ctx["audio_src"] = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()
    return templates.get_template("sheet.html").render(ctx)


def _offline_response(request: Request, sid: str, lang: str) -> HTMLResponse:
    name = "care-sheet-hindi.html" if lang == "hi" else "care-sheet-english.html"
    return HTMLResponse(
        _offline_html(request, sid, lang), headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )


@app.get("/sheet/{sid}/offline")
def sheet_offline(request: Request, sid: str, lang: str = "hi"):
    """The offline copy, for staff to send when there is no Wi-Fi. Approved plans only."""
    lang = "en" if lang == "en" else "hi"
    if not is_approved(sid):
        raise HTTPException(status_code=403, detail="The plan is not approved.")
    return _offline_response(request, sid, lang)


def _family_sid(token: str) -> str | None:
    """The summary of a family link, only while its plan is approved for the exact same text."""
    rec = share.lookup(token)
    if rec is None:
        return None
    sid = rec["sid"]
    try:
        same = rec["text_sha256"] == _sha(_text(sid))
    except HTTPException:
        return None
    return sid if same and is_approved(sid) else None


def _family_page(request: Request, token: str, lang: str, state: str, error: str = "", status: int = 200):
    ctx = {
        "state": state,
        "token": token,
        "lang": lang,
        "ui": views.UI[lang],
        "error": error,
        "mode": "family",
    }
    return templates.TemplateResponse(request, "family_gate.html", ctx, status_code=status)


def _family_open(request: Request, token: str) -> bool:
    return share.unlocked(token, request.cookies.get(share.cookie_name(token)))


@app.get("/f/{token}", response_class=HTMLResponse)
def family(request: Request, token: str, lang: str = "hi"):
    """The family's view of the approved sheet (from the QR code). Link-preview robots get an empty page."""
    lang = "en" if lang == "en" else "hi"
    if share.PREVIEW_BOTS.search(request.headers.get("user-agent", "")):
        return _family_page(request, token, lang, "bot")
    sid = _family_sid(token)
    if sid is None:
        return _family_page(request, token, lang, "gone", status=404)
    if not _family_open(request, token):
        return _family_page(request, token, lang, "gate")
    res, ctx = _sheet_ctx(sid, lang, "family")
    ctx["token"] = token
    ctx["audio_src"] = f"/f/{token}/audio" if (lang == "hi" and _audio_file(res)) else None
    return templates.TemplateResponse(request, "sheet.html", ctx)


@app.post("/f/{token}/unlock")
async def family_unlock(request: Request, token: str):
    form = await request.form()
    lang = "en" if form.get("lang") == "en" else "hi"
    if _family_sid(token) is None:
        return _family_page(request, token, lang, "gone", status=404)
    why = share.check_code(token, str(form.get("code", "")).strip())
    if why:
        return _family_page(request, token, lang, "gate", error=why, status=403)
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
def family_audio(request: Request, token: str):
    sid = _family_sid(token)
    if sid is None or not _family_open(request, token):
        raise HTTPException(status_code=404)
    found = _audio_file(_result(sid))
    if not found:
        raise HTTPException(status_code=404)
    path, _engine = found
    return FileResponse(path, media_type="audio/mpeg" if path.suffix == ".mp3" else "audio/wav")


@app.get("/f/{token}/offline")
def family_offline(request: Request, token: str, lang: str = "hi"):
    lang = "en" if lang == "en" else "hi"
    sid = _family_sid(token)
    if sid is None or not _family_open(request, token):
        raise HTTPException(status_code=404)
    return _offline_response(request, sid, lang)


@app.get("/week/{sid}", response_class=HTMLResponse)
def week(request: Request, sid: str, lang: str = "hi"):
    lang = "en" if lang == "en" else "hi"
    res = _result(sid)
    ctx = views.week_model(res, lang)
    ctx.update({"sid": sid, "approved": is_approved(sid)})
    return templates.TemplateResponse(request, "week.html", ctx)


reviewers.from_env()  # a hosted server's reviewer list comes from the CARESETU_REVIEWERS secret
load_approvals()  # approvals saved by an earlier run of the app
load_hindi_memory()  # Hindi typed by reviewers in an earlier run
