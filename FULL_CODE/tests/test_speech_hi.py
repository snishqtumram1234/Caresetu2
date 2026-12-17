"""What the Hindi audio speaks: every number as Hindi words, checked against the sheet; no name or ids."""

import json

import pytest

from caresetu import config, speech_hi
from caresetu.pipeline import process

S = speech_hi


# ---- number words. Anchors checked against the Hindustani numerals table (en.wikipedia.org, 2026-12-17)


@pytest.mark.parametrize(
    "n, words",
    [
        (0, "शून्य"),
        (6, "छह"),
        (19, "उन्नीस"),
        (29, "उनतीस"),
        (31, "इकत्तीस"),
        (39, "उनतालीस"),
        (49, "उनचास"),
        (59, "उनसठ"),
        (69, "उनहत्तर"),
        (79, "उनासी"),
        (89, "नवासी"),
        (99, "निन्यानवे"),
        (100, "एक सौ"),
        (150, "एक सौ पचास"),
        (1000, "एक हज़ार"),
        (2026, "दो हज़ार छब्बीस"),
        (8200, "आठ हज़ार दो सौ"),
        (100000, "एक लाख"),
    ],
)
def test_number_words(n, words):
    assert S.int_words(n) == words


def test_every_whole_number_up_to_a_lakh_reads_back_the_same():
    for n in range(0, 100001):
        assert S.spoken_numbers(S.int_words(n)) == [n], n


@pytest.mark.parametrize(
    "token, words, value",
    [
        ("100.4", "एक सौ दशमलव चार", 100.4),
        ("0.4", "शून्य दशमलव चार", 0.4),
        ("3.125", "तीन दशमलव एक दो पाँच", 3.125),
        ("6.25", "छह दशमलव दो पाँच", 6.25),
        ("8,200", "आठ हज़ार दो सौ", 8200),
    ],
)
def test_decimals_are_said_digit_by_digit(token, words, value):
    assert S.number_words(token) == words
    assert S.spoken_numbers(words) == [value]


# ---- whole lines


@pytest.mark.parametrize(
    "line, expected",
    [
        ("100.4 F (38 C) से ज़्यादा बुखार", "एक सौ दशमलव चार डिग्री फ़ारेनहाइट (अड़तीस डिग्री सेल्सियस) से ज़्यादा बुखार"),
        ("500 mg लें", "पाँच सौ मिलीग्राम लें"),
        ("5-5 मिनट के अंतर पर", "पाँच पाँच मिनट के अंतर पर"),
        ("8-10 गिलास पानी", "आठ से दस गिलास पानी"),
        ("ब्लड प्रेशर 150/100", "ब्लड प्रेशर एक सौ पचास बटा एक सौ"),
        ("½ गोली", "आधी गोली"),
        ("1½ गोली", "डेढ़ गोली"),
        ("पैक पर दवा की ताकत: 0.5%", "पैक पर दवा की ताकत: शून्य दशमलव पाँच प्रतिशत"),
        ("शुगर 200 mg/dl से ज़्यादा", "शुगर दो सौ मिलीग्राम प्रति डेसीलीटर से ज़्यादा"),
        ("40 mg 3 दिन → 30 mg 3 दिन", "चालीस मिलीग्राम तीन दिन, तीस मिलीग्राम तीन दिन"),
    ],
)
def test_lines_are_spoken_with_words_only(line, expected):
    out = S.to_speech(line)
    assert out == expected
    assert S.spoken_numbers(line) == S.spoken_numbers(out)


def test_codes_with_letters_and_digits_stay_as_written():
    out = S.to_speech("HbA1c जाँच, Vitamin D3 और 2D Echo")
    assert out == "HbA1c जाँच, Vitamin D3 और 2D Echo"  # nothing in a code is spoken as a number


def test_the_check_catches_a_code_spoken_as_a_number(monkeypatch):
    # the fault found on 2026-12-17: "D3" was spoken as "एक" (its placeholder number was converted)
    real = S.to_speech
    monkeypatch.setattr(S, "to_speech", lambda line: real(line).replace("D3", "एक"))
    monkeypatch.setattr(S, "sheet_lines", lambda ctx: ["Vitamin D3 लें"])
    _, problems = S.build({"rows": []})
    assert any("code was not kept" in p for p in problems)


def test_any_error_while_converting_means_no_audio(monkeypatch):
    def broken(line):
        raise IndexError("boom")

    monkeypatch.setattr(S, "to_speech", broken)
    monkeypatch.setattr(S, "sheet_lines", lambda ctx: ["500 mg"])
    _, problems = S.build({"rows": []})
    assert problems == ["IndexError: boom"]


def test_a_visit_date_is_spoken_once_in_hindi():
    out = S.to_speech("2026-06-05 (शुक्रवार, 5 जून 2026): प्रसूति OPD")
    assert out == "पाँच जून दो हज़ार छब्बीस, शुक्रवार: प्रसूति OPD"


def test_a_date_written_two_ways_that_disagree_is_refused():
    with pytest.raises(ValueError):
        S.to_speech("2026-06-05 (शुक्रवार, 6 जून 2026): OPD")


# ---- whole plans


def plan_ctx(text: str):
    from app import views

    return views.sheet_model(process("T", text), "hi")


DEMO = (config.FULL_CODE / "docs" / "demo_new_summary.txt").read_text(encoding="utf-8")


def test_plan_speech_has_no_digits_no_name_and_every_medicine():
    ctx = plan_ctx(DEMO)
    text, problems = S.build(ctx)
    assert problems == []
    assert not any(ch.isdigit() for ch in text.replace("D3", ""))
    assert "Sunita" not in text and "Rao" not in text
    for name in ("Cefuroxime", "Pantoprazole", "Shelcal"):
        assert name in text
    assert "पाँच सौ मिलीग्राम" in text  # Cefuroxime 500 mg


def test_the_check_catches_a_number_spoken_wrongly(monkeypatch):
    ctx = plan_ctx(DEMO)
    real = S.number_words
    monkeypatch.setattr(S, "number_words", lambda t: real(t.split(".")[0]))  # a fault: drops the decimals
    _, problems = S.build(ctx)
    assert any("numbers differ" in p for p in problems)  # 100.4 F would be said as 100


def test_every_dev_plan_can_be_spoken_and_checked():
    try:
        texts = config.load_summaries()
        ids = config.load_split_ids("dev")
    except FileNotFoundError:
        pytest.skip("official pack not unpacked")
    from app import views

    for sid in ids:
        res = process(sid, texts[sid])
        ctx = views.sheet_model(res, "hi")
        text, problems = S.build(ctx)
        assert problems == [], (sid, problems[:2])
        if res.plan.patient_name:
            assert res.plan.patient_name not in text, sid


def test_speech_is_json_safe():
    text, _ = S.build(plan_ctx(DEMO))
    assert json.loads(json.dumps(text)) == text
