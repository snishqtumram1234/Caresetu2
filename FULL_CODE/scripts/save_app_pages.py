"""Save the web app pages of one summary as HTML files in outputs/app_pages/ (for the demo and STATUS.md).

Usage (repo root):  python FULL_CODE/scripts/save_app_pages.py [summary_id]
The approval is given programmatically only to render the unlocked sheet; in the app a clinician ticks it.
"""

from __future__ import annotations

import sys

import _bootstrap  # noqa: F401
from fastapi.testclient import TestClient

from app import main
from caresetu import config


def save(sid: str) -> list[str]:
    client = TestClient(main.app)
    out = config.OUTPUTS_DIR / "app_pages"
    out.mkdir(parents=True, exist_ok=True)
    written = []
    pages = {"review": f"/review/{sid}", "sheet_locked": f"/sheet/{sid}?lang=hi"}
    for name, url in pages.items():
        (out / f"{sid}_{name}.html").write_text(client.get(url).text, encoding="utf-8")
        written.append(f"{sid}_{name}.html")
    keys = {it.key: "on" for it in main.views.review_items(main._result(sid))} | {"plan": "on"}
    client.post(f"/review/{sid}/approve", data=keys)
    for name, url in {
        "sheet_hi": f"/sheet/{sid}?lang=hi",
        "sheet_en": f"/sheet/{sid}?lang=en",
        "week_hi": f"/week/{sid}?lang=hi",
        "week_en": f"/week/{sid}?lang=en",
    }.items():
        (out / f"{sid}_{name}.html").write_text(client.get(url).text, encoding="utf-8")
        written.append(f"{sid}_{name}.html")
    return [str(out / w) for w in written]


if __name__ == "__main__":
    sid = sys.argv[1] if len(sys.argv) > 1 else config.load_split_ids("dev")[0]
    for p in save(sid):
        print(p)
