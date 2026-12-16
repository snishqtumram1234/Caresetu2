"""CareSetu web app: clinician review screen, fridge sheet (EN / HI), weekly tick timetable.

Run from FULL_CODE:   uvicorn app.main:app --reload
Same engine as the submission (caresetu.pipeline.process).  No database and no login: approvals and pasted
summaries live in memory for the running process only (demo tool, synthetic data).
"""

from __future__ import annotations

import random
import sys
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # FULL_CODE on the path when started from anywhere

from caresetu import config  # noqa: E402
from caresetu.pipeline import process  # noqa: E402

from . import views  # noqa: E402

app = FastAPI(title="CareSetu 2.0")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")

PASTED: dict[str, str] = {}  # id -> pasted summary text
APPROVED: dict[
    str, set[str]
] = {}  # id -> approved review-item keys (+ "plan" when the whole plan is signed off)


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
        {"splits": {k: v[:200] for k, v in _splits().items()}, "n_total": len(_summaries())},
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
    sid = f"PASTED-{len(PASTED) + 1:04d}"
    PASTED[sid] = text
    return RedirectResponse(f"/review/{sid}", status_code=303)


@app.get("/review/{sid}", response_class=HTMLResponse)
def review(request: Request, sid: str):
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
            "rows": rows,
            "items": views.review_items(res),
            "remarks": views.remarks(res),
            "approved": APPROVED.get(sid, set()),
            "is_approved": is_approved(sid),
            "source": views.highlighted_source(res),
        },
    )


@app.post("/review/{sid}/approve")
async def approve(request: Request, sid: str):
    res = _result(sid)
    form = await request.form()
    keys = {item.key for item in views.review_items(res)}
    ticked = {k for k in form.keys() if k in keys or k == "plan"}
    APPROVED[sid] = ticked
    return RedirectResponse(f"/review/{sid}", status_code=303)


@app.get("/sheet/{sid}", response_class=HTMLResponse)
def sheet(request: Request, sid: str, lang: str = "hi"):
    lang = "en" if lang == "en" else "hi"
    res = _result(sid)
    ctx = views.sheet_model(res, lang)
    ctx.update({"sid": sid, "approved": is_approved(sid)})
    return templates.TemplateResponse(request, "sheet.html", ctx)


@app.get("/week/{sid}", response_class=HTMLResponse)
def week(request: Request, sid: str, lang: str = "hi"):
    lang = "en" if lang == "en" else "hi"
    res = _result(sid)
    ctx = views.week_model(res, lang)
    ctx.update({"sid": sid, "approved": is_approved(sid)})
    return templates.TemplateResponse(request, "week.html", ctx)
