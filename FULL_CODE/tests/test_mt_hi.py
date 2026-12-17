"""The safety gate for machine Hindi (works without the model) and, if the model is installed, real lines."""

from __future__ import annotations

import pytest

from caresetu import mt_hi
from caresetu.mt_glossary import missing_terms

GOOD = (
    "Drink not more than 1.5 litres of fluid in a day",
    "एक दिन में 1.5 लीटर से अधिक तरल पदार्थ न पीएं",
    "Do not drink more than 1.5 liters of liquids a day",
)


def test_good_line_passes():
    assert mt_hi.problem(*GOOD) is None


@pytest.mark.parametrize(
    "en,hi,back,why",
    [
        # a number changed
        (GOOD[0], GOOD[1].replace("1.5", "2"), GOOD[2], "numbers"),
        # the "not" lost: the instruction is flipped
        (GOOD[0], "एक दिन में 1.5 लीटर से अधिक तरल पदार्थ पीएं", GOOD[2], "negation"),
        # a "not" added that the English does not have
        (
            "Drink 2 to 3 litres of fluids a day",
            "प्रतिदिन 2 से 3 लीटर तरल पदार्थ न पिएं",
            "Do not drink 2 to 3 liters of fluids a day",
            "negation",
        ),
        # half-English word glued into Hindi
        (
            "Acute decompensated heart failure",
            "तीव्र विकompensated दिल की विफलता",
            "acute decompensated heart failure",
            "script",
        ),
        # pickles -> butter: the glossary needs अचार
        (
            "Salt less than 1 teaspoon a day, no pickles or papad",
            "प्रति दिन 1 चम्मच से कम नमक, कोई मक्खन या पपड़ नहीं",
            "Less than 1 teaspoon of salt per day, no pickles or papad",
            "glossary",
        ),
        # calf of the leg -> young cow; the back-translation cannot see it, the glossary can
        ("Pain in the calf", "बछड़े में दर्द", "Pain in the calf", "glossary"),
        # breathe out -> breathe in
        ("Breathe out slowly", "धीरे-धीरे सांस लें", "Breathe slowly", "glossary"),
        # meaning lost: 'raised' is gone from the Hindi, and so from the back-translation
        ("Keep the leg raised on a pillow", "पैर को तकिए पर रखें", "Keep the leg on the pillow", "meaning"),
        # the "not" in 'जब तक ... नहीं' (Hindi for 'until') is allowed, but the main "not" must still be there
        (
            "Do not bathe until stitches are removed",
            "जब तक टांके नहीं हटा दिए जाते तब तक स्नान करें",
            "Bathe until the stitches are removed",
            "negation",
        ),
        # 'either leg' made into 'both legs'
        ("Pain in either leg", "दोनों पैरों में दर्द", "Pain in both legs", "glossary"),
    ],
)
def test_bad_machine_hindi_is_refused(en, hi, back, why):
    assert mt_hi.problem(en, hi, back) == why


@pytest.mark.parametrize(
    "en,hi,back",
    [
        # correct Hindi whose back-translation picks a wrong English word: बैसाखी is crutches, दाल is dal
        ("Use a walker or crutches", "एक वॉकर या बैसाखी का उपयोग करें", "use a walker or chicken"),
        (
            "Normal food with more protein (dal, eggs, milk, paneer)",
            "अधिक प्रोटीन वाला सामान्य भोजन (दाल, अंडे, दूध, पनीर)",
            "Common foods high in protein (cereals, eggs, milk, cheese)",
        ),
        # Hindi says 'until X' as 'जब तक X नहीं'
        (
            "Bathe below the waist only until stitches are removed",
            "केवल तब तक कमर के नीचे स्नान करें जब तक टांके नहीं हटा दिए जाते",
            "Only bathe below the waist until the stitches are removed.",
        ),
    ],
)
def test_right_hindi_is_not_refused(en, hi, back):
    assert mt_hi.problem(en, hi, back) is None


def test_glossary_needs_the_fixed_hindi_word():
    assert missing_terms("Eyes turning yellow (jaundice)", "आंखें पीली (पित्ताशय)") == ["jaundice"]
    assert missing_terms("Eyes turning yellow (jaundice)", "आँखों का पीला होना (पीलिया)") == []


def test_nothing_is_translated_without_the_model(monkeypatch, tmp_path):
    monkeypatch.setenv("CARESETU_MT_DIR", str(tmp_path))
    mt_hi._engine.cache_clear()
    try:
        assert mt_hi.translate(["Keep the wound clean"]) == {}
    finally:
        monkeypatch.undo()
        mt_hi._engine.cache_clear()


@pytest.mark.skipif(not mt_hi.available(), reason="machine-translation model not installed")
def test_real_model_on_basic_lines():
    got = mt_hi.translate(
        ["Drink not more than 1.5 litres of fluid in a day", "Do not lift heavy weights for 4 weeks"]
    )
    assert "1.5" in got["Drink not more than 1.5 litres of fluid in a day"]
    assert "4" in got["Do not lift heavy weights for 4 weeks"]


@pytest.mark.parametrize(
    "en,hi,back",
    [
        (
            "Swelling of legs coming back",
            "पैरों की सूजन वापस आ रही है",
            "The swelling of the feet is coming back.",
        ),
        (
            "Diabetic food, no sugar or sweets",
            "मधुमेह के लिए भोजन, बिना चीनी या मिठाई के",
            "Food for diabetes, without sugar or sweets.",
        ),
        (
            "Salt less than 1 teaspoon a day, no pickles or papad",
            "नमक एक दिन में 1 चम्मच से कम, कोई अचार या पापाड नहीं",
            "Salt less than 1 teaspoon a day, no pickles or papad.",
        ),
    ],
)
def test_correct_hindi_with_other_word_forms_passes(en, hi, back):
    assert mt_hi.problem(en, hi, back) is None
