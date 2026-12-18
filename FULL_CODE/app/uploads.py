"""Read an uploaded discharge summary (PDF, TXT, MD or JSON) into plain text for the engine.

Nothing is guessed. A file that cannot be read in full is refused with a reason the clinician can act on:
- PDF (PyMuPDF): the text of every page, in reading order; ruled tables are read cell by cell and written as
  "| a | b |" rows (the form the engine already reads). A page that is a scan or photo, or that holds a large
  picture, is refused: its medicines would be missing, and OCR can misread a dose. No OCR.
- TXT / MD: UTF-8 (a Windows-1252 file is read as such; digits are the same in both).
- JSON: one summary, as {"text": "..."} (also "summary", "summary_text" or "discharge_summary"), or a list
  holding exactly one such object, or a plain JSON string.
"""

from __future__ import annotations

import json
from pathlib import PurePath

KINDS = (".pdf", ".txt", ".md", ".json")
MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 40
PICTURE_SHARE = 0.15  # a picture covering more than this share of a page may hold text: refuse the PDF
TEXT_KEYS = ("text", "summary", "summary_text", "discharge_summary")


class UploadError(Exception):
    """Why an upload was refused (shown to the clinician as is)."""


def kind_of(filename: str) -> str:
    ext = PurePath(filename or "").suffix.lower()
    if ext not in KINDS:
        raise UploadError("Upload a PDF, TXT, MD or JSON file.")
    return ext


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="strict")


def _cell(value) -> str:
    return " ".join(str(value or "").split())


def _pdf_page_text(page) -> str:
    """One page: ruled tables as "| a | b |" rows, all other text in reading order (top to bottom)."""
    try:
        tables = list(page.find_tables())
    except Exception:  # an odd page layout: fall back to the plain text
        tables = []
    pieces = []  # (top y, left x, text)
    boxes = []
    for t in tables:
        rows = [r for r in t.extract() if any(_cell(c) for c in r)]
        if len(rows) < 2:
            continue
        boxes.append(t.bbox)
        pieces.append(
            (t.bbox[1], t.bbox[0], "\n".join("| " + " | ".join(_cell(c) for c in r) + " |" for r in rows))
        )
    lines = []  # (top, bottom, left, text): one per printed line, outside the tables
    for block in page.get_text("dict", sort=True)["blocks"]:
        for line in block.get("lines", []):
            x0, y0, x1, y1 = line["bbox"]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if any(bx[0] <= cx <= bx[2] and bx[1] <= cy <= bx[3] for bx in boxes):
                continue  # inside a table already written as rows
            text = "".join(span["text"] for span in line["spans"]).rstrip()
            if text.strip():
                lines.append((y0, y1, x0, text))
    lines.sort(key=lambda r: (round(r[0], 1), r[2]))
    merged = []  # spans of one printed line can come as two "lines": join those on the same baseline
    for y0, y1, x0, text in lines:
        if merged and abs(merged[-1][0] - y0) < 1.0 and x0 > merged[-1][2]:
            merged[-1] = (merged[-1][0], merged[-1][1], merged[-1][2], merged[-1][3] + " " + text.lstrip())
        else:
            merged.append((y0, y1, x0, text))
    heights = sorted(y1 - y0 for y0, y1, _x, _t in merged) or [10.0]
    step = heights[len(heights) // 2]
    prev_bottom = None
    for y0, y1, x0, text in merged:
        if prev_bottom is not None and y0 - prev_bottom > 0.8 * step:
            pieces.append((y0 - 0.01, -1.0, ""))  # a clear gap: the blank line between two sections
        pieces.append((y0, x0, text))
        prev_bottom = y1
    pieces.sort(key=lambda p: (round(p[0], 1), p[1]))  # tables and text together, top to bottom
    return "\n".join(p[2] for p in pieces)


def read_pdf(data: bytes) -> str:
    import pymupdf

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        raise UploadError(
            "This PDF could not be opened. Save it again as a PDF, or upload the text."
        ) from None
    with doc:
        if doc.needs_pass or doc.is_encrypted:
            raise UploadError("This PDF is password protected. Upload a copy without a password.")
        if doc.page_count == 0:
            raise UploadError("This PDF has no pages.")
        if doc.page_count > MAX_PAGES:
            raise UploadError(
                f"This PDF has {doc.page_count} pages; a discharge summary has at most {MAX_PAGES}."
            )
        pages = []
        for n, page in enumerate(doc, start=1):
            area = abs(page.rect) or 1
            pictures = sum(abs(r) for img in page.get_images(full=True) for r in page.get_image_rects(img[0]))
            text = _pdf_page_text(page)
            if not text.strip() and not pictures:
                continue  # a blank page
            if not text.strip():
                raise UploadError(
                    f"Page {n} of this PDF is a scan or a photo, not text. CareSetu reads text PDFs only, "
                    "so that "
                    "no dose is misread: upload the typed summary (PDF, TXT, MD or JSON)."
                )
            if pictures / area > PICTURE_SHARE:
                raise UploadError(
                    f"Page {n} of this PDF holds a picture that may contain text (a scanned table?). "
                    "CareSetu "
                    "does not read pictures, so a medicine could be missed: upload the typed summary instead."
                )
            pages.append(text)
    if not pages:
        raise UploadError("This PDF has no text.")
    return "\n\n".join(pages)


def read_json(data: bytes) -> str:
    try:
        obj = json.loads(_decode(data))
    except (ValueError, UnicodeDecodeError):
        raise UploadError("This JSON file could not be read (not valid JSON).") from None
    if isinstance(obj, list):
        if len(obj) != 1:
            raise UploadError(f"This JSON file holds {len(obj)} items: upload one summary at a time.")
        obj = obj[0]
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        for k in TEXT_KEYS:
            if isinstance(obj.get(k), str) and obj[k].strip():
                return obj[k]
    raise UploadError('This JSON file has no summary text: put it under "text", e.g. {"text": "..."}.')


def read_upload(filename: str, data: bytes) -> str:
    """The summary text of an uploaded file, or UploadError."""
    ext = kind_of(filename)
    if not data:
        raise UploadError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise UploadError("The file is larger than 5 MB.")
    if ext == ".pdf":
        text = read_pdf(data)
    elif ext == ".json":
        text = read_json(data)
    else:
        try:
            text = _decode(data)
        except UnicodeDecodeError:
            raise UploadError("This file's characters could not be read. Save it as UTF-8 text.") from None
    if not text.strip():
        raise UploadError("The file has no text.")
    return text.replace("\r\n", "\n").replace("\r", "\n")
