"""Page 2: upload a summary (PDF, TXT, MD, JSON) and choose the patient's language; the approval then opens
the fridge sheet in that language. A PDF is read in full or refused: a scan or a picture is never guessed."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("fastapi")
pymupdf = pytest.importorskip("pymupdf")
from test_audio import TEXT, client, cloud  # noqa: E402,F401

from app import main, uploads  # noqa: E402
from caresetu.pipeline import process  # noqa: E402

FONT = "C:/Windows/Fonts/consola.ttf"


def make_pdf(text: str, picture: bool = False, blank_page: bool = False) -> bytes:
    doc = pymupdf.open()
    lines = text.split("\n")
    for i in range(0, len(lines), 60):
        page = doc.new_page(width=1400, height=842)
        y = 30
        for ln in lines[i : i + 60]:
            page.insert_text((30, y), ln, fontname="cour", fontsize=8)
            y += 12
    if blank_page:
        doc.new_page()
    if picture:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 400, 300), 0)
        pix.clear_with(200)
        doc[0].insert_image(pymupdf.Rect(30, 300, 1000, 800), pixmap=pix)
    return doc.tobytes()


def same_plan(a: str, b: str) -> bool:
    return json.dumps(process("x", a).line, sort_keys=True) == json.dumps(
        process("x", b).line, sort_keys=True
    )


# ---- reading files


def test_a_text_pdf_gives_exactly_the_same_care_plan():
    text = TEXT.replace("•", "-")  # the PDF's built-in Courier font has no bullet sign
    back = uploads.read_upload("summary.PDF", make_pdf(text, blank_page=True))
    assert "Cefuroxime" in back and same_plan(text, back)


def test_ruled_tables_in_a_pdf_become_rows():
    doc = pymupdf.open()
    page = doc.new_page()
    rows = [
        ["Drug", "Dose", "Frequency"],
        ["Tab. Metformin", "500 mg", "BD"],
        ["Tab. Amlodipine", "5 mg", "OD"],
    ]
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            rect = pymupdf.Rect(50 + c * 150, 100 + r * 24, 200 + c * 150, 124 + r * 24)
            page.draw_rect(rect, color=(0, 0, 0), width=0.8)
            page.insert_textbox(rect + (4, 5, -4, 0), cell, fontname="helv", fontsize=10)
    page.insert_text((50, 70), "DISCHARGE MEDICATIONS:", fontname="helv", fontsize=11)
    text = uploads.read_pdf(doc.tobytes())
    assert "| Tab. Metformin | 500 mg | BD |" in text and "| Tab. Amlodipine | 5 mg | OD |" in text
    assert text.index("DISCHARGE MEDICATIONS") < text.index("Metformin")  # reading order kept


def test_a_scanned_page_or_a_large_picture_is_refused_never_guessed():
    doc = pymupdf.open()
    page = doc.new_page()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 600, 800), 0)
    pix.clear_with(255)
    page.insert_image(page.rect, pixmap=pix)  # a scan: a picture and no text
    with pytest.raises(uploads.UploadError, match="scan or a photo"):
        uploads.read_upload("scan.pdf", doc.tobytes())
    with pytest.raises(uploads.UploadError, match="picture"):
        uploads.read_upload("mixed.pdf", make_pdf(TEXT.replace("•", "-"), picture=True))


@pytest.mark.parametrize(
    ("name", "data", "why"),
    [
        ("a.docx", b"x", "PDF, TXT, MD or JSON"),
        ("a.txt", b"", "empty"),
        ("a.pdf", b"not a pdf", "could not be opened"),
        ("a.json", b"{bad", "not valid JSON"),
        ("a.json", b'[{"text": "a"}, {"text": "b"}]', "one summary at a time"),
        ("a.json", b'{"patient": "x"}', 'under "text"'),
        ("a.txt", b"x" * (uploads.MAX_BYTES + 1), "5 MB"),
    ],
)
def test_bad_files_are_refused_with_a_reason(name, data, why):
    with pytest.raises(uploads.UploadError, match=why):
        uploads.read_upload(name, data)


def test_txt_md_and_json_are_read_as_written():
    assert uploads.read_upload("a.txt", "\ufeffTab. X 5 mg\r\nOD".encode()) == "Tab. X 5 mg\nOD"  # BOM, CRLF
    assert uploads.read_upload("a.md", "# Summary\n| a | b |".encode()) == "# Summary\n| a | b |"
    assert uploads.read_upload("a.txt", "Temp 38°C".encode("cp1252")) == "Temp 38°C"
    for body in ({"text": TEXT}, {"summary": TEXT}, [{"discharge_summary": TEXT}], TEXT):
        assert uploads.read_upload("a.json", json.dumps(body).encode()) == TEXT


# ---- the flow: upload -> review and approve -> sheet in the patient's language


def upload(client, lang=None, name="summary.txt", data=None, text=None):
    form = {"lang": lang} if lang else {}
    files = {"file": (name, data if data is not None else TEXT.encode("utf-8"))} if text is None else None
    if text is not None:
        form["text"] = text
    return client.post("/upload", data=form, files=files, follow_redirects=False)


def approve(client, sid):
    keys = {it.key: "on" for it in main.views.review_items(main._result(sid))}
    return client.post(f"/review/{sid}/approve", data={**keys, "plan": "on"}, follow_redirects=False)


@pytest.mark.parametrize(("lang", "word"), [("hi", "मेरी दवाइयाँ"), ("te", "నా మందులు")])
def test_upload_then_approve_opens_the_sheet_in_the_chosen_language(client, lang, word):
    r = upload(client, lang)
    assert r.status_code == 303 and r.headers["location"].startswith("/review/PASTED-")
    sid = r.headers["location"].rsplit("/", 1)[1]
    assert main.pref_lang(sid) == lang
    r = approve(client, sid)
    page = client.get(f"/review/{sid}").text
    assert f'href="/sheet/{sid}?lang={lang}"' in page  # the review page points at the patient's language
    assert r.headers["location"] == f"/sheet/{sid}?lang={lang}"  # page 3 -> page 4
    sheet = client.get(f"/sheet/{sid}").text  # with no ?lang=: the chosen language
    assert f'<article class="sheet" lang="{lang}">' in sheet and word in sheet
    week = client.get(f"/week/{sid}").text
    assert f'<article class="sheet" lang="{lang}">' in week
    assert '"action": "upload"' in main.APPROVAL_LOG.read_text(encoding="utf-8")


def test_english_is_always_given_and_hindi_is_the_default(client):
    page = client.get("/").text
    assert 'value="en"' not in page and "always included" in page  # English is not a choice: always there
    assert 'name="lang" value="hi" checked' in page
    for lang in (None, "en", "xx"):  # nothing chosen, or a value the page never sends
        sid = upload(client, lang).headers["location"].rsplit("/", 1)[1]
        assert main.pref_lang(sid) == "hi" and main._langs(sid) == ("hi", "en")
    assert main.pref_lang("H2S-ANYPACKID") == "hi"


@pytest.mark.parametrize(("lang", "other"), [("hi", "te"), ("te", "hi")])
def test_only_english_and_the_chosen_language_are_offered(client, lang, other):
    sid = upload(client, lang).headers["location"].rsplit("/", 1)[1]
    approve(client, sid)
    review = client.get(f"/review/{sid}").text
    sheet = client.get(f"/sheet/{sid}").text
    week = client.get(f"/week/{sid}").text
    for page in (review, sheet, week):
        assert f"?lang={other}" not in page  # no link to the third language anywhere
    for page in (sheet, week):
        assert f"?lang={lang}" in page and "?lang=en" in page  # the two languages of this plan
    # asked for the third language anyway: the patient's language is shown instead
    assert f'<article class="sheet" lang="{lang}">' in client.get(f"/sheet/{sid}?lang={other}").text
    assert f'<article class="sheet" lang="{lang}">' in client.get(f"/week/{sid}?lang={other}").text
    assert '<article class="sheet" lang="en">' in client.get(f"/sheet/{sid}?lang=en").text


def test_a_pdf_upload_and_pasted_text_build_the_same_plan(client):
    text = TEXT.replace("•", "-")
    a = upload(client, "hi", "s.pdf", make_pdf(text)).headers["location"].rsplit("/", 1)[1]
    b = upload(client, "hi", text=text).headers["location"].rsplit("/", 1)[1]
    la, lb = (dict(main._result(x).line, summary_id="") for x in (a, b))
    assert la == lb


def test_a_refused_upload_goes_back_to_the_upload_page_with_the_reason(client):
    r = upload(client, "hi", "scan.docx", b"x")
    assert r.headers["location"].startswith("/?error=")
    assert "Upload a PDF, TXT, MD or JSON file." in client.get(r.headers["location"]).text
    r = client.post("/upload", data={"lang": "hi"}, follow_redirects=False)
    assert "Choose+a+file" in r.headers["location"]


def test_the_voice_is_made_in_the_patients_language_and_english(client, cloud):
    from test_audio import press

    sid = upload(client, "te").headers["location"].rsplit("/", 1)[1]
    approve(client, sid)
    press(client, sid)
    assert [lg for lg, _t in cloud] == ["te", "en"]  # Telugu and English only: no Hindi credits spent
    cloud.clear()
    sid = upload(client, "hi").headers["location"].rsplit("/", 1)[1]
    approve(client, sid)
    press(client, sid)
    # Hindi only now: the English voice of this same text was made above and is reused; no Telugu
    assert [lg for lg, _t in cloud] == ["hi"]


def test_telugu_can_be_switched_off(client, monkeypatch):
    monkeypatch.setenv("CARESETU_TELUGU", "0")
    assert 'value="te"' not in client.get("/").text
    sid = upload(client, "te").headers["location"].rsplit("/", 1)[1]
    assert main.pref_lang(sid) == "hi"  # the nearest language still offered: Hindi
