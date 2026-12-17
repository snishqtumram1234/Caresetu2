"""Words whose Hindi is fixed: if the English has the word, the machine Hindi must contain one of these stems.

This catches errors a back-translation cannot see (the "calf" of the leg translated as a young cow comes back
as "calf") and dropped words ("jaggery" turned into "butter"). Keys are regular expressions on the English
(whole words, any case); values are Hindi stems, any one of which must appear.
"""

from __future__ import annotations

import re

GLOSSARY: dict[str, list[str]] = {
    # direction of breathing (breathe in / out)
    r"breathe out|breathing out|exhale": ["बाहर", "छोड़"],
    r"breathe in|breathing in|inhale(?! ?r)": ["अंदर", "भीतर"],
    # body
    r"calf|calves": ["पिंडली", "पिण्डली"],
    r"gums?": ["मसूड़", "मसूढ़"],
    r"jaundice": ["पीलिया"],
    r"urine|urinat\w*|pee": ["पेशाब", "मूत्र"],
    r"stools?|motions?": ["मल", "पाखाना", "शौच", "टट्टी"],
    r"vomit\w*": ["उल्टी", "उलटी", "वमन"],
    r"wounds?": ["घाव"],
    r"pus": ["मवाद", "पस", "पीप"],
    r"private (?:area|parts)": ["गुप्तांग", "निजी", "प्राइवेट"],
    r"passing (?:clots|stones?)": ["निकल"],
    r"clots?": ["थक्क"],
    r"constipat\w*": ["कब्ज"],
    r"diarrh\w*|loose motions?": ["दस्त"],
    r"sneez\w*": ["छींक"],
    r"itch\w*": ["खुजली"],
    r"rash": ["दाने", "चकत्त", "रैश"],
    r"chills|shivering": ["ठंड", "कंपकंपी", "कँपकँपी", "ठिठुर", "सर्दी"],
    r"stitch(?:es)?|sutures?": ["टांक", "टाँक", "सिलाई"],
    r"dressing": ["ड्रेसिंग", "पट्टी"],
    r"fever": ["बुखार", "ज्वर"],
    r"chest": ["छाती", "सीन"],
    r"heart": ["दिल", "हृदय", "हार्ट"],
    r"kidneys?": ["गुर्द", "किडनी"],
    r"liver": ["जिगर", "लिवर", "यकृत"],
    r"lungs?": ["फेफड़"],
    r"stomach|belly|abdomen|abdominal": ["पेट", "उदर"],
    r"legs?": ["पैर", "टांग", "टाँग"],
    r"feet|foot": ["पैर", "पाँव", "पांव", "तलव"],
    r"toes?": ["उंगल", "उँगल", "अंगुल", "अँगुल"],
    r"fingers?|fingertips?": ["उंगल", "उँगल", "अंगुल", "अँगुल"],
    r"knees?": ["घुटन"],
    r"thighs?": ["जांघ", "जाँघ"],
    r"hips?": ["कूल्ह", "कूल्ह"],
    r"eyes?": ["आंख", "आँख", "नेत्र"],
    r"lips?": ["होंठ", "होठ", "ओंठ"],
    r"tongue": ["जीभ"],
    r"teeth|tooth": ["दांत", "दाँत"],
    r"breasts?": ["स्तन"],
    r"head": ["सिर", "सर"],
    r"blood": ["खून", "रक्त", "ब्लड"],
    r"bleed\w*": ["खून", "रक्त"],
    r"swelling|swollen": ["सूजन", "सूज"],
    r"pain\w*": ["दर्द", "पीड़ा"],
    r"faint\w*|unconscious\w*": ["बेहोश", "मूर्छ", "मूर्च्छ"],
    r"cough\w*": ["खांसी", "खाँसी", "खाँस", "खांस"],
    r"weigh\w*": ["वजन", "वज़न", "भार", "तौल"],
    r"blood pressure|bp": ["रक्तचाप", "प्रेशर", "बीपी"],
    r"diabet\w*": ["मधुमेह", "डायबिटीज", "डायबिटीज़", "शुगर"],
    r"tb|tuberculosis": ["टीबी", "तपेदिक", "क्षय", "TB"],
    r"insulin": ["इंसुलिन", "इन्सुलिन"],
    r"tablets?|pills?": ["गोली", "गोलि", "टैबलेट", "टेबलेट"],
    r"inhaler": ["इनहेलर"],
    # food and habits
    r"salt": ["नमक"],
    r"sugar": ["चीनी", "शुगर", "शर्करा"],
    r"sweets?": ["मिठाई", "मीठ"],
    r"jaggery|gur": ["गुड़"],
    r"honey": ["शहद"],
    r"pickles?": ["अचार"],
    r"papad": ["पापड़", "पापाड", "पापड"],
    r"oil|oily": ["तेल"],
    r"ghee": ["घी"],
    r"butter": ["मक्खन"],
    r"milk": ["दूध"],
    r"dal|daal": ["दाल"],
    r"paneer": ["पनीर"],
    r"curd|dahi": ["दही"],
    r"eggs?": ["अंड"],
    r"protein": ["प्रोटीन"],
    r"tea": ["चाय"],
    r"water": ["पानी", "जल"],
    r"fluids?|liquids?": ["तरल", "पानी", "द्रव"],
    r"fruits?": ["फल"],
    r"vegetables?": ["सब्ज"],
    r"fried": ["तल", "तला", "तली", "तले"],
    r"alcohol|liquor": ["शराब", "मद्य", "अल्कोहल"],
    r"tobacco|gutkha": ["तंबाकू", "तम्बाकू", "गुटखा"],
    r"smok\w*": ["धूम्रपान", "धुआ", "धुएं", "धुएँ", "धुंए", "धुंआ", "सिगरेट", "बीड़ी"],
    r"dust": ["धूल"],
    r"crutch\w*": ["बैसाखी"],
    r"chemist|pharmacy|medical store": [
        "केमिस्ट",
        "दवा की दुकान",
        "दवाई की दुकान",
        "दवा दुकान",
        "फार्मेसी",
        "मेडिकल स्टोर",
    ],
    r"walker": ["वॉकर", "वाकर"],
    r"walk(?!ers?\b)\w*": ["चल", "टहल", "घूम"],
    r"driv\w*": ["गाड़ी", "वाहन", "ड्राइव", "चलाएं", "चलाएँ"],
    r"bath\w*": ["नहा", "स्नान"],
    r"lift\w*": ["उठा"],
    # time
    r"weeks?": ["सप्ताह", "हफ्त", "हफ़्त"],
    r"months?": ["महीन", "माह"],
    r"days?|daily": ["दिन", "रोज", "रोज़", "प्रतिदिन", "दैनिक"],
    r"minutes?": ["मिनट"],
    r"hours?": ["घंट", "घण्ट"],
    r"morning": ["सुबह", "प्रातः"],
    r"night": ["रात"],
    r"bedtime|at bed": ["सोने", "सोते", "सोन"],
    r"breakfast": ["नाश्त"],
    r"lunch": ["दोपहर"],
    r"dinner": ["रात"],
    r"twice": ["दो बार", "2 बार"],
    r"thrice|three times": ["तीन बार", "3 बार"],
    r"once": ["एक बार", "1 बार", "बार"],
    # which one: 'either leg' is one leg, never both
    r"either": ["किसी", "एक"],
    r"both": ["दोनों"],
}

# Whole Hindi words given to the translator as a hint, for words it is known to get wrong (second try only)
HINTS: dict[str, str] = {
    r"pus": "मवाद",
    r"calf|calves": "पिंडली",
    r"gums?": "मसूड़े",
    r"jaundice": "पीलिया",
    r"jaggery": "गुड़",
    r"crutch(?:es)?": "बैसाखी",
    r"stitch(?:es)?": "टांके",
    r"private (?:area|parts)": "गुप्तांग",
}
_HINTS = [(re.compile(rf"\b(?:{k})\b", re.I), v) for k, v in HINTS.items()]


def with_hints(en: str) -> str | None:
    """`en` with hard words replaced by their Hindi (fed to the translator only), or None if it has none."""
    out = en
    for rx, hi in _HINTS:
        out = rx.sub(hi, out)
    return out if out != en else None


_COMPILED = [(re.compile(rf"\b(?:{k})\b", re.I), v) for k, v in GLOSSARY.items()]


def covered_words(en: str, hi: str) -> set[str]:
    """English words (lower case) of glossary terms whose fixed Hindi is in `hi`: the Hindi is known right."""
    out: set[str] = set()
    for rx, stems in _COMPILED:
        for m in rx.finditer(en):
            if any(s in hi for s in stems):
                out |= {w.lower() for w in re.findall(r"[A-Za-z]+", m.group(0))}
    return out


def missing_terms(en: str, hi: str) -> list[str]:
    """English words from the glossary whose Hindi is not in `hi`."""
    out = []
    for rx, stems in _COMPILED:
        m = rx.search(en)
        if m and not any(s in hi for s in stems):
            out.append(m.group(0))
    return out
