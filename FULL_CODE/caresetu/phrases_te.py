"""Telugu phrase bank: DRAFT, not yet checked by a Telugu reader, and not used by the app or the submission.

Same keys and rules as phrases_hi (checked by tests/test_phrases_te.py):
- drug names, doses, numbers stay in Latin script with Western digits; dates stay YYYY-MM-DD;
- a Telugu sentence holds exactly the numbers of the English sentence it translates (no number added or lost);
- no drug name is brought in.

The 72 lines of the first Telugu checking sheet (2026-12-17) are used as written there, except:
- line 46 "Heart beating fast or unevenly": the sheet said "క్రమం తప్పకుండా" (= regularly, the opposite);
  here "క్రమం తప్పి (అస్తవ్యస్తంగా)";
- line 8 "How long": "ఎంత కాలం" (the sheet's "ఎన్ని రోజులు" means only "how many days");
- line 13 "Next hospital visits": "మళ్ళీ ఆసుపత్రికి ఎప్పుడు రావాలి" (plainer);
- line 37 "till next review": "తదుపరి చెకప్ వరకు" ("పరీక్ష" reads as "test/exam").
Everything else is new and is listed on the second checking sheet (scripts/telugu_check_sheet.py).
"""

from __future__ import annotations

import re

from caresetu.phrases_hi import key  # the same lookup key as the Hindi bank

# ----------------------------------------------------------------------------------------------- headings
TITLE = "నా సంరక్షణ ప్రణాళిక"
NAME = "పేరు"
AGE = "వయస్సు"
YEARS = "సంవత్సరాలు"
WENT_HOME = "ఆసుపత్రి నుండి డిశ్చార్జ్ అయిన తేదీ"
WHY = "మిమ్మల్ని ఆసుపత్రిలో ఎందుకు చేర్చారు"
TREATED_BY = "{dept} విభాగంలో ఈ వ్యాధులకు మీకు చికిత్స జరిగింది:"
MEDICINES = "మీ మందులు (రాసినట్లే సరిగ్గా వేసుకోండి)"
NO_MEDICINES = "ఇంట్లో వేసుకోవడానికి కొత్త మందులు ఏవీ రాయలేదు."
STOP = "ఈ మందులను ఆపండి"
WARNING = "వీటిలో ఏది జరిగినా వెంటనే ఆసుపత్రికి వెళ్లండి"
DIET = "ఆహారం"
ACTIVITY = "నడక మరియు పనులు"
WOUND = "గాయం సంరక్షణ"
OTHER = "ఇతర సలహాలు"
VISITS = "మళ్ళీ ఆసుపత్రికి ఎప్పుడు రావాలి"
EMERGENCY = "అత్యవసర పరిస్థితిలో {hosp} క్యాజువాలిటీకి (రాత్రింబవళ్ళు తెరిచి ఉంటుంది) వెళ్లండి."
EMERGENCY_GENERIC = "అత్యవసర పరిస్థితిలో వెంటనే ఆసుపత్రి క్యాజువాలిటీకి వెళ్లండి."
UNCLEAR = "ఏదైనా అర్థం కాకపోతే, ఏ మందునైనా మార్చే ముందు మీ డాక్టర్ లేదా నర్స్‌ను అడగండి."
SHOW = "ఈ ప్రణాళిక మీ డిశ్చార్జ్ సమ్మరీ నుండి తయారైంది. ప్రతి చెకప్‌కు వచ్చినప్పుడు దీన్ని మీ డాక్టర్‌కు చూపించండి."
PURPOSE = "ఇది దేనికి"
BRING = "వెంట తీసుకురండి"
REASON = "కారణం"
FALLBACK = "డాక్టర్ ఇచ్చిన ఈ సలహాను పాటించండి (ఇంగ్లీష్‌లో రాసి ఉంది, డాక్టర్ లేదా నర్స్‌ను అడిగి అర్థం చేసుకోండి)"

# the audio's own first sentence (sheet 1, line 31); its last sentence is UNCLEAR (line 32)
SPEECH_INTRO = "ఇది మీ మందులు మరియు సంరక్షణ ప్రణాళిక. డాక్టర్ లేదా నర్స్ దీనిని తనిఖీ చేసి ఆమోదించారు."

HOSPITALS = {"Chandrapuri District Hospital": "చంద్రపురి జిల్లా ఆసుపత్రి"}

DEPARTMENTS = {
    "cardiology": "గుండె వ్యాధుల (కార్డియాలజీ)",
    "general medicine": "జనరల్ మెడిసిన్",
    "medicine": "మెడిసిన్",
    "general surgery": "జనరల్ సర్జరీ",
    "obg": "స్త్రీ వ్యాధులు మరియు ప్రసూతి",
    "obstetrics & gynaecology": "స్త్రీ వ్యాధులు మరియు ప్రసూతి",
    "orthopaedics": "ఎముకల వ్యాధుల (ఆర్థోపెడిక్స్)",
    "pulmonary medicine": "ఊపిరితిత్తుల వ్యాధుల (పల్మనరీ మెడిసిన్)",
}

MONTHS = [
    "జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్",
    "జూలై", "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్",
]  # fmt: skip
DAYS = ["సోమవారం", "మంగళవారం", "బుధవారం", "గురువారం", "శుక్రవారం", "శనివారం", "ఆదివారం"]
SLOTS = {"Morning": "ఉదయం", "Afternoon": "మధ్యాహ్నం", "Evening": "సాయంత్రం", "Night": "రాత్రి"}

# ----------------------------------------------------------------------------------------------- medicines
FREQ = {
    "OD": "రోజుకు 1 సారి",
    "BD": "రోజుకు 2 సార్లు",
    "TDS": "రోజుకు 3 సార్లు",
    "QID": "రోజుకు 4 సార్లు",
    "HS": "రాత్రి పడుకునే ముందు, రోజుకు 1 సారి",
    "WEEKLY": "వారానికి 1 సారి",
    "SOS": "అవసరమైనప్పుడు మాత్రమే",
}
TIMING = {
    "after_food": "తిన్న తర్వాత",
    "before_food": "తినడానికి ముందు",
    "before_breakfast": "అల్పాహారానికి (టిఫిన్‌కు) ముందు",
    "empty_stomach": "ఖాళీ కడుపుతో",
    "after_breakfast": "అల్పాహారం (టిఫిన్) తర్వాత",
    "after_lunch": "మధ్యాహ్న భోజనం తర్వాత",
    "after_dinner": "రాత్రి భోజనం తర్వాత",
    "with_evening_meal": "సాయంత్రం భోజనంతో పాటు",
    "before_meals_15": "భోజనానికి 15 నిమిషాల ముందులోపు",
    "before_meals_30": "భోజనానికి అరగంట ముందు",
    "before_bf_dinner_30": "టిఫిన్‌కు మరియు రాత్రి భోజనానికి అరగంట ముందు",
    "at_10pm": "రాత్రి 10 గంటలకు",
}
HALF_HOUR_BEFORE_BREAKFAST = "అల్పాహారానికి (టిఫిన్‌కు) అరగంట ముందు"
SLOT_MEALS = ["టిఫిన్‌కు ముందు", "మధ్యాహ్న భోజనానికి ముందు", "రాత్రి భోజనానికి ముందు", "పడుకునే ముందు"]
SOS_FOR = {
    "for breathlessness / wheeze": "ఆయాసం లేదా పిల్లికూతలు వచ్చినప్పుడు",
    "for wheeze or breathlessness": "పిల్లికూతలు లేదా ఆయాసం వచ్చినప్పుడు",
    "for wheeze": "పిల్లికూతలు (విజిల్ లాంటి శబ్దం) వచ్చినప్పుడు",
    "for breathlessness": "ఆయాసం వచ్చినప్పుడు",
    "for vomiting": "వాంతులు అయినప్పుడు",
    "for nausea": "వికారంగా ఉన్నప్పుడు",
    "for headache": "తలనొప్పి వచ్చినప్పుడు",
    "for cough": "దగ్గు వచ్చినప్పుడు",
    "for constipation": "మలబద్ధకం ఉన్నప్పుడు",
    "for acidity": "ఎసిడిటీ (కడుపులో మంట) ఉన్నప్పుడు",
    "for chest pain": "ఛాతీ నొప్పి వచ్చినప్పుడు",
    "for fever": "జ్వరం వచ్చినప్పుడు",
    "for fever / pain": "జ్వరం లేదా నొప్పి ఉన్నప్పుడు",
    "for fever or pain": "జ్వరం లేదా నొప్పి ఉన్నప్పుడు",
    "for nausea / vomiting": "వికారం లేదా వాంతులు ఉన్నప్పుడు",
    "for nausea or vomiting": "వికారం లేదా వాంతులు ఉన్నప్పుడు",
    "for pain": "నొప్పి ఉన్నప్పుడు",
    "for severe pain": "తీవ్రమైన నొప్పి ఉన్నప్పుడు",
    "for severe pain only": "తీవ్రమైన నొప్పి ఉన్నప్పుడు మాత్రమే",
}
# count units: Telugu changes the noun after 1 ("1 మాత్ర", "2 మాత్రలు"); Hindi does not
FORM_WORD = {
    "tablets": "మాత్ర",
    "capsules": "క్యాప్సూల్",
    "puffs": "పఫ్",
    "drops": "చుక్క",
    "sachets": "సాచెట్ (పొట్లం)",
}
FORM_WORD_PLURAL = {
    "tablets": "మాత్రలు",
    "capsules": "క్యాప్సూల్స్",
    "puffs": "పఫ్‌లు",
    "drops": "చుక్కలు",
    "sachets": "సాచెట్‌లు (పొట్లాలు)",
}
VERB = {
    "inhaler": "వేసుకోండి (శ్వాసతో లోపలికి పీల్చండి)",
    "rotacap": "వేసుకోండి (శ్వాసతో లోపలికి పీల్చండి)",
    "injection": "ఇంజెక్షన్ చేసుకోండి",
    "eye drops": "కంట్లో వేయండి",
}
TAKE = "వేసుకోండి"
SL_VERB = "నాలుక కింద పెట్టుకోండి (అక్కడే కరగనివ్వండి)"
THEN = "తర్వాత"
THEN_STOP = "ఆ తర్వాత ఆపేయండి."
DUR_DAYS = "{n} రోజుల పాటు కొనసాగించండి"
DUR_WEEKS = "{n} వారాల పాటు కొనసాగించండి"
DUR_MONTHS = "{n} నెలల పాటు కొనసాగించండి"
DUR_YEARS = "{n} సంవత్సరాల పాటు కొనసాగించండి"
# n = 1 takes the singular noun in Telugu
DUR_ONE = {
    "days": "1 రోజు పాటు కొనసాగించండి",
    "weeks": "1 వారం పాటు కొనసాగించండి",
    "months": "1 నెల పాటు కొనసాగించండి",
    "years": "1 సంవత్సరం పాటు కొనసాగించండి",
}
DUR_REVIEW = "తదుపరి చెకప్ (review) వరకు కొనసాగించండి"
DUR_LIFELONG = "జీవితాంతం రోజూ వేసుకోండి (మీ అంతట మీరు ఆపవద్దు)"
MAX_DOSES = "రోజు మొత్తంలో {n} సార్ల కంటే ఎక్కువ వేసుకోవద్దు."
MAX_UNITS = "రోజు మొత్తంలో {n} {unit} కంటే ఎక్కువ వేసుకోవద్దు."
MAX_OTHER = "ఒక రోజు పరిమితి: {s}"
STOP_LINE = "{name} వేసుకోవడం ఆపండి. ఇకపై అస్సలు వేసుకోవద్దు."
STOP_OLD_DOSE = "పాత {strength} మోతాదును ఆపండి: {name}. ఇకపై అస్సలు వేసుకోవద్దు."
CONTINUE = "ఇంతకు ముందు నుంచి వాడుతున్న {what} మందులను ఎప్పటిలాగే వేసుకుంటూ ఉండండి; వాటిలో ఏ మార్పూ చేయవద్దు."
CONTINUE_GENERIC = "ఇంతకు ముందు నుంచి వాడుతున్న మందులను ఎప్పటిలాగే వేసుకుంటూ ఉండండి; వాటిలో ఏ మార్పూ చేయవద్దు."
CONDITIONS = {
    "htn": "హై బీపీ",
    "t2dm": "టైప్ 2 షుగర్ (డయాబెటిస్)",
    "bph": "ప్రోస్టేట్ పెరుగుదల",
    "hypothyroidism": "థైరాయిడ్ లోపం",
    "glaucoma": "నీటి కాసులు (గ్లాకోమా)",
    "dyslipidaemia": "ఎక్కువ కొలెస్ట్రాల్",
}
STRENGTH_NOTE = "ప్యాక్‌పై మందు బలం (strength): {s}"

PURPOSES = {  # drug_reference plain_language_purpose -> Telugu
    "relieves pain and swelling": "నొప్పి మరియు వాపు తగ్గించడానికి",
    "thins the blood to prevent clots and stroke; needs regular INR blood tests": "రక్తాన్ని పలుచగా చేసి గడ్డలు మరియు పక్షవాతం రాకుండా కాపాడటానికి; దీనికి క్రమం తప్పకుండా INR రక్త పరీక్షలు చేయించుకోవాలి",
    "lowers blood pressure": "బీపీ (రక్తపోటు) తగ్గించడానికి",
    "antibiotic that kills the germs causing infection": "ఇన్ఫెక్షన్ కలిగించే క్రిములను చంపే యాంటీబయాటిక్",
    "thins the blood to prevent clots and stroke": "రక్తాన్ని పలుచగా చేసి గడ్డలు మరియు పక్షవాతం రాకుండా కాపాడటానికి",
    "thins the blood to prevent clots": "రక్తాన్ని పలుచగా చేసి గడ్డలు కట్టకుండా ఆపడానికి",
    "lowers cholesterol and protects the heart and blood vessels": "కొలెస్ట్రాల్ తగ్గించి, గుండెను మరియు రక్తనాళాలను కాపాడటానికి",
    "slows the heart rate and protects the heart": "గుండె వేగాన్ని తగ్గించి, గుండెను కాపాడటానికి",
    "daily controller inhaler that keeps the airways open and calm": "ప్రతిరోజూ వాడే ఇన్‌హేలర్, ఇది శ్వాస నాళాలను తెరిచి, ప్రశాంతంగా ఉంచుతుంది",
    "calcium for strong bones": "ఎముకలు గట్టిగా ఉండటానికి కాల్షియం",
    "slows the heart rate and helps a weak heart": "గుండె వేగాన్ని తగ్గించి, బలహీనమైన గుండెకు సహాయపడటానికి",
    "antibiotic injection before surgery": "ఆపరేషన్‌కు ముందు ఇచ్చే యాంటీబయాటిక్ ఇంజెక్షన్",
    "injectable antibiotic": "ఇంజెక్షన్ రూపంలో ఇచ్చే యాంటీబయాటిక్",
    "vitamin d for strong bones": "ఎముకలు గట్టిగా ఉండటానికి విటమిన్ డి",
    "helps the heart and kidneys; in diabetes it also lowers blood sugar": "గుండెకు మరియు కిడ్నీలకు సహాయపడుతుంది; షుగర్ (డయాబెటిస్) ఉన్నవారిలో బ్లడ్ షుగర్‌ను కూడా తగ్గిస్తుంది",
    "painkiller": "నొప్పి తగ్గించే మందు",
    "controls a fast, irregular heartbeat": "వేగంగా, క్రమం తప్పి కొట్టుకునే గుండెను అదుపులో ఉంచడానికి",
    "slows a fast heartbeat": "వేగంగా కొట్టుకునే గుండెను నెమ్మదింపజేయడానికి",
    "lowers blood pressure and protects the heart and kidneys": "బీపీ తగ్గించి, గుండెను మరియు కిడ్నీలను కాపాడటానికి",
    "injection that prevents blood clots in the legs": "కాళ్ళ రక్తనాళాల్లో రక్తం గడ్డ కట్టకుండా ఆపే ఇంజెక్షన్",
    "iron tablet that builds up blood (haemoglobin)": "రక్తాన్ని (హీమోగ్లోబిన్) పెంచే ఐరన్ మాత్ర",
    "blood thinner injection": "రక్తాన్ని పలుచగా చేసే ఇంజెక్షన్",
    "removes extra water from the body by making you pass more urine": "ఎక్కువ మూత్రం వచ్చేలా చేసి, శరీరంలోని అదనపు నీటిని బయటకు పంపడానికి",
    "lowers blood sugar": "బ్లడ్ షుగర్ తగ్గించడానికి",
    "steroid injection": "స్టెరాయిడ్ ఇంజెక్షన్",
    "quick-acting insulin that controls the sugar rise after meals": "త్వరగా పనిచేసే ఇన్సులిన్, ఇది భోజనం తర్వాత షుగర్ పెరగకుండా అదుపు చేస్తుంది",
    "long-acting insulin that controls blood sugar through the day and night": "ఎక్కువసేపు పనిచేసే ఇన్సులిన్, ఇది పగలు మరియు రాత్రి బ్లడ్ షుగర్‌ను అదుపులో ఉంచుతుంది",
    "mixed insulin taken before breakfast and dinner to control blood sugar": "మిశ్రమ ఇన్సులిన్, బ్లడ్ షుగర్‌ను అదుపు చేయడానికి టిఫిన్‌కు మరియు రాత్రి భోజనానికి ముందు వేసుకోవాలి",
    "short-acting insulin that controls the sugar rise after meals": "తక్కువసేపు పనిచేసే ఇన్సులిన్, ఇది భోజనం తర్వాత షుగర్ పెరగకుండా అదుపు చేస్తుంది",
    "nebulised airway opener": "నెబ్యులైజర్ (ఆవిరి) ద్వారా ఇచ్చే, శ్వాస నాళాలను తెరిచే మందు",
    "tb medicine (4 medicines in one tablet) that kills the tb germs; the full course must be completed": "TB మందు (ఒక మాత్రలో 4 మందులు), ఇది TB క్రిములను చంపుతుంది; పూర్తి కోర్సు తప్పకుండా పూర్తి చేయాలి",
    "quick relief of chest pain; put it under the tongue": "ఛాతీ నొప్పి నుండి త్వరగా ఉపశమనం కోసం; దీన్ని నాలుక కింద పెట్టుకోండి",
    "softens stools and prevents constipation": "మలాన్ని మెత్తగా చేసి మలబద్ధకం రాకుండా ఆపడానికి",
    "thyroid hormone for an underactive thyroid": "తక్కువగా పనిచేసే థైరాయిడ్ కోసం థైరాయిడ్ హార్మోన్",
    "keeps your blood sugar under control": "బ్లడ్ షుగర్‌ను అదుపులో ఉంచడానికి",
    "injection that prevents fits in pre-eclampsia": "ప్రీ-ఎక్లాంప్సియాలో ఫిట్స్ (మూర్ఛ) రాకుండా ఆపే ఇంజెక్షన్",
    "antibiotic for infection in the belly": "కడుపులోని ఇన్ఫెక్షన్ కోసం యాంటీబయాటిక్",
    "helps prevent asthma attacks": "ఆస్తమా (ఉబ్బసం) దాడులు రాకుండా సహాయపడటానికి",
    "antibiotic ointment for the wound": "గాయంపై రాసే యాంటీబయాటిక్ ఆయింట్‌మెంట్",
    "stops nausea and vomiting": "వికారం మరియు వాంతులు ఆపడానికి",
    "injection that helps the womb contract after delivery": "ప్రసవం తర్వాత గర్భసంచి కుంచించుకుపోవడానికి సహాయపడే ఇంజెక్షన్",
    "reduces stomach acid and protects the stomach": "కడుపులో యాసిడ్ తగ్గించి, కడుపును కాపాడటానికి",
    "relieves pain and fever": "నొప్పి మరియు జ్వరం తగ్గించడానికి",
    "potassium given through a drip": "డ్రిప్ ద్వారా ఇచ్చే పొటాషియం",
    "steroid that reduces swelling in the airways": "శ్వాస నాళాల వాపు తగ్గించే స్టెరాయిడ్",
    "beta-blocker (can tighten the airways in asthma)": "బీటా-బ్లాకర్ (ఆస్తమాలో శ్వాస నాళాలను బిగుసుకుపోయేలా చేయవచ్చు)",
    "vitamin b6 that prevents nerve side effects of tb medicine": "విటమిన్ B6, ఇది TB మందుల వల్ల నరాలపై వచ్చే దుష్ప్రభావాలను ఆపుతుంది",
    "helps a weak heart pump better and lowers blood pressure": "బలహీనమైన గుండె బాగా పంప్ చేయడానికి సహాయపడి, బీపీని తగ్గించడానికి",
    "reliever inhaler that opens the airways quickly when you are breathless": "ఉపశమనం ఇచ్చే ఇన్‌హేలర్, ఆయాసం వచ్చినప్పుడు శ్వాస నాళాలను త్వరగా తెరుస్తుంది",
    "helps a weak heart and removes extra water": "బలహీనమైన గుండెకు సహాయపడి, శరీరంలోని అదనపు నీటిని బయటకు పంపడానికి",
    "helps urine flow in prostate enlargement": "ప్రోస్టేట్ పెరిగినప్పుడు మూత్రం సులభంగా రావడానికి",
    "eye drop that lowers pressure inside the eye (glaucoma)": "కంటి లోపలి ఒత్తిడిని తగ్గించే కంటి చుక్కల మందు (నీటి కాసులు/గ్లాకోమా)",
    "daily inhaler that keeps the airways open": "ప్రతిరోజూ వాడే ఇన్‌హేలర్, ఇది శ్వాస నాళాలను తెరిచి ఉంచుతుంది",
    "strong painkiller, only if the pain is severe": "బలమైన నొప్పి మందు, నొప్పి చాలా ఎక్కువగా ఉన్నప్పుడు మాత్రమే",
}

PURPOSES = {k.lower(): v for k, v in PURPOSES.items()}  # lookup is by lower-case purpose

SWITCHED = "దీని బదులు ఇప్పుడు {new} ఇచ్చారు"
STOP_REASONS = {
    "gdm - not needed after delivery": "గర్భధారణ సమయంలో వచ్చిన షుగర్ కోసం ఇచ్చారు; ప్రసవం తర్వాత అవసరం లేదు",
    "not required post delivery": "ప్రసవం తర్వాత ఇది అవసరం లేదు",
    "nsaid - avoid in heart disease": "ఇది గుండె జబ్బు ఉన్నవారు వేసుకోకూడని నొప్పి మందు",
    "antenatal aspirin - not needed after delivery": "ఇది గర్భధారణ సమయం కోసం ఇచ్చారు; ప్రసవం తర్వాత అవసరం లేదు",
    "can precipitate bronchospasm": "దీని వల్ల శ్వాస నాళాలు బిగుసుకుపోవచ్చు",
    "contraindicated in hfref": "బలహీనమైన గుండె (తక్కువ పంపింగ్) ఉన్నవారికి ఈ మందు ఇవ్వరు",
    "hypoglycaemia risk": "దీని వల్ల షుగర్ బాగా తగ్గిపోయే ప్రమాదం ఉంది",
    "low-dose aspirin of pregnancy - stop after delivery": "ఇది గర్భధారణ సమయంలో ఇచ్చే తక్కువ మోతాదు మందు; ప్రసవం తర్వాత ఆపేయాలి",
    "not safe with heart disease": "గుండె జబ్బులో ఇది సురక్షితం కాదు",
    "not suitable in weak heart (low ef)": "బలహీనమైన గుండె (తక్కువ పంపింగ్) ఉన్నవారికి ఇది సరికాదు",
    "not to be restarted (euglycaemic dka risk)": "దీన్ని మళ్ళీ మొదలుపెట్టవద్దు (రక్తంలో యాసిడ్ తయారయ్యే ప్రమాదం)",
    "now on anticoagulant": "ఇప్పుడు రక్తం పలుచబడే వేరే మందు వాడుతున్నారు",
    "now on insulin": "ఇప్పుడు ఇన్సులిన్ వాడుతున్నారు",
    "risk of ketoacidosis - do not restart": "రక్తంలో యాసిడ్ తయారయ్యే ప్రమాదం; మళ్ళీ మొదలుపెట్టవద్దు",
    "risk of low sugar": "షుగర్ బాగా తగ్గిపోయే ప్రమాదం",
    "since started on anticoagulant": "రక్తం పలుచబడే వేరే మందు మొదలుపెట్టినందువల్ల",
    "since started on insulin": "ఇన్సులిన్ మొదలుపెట్టినందువల్ల",
    "worsens asthma": "దీని వల్ల ఆస్తమా (ఉబ్బసం) పెరుగుతుంది",
}

# ----------------------------------------------------------------------------------------------- follow-ups
PLACES = {
    "children's vaccination clinic (6-week dose)": "పిల్లల టీకాల క్లినిక్ (6 వారాల డోసు)",
    "children's vaccination clinic": "పిల్లల టీకాల క్లినిక్",
    "cardiology (heart) opd": "గుండె వ్యాధుల (కార్డియాలజీ) OPD",
    "chest (lung) opd": "ఊపిరితిత్తుల వ్యాధుల (చెస్ట్) OPD",
    "diabetes clinic, medicine opd": "షుగర్ (డయాబెటిస్) క్లినిక్, మెడిసిన్ OPD",
    "general medicine opd": "జనరల్ మెడిసిన్ OPD",
    "heart failure clinic, cardiology opd": "బలహీనమైన గుండె (హార్ట్ ఫెయిల్యూర్) క్లినిక్, కార్డియాలజీ OPD",
    "hospital laboratory": "ఆసుపత్రి ల్యాబ్ (పరీక్షల గది)",
    "medicine opd": "మెడిసిన్ OPD",
    "obstetrics & gynaecology (women's) opd": "స్త్రీ వ్యాధులు మరియు ప్రసూతి OPD",
    "orthopaedics (bone) opd": "ఎముకల వ్యాధుల (ఆర్థోపెడిక్స్) OPD",
    "physiotherapy dept": "ఫిజియోథెరపీ విభాగం",
    "physiotherapy department": "ఫిజియోథెరపీ విభాగం",
    "surgery opd": "సర్జరీ OPD",
    "tb clinic (dots centre)": "TB క్లినిక్ (DOTS కేంద్రం)",
}
PURPOSES_FU = {
    "2d echo (ultrasound scan of the heart) and check-up": "గుండె అల్ట్రాసౌండ్ (2D Echo) మరియు చెకప్",
    "75 g sugar drink test (ogtt)": "75 g గ్లూకోజ్ తాగించి షుగర్ పరీక్ష (OGTT)",
    "baby's 6-week vaccines": "బిడ్డకు 6 వారాల టీకాలు",
    "baby's vaccines": "బిడ్డకు టీకాలు",
    "blood pressure check with blood pressure chart": "బీపీ చార్ట్‌తో బీపీ పరీక్ష",
    "breathing test (spirometry)": "శ్వాస పరీక్ష (స్పైరోమెట్రీ)",
    "check-up 6 weeks after delivery": "ప్రసవం తర్వాత 6 వారాలకు చెకప్",
    "check-up with hba1c": "HbA1c రిపోర్ట్‌తో చెకప్",
    "check-up with lft (liver tests)": "లివర్ పరీక్షలతో (LFT) చెకప్",
    "check-up with blood pressure chart": "బీపీ చార్ట్‌తో చెకప్",
    "check-up with follow-up x-ray": "కొత్త X-ray తో చెకప్",
    "check-up with lab report on the removed tissue": "తీసివేసిన భాగం యొక్క ల్యాబ్ రిపోర్ట్ (HPE) తో చెకప్",
    "check-up with sugar chart": "షుగర్ చార్ట్‌తో చెకప్",
    "check-up with your reports": "మీ రిపోర్టులతో చెకప్",
    "chest x-ray again": "ఛాతీ X-ray మళ్ళీ",
    "fasting cholesterol test": "ఖాళీ కడుపుతో కొలెస్ట్రాల్ పరీక్ష",
    "follow-up x-ray and check-up": "కొత్త X-ray మరియు చెకప్",
    "hba1c and check-up": "HbA1c పరీక్ష మరియు చెకప్",
    "hba1c and check-up with kidney blood test (creatinine)": "HbA1c పరీక్ష మరియు కిడ్నీ రక్త పరీక్ష (క్రియాటినిన్) తో చెకప్",
    "heart scan (2d echo) again and check-up": "గుండె అల్ట్రాసౌండ్ (2D Echo) మళ్ళీ మరియు చెకప్",
    "blood test to check how thin the blood is (inr)": "రక్తం ఎంత పలుచగా ఉందో తెలుసుకునే పరీక్ష (INR)",
    "kidney blood test (creatinine) and blood salts (sodium, potassium)": "కిడ్నీ రక్త పరీక్ష (క్రియాటినిన్) మరియు రక్తంలో లవణాల (సోడియం, పొటాషియం) పరీక్ష",
    "lft (liver tests) and check-up": "లివర్ పరీక్షలు (LFT) మరియు చెకప్",
    "phlegm test at the end of the first phase of tb treatment": "TB చికిత్స మొదటి దశ చివరిలో కఫం పరీక్ష",
    "physiotherapy": "ఫిజియోథెరపీ (వ్యాయామంతో చికిత్స)",
    "rft (kidney tests) and blood salts (sodium, potassium)": "కిడ్నీ పరీక్షలు (RFT) మరియు రక్తంలో లవణాల (సోడియం, పొటాషియం) పరీక్ష",
    "removal of skin clips (staples) and wound check": "చర్మంపై క్లిప్‌లు (స్టేపుల్స్) తీయడం మరియు గాయం పరీక్ష",
    "removal of stitches": "కుట్లు తీయడం",
    "wound check": "గాయం పరీక్ష",
}
TESTS = {
    "hpe": "తీసివేసిన భాగం యొక్క ల్యాబ్ పరీక్ష (HPE)",
    "cbc": "పూర్తి రక్త పరీక్ష (CBC)",
    "ecg": "గుండె పరీక్ష (ECG)",
    "fbs": "ఖాళీ కడుపుతో షుగర్ పరీక్ష (FBS)",
    "hb": "Hb (హీమోగ్లోబిన్)",
    "inr": "రక్తం పలుచదనం పరీక్ష (INR)",
    "ppbs": "భోజనం తర్వాత షుగర్ పరీక్ష (PPBS)",
    "s. creatinine": "కిడ్నీ రక్త పరీక్ష (క్రియాటినిన్)",
    "s. electrolytes": "రక్తంలో లవణాల పరీక్ష (ఎలక్ట్రోలైట్స్)",
    "urine routine": "మూత్ర పరీక్ష",
    "weight chart": "బరువు చార్ట్",
    "x-ray": "X-ray",
}
REPORTS = "రిపోర్ట్"  # after the test name: "{test} రిపోర్ట్"

# ----------------------------------------------------------------------------------------------- advice
_ADVICE = {
    # activity
    "Breathe out slowly through lips pressed together and walk every day as much as you are comfortable with": "పెదవులను దగ్గరగా ముడిచి నెమ్మదిగా శ్వాస వదలండి, మరియు మీకు వీలైనంత వరకు ప్రతిరోజూ నడవండి",
    "Do not drive for 1 week": "1 వారం పాటు వాహనం నడపవద్దు",
    "Do not lift more than 5 kg for 4 weeks": "4 వారాల పాటు 5 kg కంటే ఎక్కువ బరువు ఎత్తవద్దు",
    "Do not lift more than 5 kg for 6 weeks": "6 వారాల పాటు 5 kg కంటే ఎక్కువ బరువు ఎత్తవద్దు",
    "Do not squat or sit cross-legged; use only a western (sitting) toilet": "గొంతుక్కూర్చోవద్దు, బాసీపట్టు వేసుకుని (కాళ్ళు మడిచి) కూర్చోవద్దు; వెస్టర్న్ (కూర్చునే) టాయిలెట్ మాత్రమే వాడండి",
    "Do pelvic floor (Kegel) exercises every day": "ప్రతిరోజూ పెల్విక్ ఫ్లోర్ (కీగల్) వ్యాయామాలు చేయండి",
    "Do the knee bending and thigh muscle exercises the physiotherapist showed you, 3-4 times a day": "ఫిజియోథెరపిస్ట్ చూపించిన మోకాలు వంచే మరియు తొడ కండరాల వ్యాయామాలను రోజుకు 3-4 సార్లు చేయండి",
    "Do the knee bending and thigh muscle exercises the physiotherapist showed you, 3-4 times/day": "ఫిజియోథెరపిస్ట్ చూపించిన మోకాలు వంచే మరియు తొడ కండరాల వ్యాయామాలను రోజుకు 3-4 సార్లు చేయండి",
    "For the first 2 weeks, walk on flat ground for 10-15 minutes twice a day; do not climb many stairs": "మొదటి 2 వారాలు, చదునైన నేలపై రోజుకు రెండుసార్లు 10-15 నిమిషాలు నడవండి; ఎక్కువ మెట్లు ఎక్కవద్దు",
    "Hold a pillow against the wound when you cough or sneeze; do not strain": "దగ్గినప్పుడు లేదా తుమ్మినప్పుడు గాయంపై దిండును అదిమి పట్టుకోండి; ఒత్తిడి పెట్టవద్దు (ముక్కవద్దు)",
    "Keep away from dust, smoke and cold air (they can start an asthma attack)": "దుమ్ము, పొగ మరియు చల్లని గాలికి దూరంగా ఉండండి (వీటి వల్ల ఆస్తమా దాడి రావచ్చు)",
    "Keep away from smoke of a wood or cow-dung stove (chulha) and dust": "కట్టెల పొయ్యి లేదా పిడకల పొయ్యి పొగకు మరియు దుమ్ముకు దూరంగా ఉండండి",
    "Keep the hand raised higher than your heart and move your fingers often": "చేతిని గుండె కంటే పైకి ఎత్తి ఉంచండి మరియు వేళ్ళను తరచుగా కదిలించండి",
    "Keep the hand raised higher than your heart; move your fingers often": "చేతిని గుండె కంటే పైకి ఎత్తి ఉంచండి; వేళ్ళను తరచుగా కదిలించండి",
    "Put no weight at all on the operated leg; use a walker or crutches": "ఆపరేషన్ చేసిన కాలిపై అస్సలు బరువు పెట్టవద్దు; వాకర్ లేదా ఊతకర్రల (క్రచెస్) సహాయం తీసుకోండి",
    "Rest with the leg raised on pillows and move your toes often": "విశ్రాంతి తీసుకునేటప్పుడు కాలిని దిండ్లపై ఎత్తుగా పెట్టండి మరియు కాలి వేళ్ళను తరచుగా కదిలించండి",
    "Rest with the leg raised on pillows; move your toes often": "విశ్రాంతి తీసుకునేటప్పుడు కాలిని దిండ్లపై ఎత్తుగా పెట్టండి; కాలి వేళ్ళను తరచుగా కదిలించండి",
    "Slowly walk a little more each day as much as you are comfortable with": "మీకు వీలైనంత వరకు ప్రతిరోజూ కొంచెం కొంచెం ఎక్కువగా నడవండి",
    "Take 10 deep breaths every hour while you are awake": "మెలకువగా ఉన్నప్పుడు ప్రతి గంటకు 10 సార్లు లోతుగా శ్వాస తీసుకోండి",
    "Take enough rest - only light housework for 6 weeks": "తగినంత విశ్రాంతి తీసుకోండి; 6 వారాల పాటు తేలికపాటి ఇంటి పనులు మాత్రమే చేయండి",
    "Take enough rest; light housework only for 6 weeks": "తగినంత విశ్రాంతి తీసుకోండి; 6 వారాల పాటు తేలికపాటి ఇంటి పనులు మాత్రమే చేయండి",
    "Walk around the house many times a day": "రోజులో చాలాసార్లు ఇంట్లో అటు ఇటు నడవండి",
    "Walk with a walker; let only your toes touch the ground on the operated leg": "వాకర్ సహాయంతో నడవండి; ఆపరేషన్ చేసిన కాలి వేళ్ళు మాత్రమే నేలను తాకాలి",
    "Walk with a walker; you can put full weight on the leg as much as you are comfortable with": "వాకర్ సహాయంతో నడవండి; మీకు వీలైనంత వరకు కాలిపై పూర్తి బరువు పెట్టవచ్చు",
    "You may go back to office (desk) work after 2 weeks": "2 వారాల తర్వాత మీరు ఆఫీసు (కూర్చుని చేసే) పనికి మళ్ళీ వెళ్ళవచ్చు",
    # diet
    "Do not drink any alcohol": "మద్యం అస్సలు తాగవద్దు",
    "Drink 2 to 3 litres of fluids a day": "రోజుకు 2 నుండి 3 లీటర్ల నీరు/ద్రవాలు తాగండి",
    "Drink no more than 1.5 litres of fluids a day in total (count water, tea, milk and dal)": "రోజు మొత్తంలో కలిపి 1.5 లీటర్ల కంటే ఎక్కువ నీరు/ద్రవాలు తాగవద్దు (నీరు, టీ, పాలు మరియు పప్పు అన్నీ లెక్కించండి)",
    "Eat small meals often - never miss a meal": "కొంచెం కొంచెంగా తరచుగా తినండి; ఏ పూట భోజనాన్నీ మానవద్దు",
    "Eat small meals often; never miss a meal": "కొంచెం కొంచెంగా తరచుగా తినండి; ఏ పూట భోజనాన్నీ మానవద్దు",
    "Eat your normal food, as much as you are comfortable with": "మీకు వీలైనంత వరకు మీ సాధారణ ఆహారాన్ని తినండి",
    "Food for diabetes: no sugar, sweets, jaggery, honey and fruit juice": "షుగర్ (డయాబెటిస్) ఉన్నవారి ఆహారం: పంచదార, స్వీట్లు, బెల్లం, తేనె మరియు పండ్ల రసాలు తీసుకోవద్దు",
    "Food for diabetes: no sugar, sweets, jaggery, honey, fruit juice": "షుగర్ (డయాబెటిస్) ఉన్నవారి ఆహారం: పంచదార, స్వీట్లు, బెల్లం, తేనె మరియు పండ్ల రసాలు తీసుకోవద్దు",
    "Food that is good for the heart: lots of vegetables, fruit and whole grains; keep away from fried food or too much oil": "గుండెకు మంచి ఆహారం: ఎక్కువగా కూరగాయలు, పండ్లు మరియు ముడి ధాన్యాలు; వేపుళ్ళకు మరియు ఎక్కువ నూనెకు దూరంగా ఉండండి",
    "Food that is good for the heart: lots of vegetables, fruit and whole grains; no fried food or too much oil": "గుండెకు మంచి ఆహారం: ఎక్కువగా కూరగాయలు, పండ్లు మరియు ముడి ధాన్యాలు; వేపుళ్ళు మరియు ఎక్కువ నూనె తీసుకోవద్దు",
    "Food with lots of fibre and plenty to drink so that you do not get constipated": "మలబద్ధకం రాకుండా, పీచు (ఫైబర్) ఎక్కువగా ఉండే ఆహారం తినండి మరియు ఎక్కువగా నీరు/ద్రవాలు తాగండి",
    "Food with lots of fibre with plenty to drink so that you do not get constipated": "మలబద్ధకం రాకుండా, పీచు (ఫైబర్) ఎక్కువగా ఉండే ఆహారం తినండి మరియు ఎక్కువగా నీరు/ద్రవాలు తాగండి",
    "Food with plenty of protein (dal, eggs, milk, paneer) to help healing": "గాయం త్వరగా మానడానికి ప్రోటీన్ ఎక్కువగా ఉండే ఆహారం (పప్పు, గుడ్లు, పాలు, పనీర్) తినండి",
    "Food with plenty of protein (dal, eggs, milk, soya)": "ప్రోటీన్ ఎక్కువగా ఉండే ఆహారం (పప్పు, గుడ్లు, పాలు, సోయా) తినండి",
    "Food with plenty of protein - dal, eggs, milk, paneer - to help healing": "గాయం త్వరగా మానడానికి ప్రోటీన్ ఎక్కువగా ఉండే ఆహారం (పప్పు, గుడ్లు, పాలు, పనీర్) తినండి",
    "Food with plenty of protein - dal, eggs, milk, soya": "ప్రోటీన్ ఎక్కువగా ఉండే ఆహారం (పప్పు, గుడ్లు, పాలు, సోయా) తినండి",
    "Healthy food and extra meal daily; GLV (green leafy vegetables), milk, dal; plenty to drink": "పోషకాహారం తినండి మరియు రోజూ ఒక పూట అదనంగా తినండి: ఆకుకూరలు, పాలు, పప్పు; ఎక్కువగా నీరు/ద్రవాలు తాగండి",
    "Healthy food with 1 extra meal every day - green leafy vegetables, milk, dal; plenty to drink": "పోషకాహారం తినండి మరియు రోజూ 1 పూట అదనంగా తినండి: ఆకుకూరలు, పాలు, పప్పు; ఎక్కువగా నీరు/ద్రవాలు తాగండి",
    "Less than 5 g of salt a day - no pickle, papad, namkeen": "రోజుకు 5 g కంటే తక్కువ ఉప్పు; ఊరగాయ, అప్పడాలు మరియు కారప్పూస/నమ్కీన్ తినవద్దు",
    "Less than 5 g of salt a day; keep away from pickle, papad or namkeen": "రోజుకు 5 g కంటే తక్కువ ఉప్పు; ఊరగాయ, అప్పడాలు మరియు కారప్పూస/నమ్కీన్‌కు దూరంగా ఉండండి",
    "Low-fat food - no fried or oily food, ghee, red meat": "తక్కువ కొవ్వు ఉన్న ఆహారం: వేపుళ్ళు లేదా నూనె ఎక్కువగా ఉన్న ఆహారం, నెయ్యి మరియు రెడ్ మీట్ (మేక/గొర్రె మాంసం) తినవద్దు",
    "Low-fat food; keep away from fried or oily food, ghee, red meat": "తక్కువ కొవ్వు ఉన్న ఆహారం; వేపుళ్ళకు, నూనె ఎక్కువగా ఉన్న ఆహారానికి, నెయ్యికి మరియు రెడ్ మీట్‌కు (మేక/గొర్రె మాంసం) దూరంగా ఉండండి",
    "No sugar or sweets; keep your weight healthy": "పంచదార లేదా స్వీట్లు తీసుకోవద్దు; మీ బరువును సరిగ్గా ఉంచుకోండి",
    "Soft food that is easy to digest for 1 week, then your normal food": "1 వారం పాటు మెత్తగా, సులభంగా జీర్ణమయ్యే ఆహారం తినండి, తర్వాత మీ సాధారణ ఆహారం",
    # other advice
    "Always keep sugar or glucose with you": "ఎల్లప్పుడూ మీ దగ్గర పంచదార లేదా గ్లూకోజ్ ఉంచుకోండి",
    "Change the injection spot each time (belly or thigh); keep insulin in the fridge, not in the freezer": "ప్రతిసారీ ఇంజెక్షన్ చేసే చోటు మార్చండి (కడుపు లేదా తొడ); ఇన్సులిన్‌ను ఫ్రిడ్జ్‌లో ఉంచండి, ఫ్రీజర్‌లో కాదు",
    "Check your blood pressure at home twice a day and write it in a chart": "ఇంట్లో రోజుకు రెండుసార్లు బీపీ చూసుకుని, చార్ట్‌లో రాయండి",
    "Check your blood sugar 4 times a day (before meals and at bedtime) and write it in a chart": "రోజుకు 4 సార్లు (భోజనానికి ముందు మరియు పడుకునే ముందు) బ్లడ్ షుగర్ చూసుకుని, చార్ట్‌లో రాయండి",
    "Check your own blood sugar four times a day (before meals and at bedtime) and write it in a sugar chart": "రోజుకు నాలుగుసార్లు (భోజనానికి ముందు మరియు పడుకునే ముందు) మీరే బ్లడ్ షుగర్ చూసుకుని, షుగర్ చార్ట్‌లో రాయండి",
    "Check your sugar at home twice a week, before eating and after a meal, and write it down": "వారానికి రెండుసార్లు ఇంట్లో షుగర్ చూసుకోండి, తినడానికి ముందు మరియు భోజనం తర్వాత, మరియు రాసి పెట్టుకోండి",
    "Cover your mouth when you cough, spit phlegm into a closed container, and keep the room airy": "దగ్గేటప్పుడు నోటిని కప్పుకోండి, కఫాన్ని మూత ఉన్న డబ్బాలో ఉమ్మండి, మరియు గదిలో గాలి బాగా వచ్చేలా ఉంచండి",
    "Do not buy painkillers from the chemist unless a doctor tells you to": "డాక్టర్ చెప్పకుండా మందుల షాపులో నొప్పి మందులు కొనవద్దు",
    "Do not change the blood thinner dose yourself; tell your doctor before you start any new medicine": "రక్తం పలుచబడే మందు మోతాదును మీరే మార్చవద్దు; ఏ కొత్త మందు మొదలుపెట్టే ముందైనా మీ డాక్టర్‌కు చెప్పండి",
    "Do not smoke or use tobacco in any form": "ధూమపానం చేయవద్దు మరియు ఏ రూపంలోనూ పొగాకు వాడవద్దు",
    "Do not stop your blood thinners on your own, even for dental work or small procedures, without asking the heart doctor": "గుండె డాక్టర్‌ను అడగకుండా, దంత చికిత్స లేదా చిన్న ఆపరేషన్ల కోసం కూడా, రక్తం పలుచబడే మందులను మీ అంతట మీరు ఆపవద్దు",
    "Feed the baby only breast milk for 6 months": "6 నెలల పాటు బిడ్డకు తల్లి పాలు మాత్రమే ఇవ్వండి, వేరే ఏమీ ఇవ్వద్దు",
    "Get the baby's vaccines on the dates in the vaccine card": "టీకాల కార్డులో రాసిన తేదీలలో బిడ్డకు టీకాలు వేయించండి",
    "Get the flu vaccine and the pneumonia vaccine": "ఫ్లూ టీకా మరియు న్యుమోనియా టీకా వేయించుకోండి",
    "If you get chest pain: sit down and put 1 tablet under your tongue; you may repeat it every 5 minutes, but not more than 3 tablets": "ఛాతీ నొప్పి వస్తే: కూర్చుని, 1 మాత్రను నాలుక కింద పెట్టుకోండి; ప్రతి 5 నిమిషాలకు మళ్ళీ వేసుకోవచ్చు, కానీ 3 మాత్రల కంటే ఎక్కువ వద్దు",
    "Look at your feet every day, always wear footwear and never walk barefoot": "ప్రతిరోజూ మీ పాదాలను చూసుకోండి, ఎల్లప్పుడూ చెప్పులు/షూలు వేసుకోండి మరియు ఎప్పుడూ చెప్పులు లేకుండా నడవవద్దు",
    "People living with you should get checked for TB at the nearest health centre": "మీతో కలిసి ఉండేవారు దగ్గరలోని ఆరోగ్య కేంద్రంలో TB పరీక్ష చేయించుకోవాలి",
    "Put an ice pack (cold pack) on the knee for 15-20 minutes, three or four times a day": "రోజుకు మూడు లేదా నాలుగుసార్లు, మోకాలిపై 15-20 నిమిషాల పాటు ఐస్ ప్యాక్ (చల్లని ప్యాక్) పెట్టండి",
    "Put an ice pack on the knee for 15-20 minutes, 3-4 times a day": "రోజుకు 3-4 సార్లు, మోకాలిపై 15-20 నిమిషాల పాటు ఐస్ ప్యాక్ పెట్టండి",
    "Steroid medicine can raise sugar: check your blood sugar every day during this course": "స్టెరాయిడ్ మందు వల్ల షుగర్ పెరగవచ్చు: ఈ కోర్సు జరుగుతున్నంత కాలం ప్రతిరోజూ బ్లడ్ షుగర్ చూసుకోండి",
    "TB medicines make birth-control pills work less well; use a condom or copper-T instead": "TB మందుల వల్ల గర్భనిరోధక మాత్రలు సరిగ్గా పనిచేయవు; వాటికి బదులు కండోమ్ లేదా కాపర్-టి వాడండి",
    "Take the TB medicines every day without missing a dose, and finish the full course": "TB మందులను ఒక్క మోతాదు కూడా మానకుండా ప్రతిరోజూ వేసుకోండి, మరియు పూర్తి కోర్సు పూర్తి చేయండి",
    "Talk about family planning at your check-up after delivery; wait at least 2 years before the next baby": "ప్రసవం తర్వాత చెకప్‌లో కుటుంబ నియంత్రణ గురించి మాట్లాడండి; తదుపరి బిడ్డకు ముందు కనీసం 2 సంవత్సరాల తేడా ఉంచండి",
    "To prevent falls: keep a night light on, remove loose mats, and walk with support": "కింద పడకుండా ఉండటానికి: రాత్రి చిన్న లైట్ వెలిగించి ఉంచండి, జారే చాపలను తీసేయండి, మరియు ఆసరాతో నడవండి",
    "Urine may turn orange-red because of the TB medicine; this is harmless": "TB మందు వల్ల మూత్రం నారింజ-ఎరుపు రంగులోకి మారవచ్చు; దీని వల్ల ఏ హానీ లేదు",
    "Use the inhaler with the spacer, the way you were shown": "మీకు చూపించిన విధంగానే, ఇన్‌హేలర్‌ను స్పేసర్‌తో కలిపి వాడండి",
    "Weigh yourself every morning and write it down": "ప్రతిరోజూ ఉదయం మీ బరువు చూసుకుని, రాసి పెట్టుకోండి",
    "When you are ill, never stop insulin; check your sugar every 4 hours and call the hospital": "అనారోగ్యంగా ఉన్నప్పుడు కూడా ఇన్సులిన్‌ను ఎప్పుడూ ఆపవద్దు; ప్రతి 4 గంటలకు షుగర్ చూసుకుని, ఆసుపత్రికి ఫోన్ చేయండి",
    # warning signs
    "A painful, red, hard lump in the breast with fever": "రొమ్ములో నొప్పిగా, ఎర్రగా, గట్టిగా ఉండే గడ్డ మరియు దానితో పాటు జ్వరం",
    "Baby not feeding well, unusually sleepy, has fever, or skin turning yellow": "బిడ్డ సరిగ్గా పాలు తాగకపోవడం, మామూలు కంటే ఎక్కువగా మత్తుగా నిద్రపోవడం, జ్వరం రావడం, లేదా చర్మం పసుపు రంగులోకి మారడం",
    "Baby: not feeding well, unusually sleepy, fever, skin turning yellow": "బిడ్డ: సరిగ్గా పాలు తాగకపోవడం, మామూలు కంటే ఎక్కువగా మత్తుగా నిద్రపోవడం, జ్వరం, చర్మం పసుపు రంగులోకి మారడం",
    "Bad-smelling discharge from the vagina": "యోని నుండి దుర్వాసనతో కూడిన స్రావం రావడం",
    "Belly pain that is severe or getting worse": "కడుపులో తీవ్రమైన నొప్పి, లేదా నొప్పి పెరుగుతూ ఉండటం",
    "Belly swelling up, not passing stool or gas": "కడుపు ఉబ్బడం, మలం లేదా గ్యాస్ బయటకు రాకపోవడం",
    "Bleeding from anywhere (gums, urine, black or red stool, blood in vomit)": "శరీరంలో ఎక్కడి నుండైనా రక్తం రావడం (చిగుళ్లు, మూత్రం, నలుపు లేదా ఎరుపు రంగు మలం, వాంతిలో రక్తం)",
    "Bleeding from anywhere: gums, urine, black or red stool, blood in vomit": "శరీరంలో ఎక్కడి నుండైనా రక్తం రావడం: చిగుళ్లు, మూత్రం, నలుపు లేదా ఎరుపు రంగు మలం, వాంతిలో రక్తం",
    "Bleeding from the wound or dressing getting soaked": "గాయం నుండి రక్తం రావడం లేదా కట్టు (డ్రెస్సింగ్) తడిసిపోవడం",
    "Bleeding from wound, dressing getting soaked": "గాయం నుండి రక్తం రావడం, కట్టు (డ్రెస్సింగ్) తడిసిపోవడం",
    "Blood in your cough": "దగ్గులో రక్తం పడటం",
    "Blood pressure of 150/100 or more when checked at home": "ఇంట్లో చూసినప్పుడు బీపీ 150/100 లేదా అంతకంటే ఎక్కువ ఉండటం",
    "Blood sugar higher than 300 mg/dl two times": "రెండుసార్లు పరీక్షించినప్పుడు బ్లడ్ షుగర్ 300 mg/dl కంటే ఎక్కువగా ఉండటం",
    "Blurred eyesight or trouble telling colours apart": "చూపు మసకబారడం లేదా రంగులను గుర్తించడంలో ఇబ్బంది",
    "Blurred eyesight, trouble telling colours apart": "చూపు మసకబారడం, రంగులను గుర్తించడంలో ఇబ్బంది",
    "Burning or pain while passing urine": "మూత్రం పోసేటప్పుడు మంట లేదా నొప్పి",
    "Chest pain that has not gone after 3 tablets under the tongue, taken 5 minutes apart": "5 నిమిషాల తేడాతో నాలుక కింద 3 మాత్రలు పెట్టుకున్నా ఛాతీ నొప్పి తగ్గకపోవడం",
    "Chest pain, chest heaviness or sweating": "ఛాతీ నొప్పి, ఛాతీలో బరువుగా అనిపించడం లేదా చెమటలు పట్టడం",
    "Dizziness, fainting or passing out": "తల తిరగడం, కళ్ళు తిరిగి పడిపోవడం లేదా స్పృహ కోల్పోవడం",
    "Dizziness, fainting, passing out": "తల తిరగడం, కళ్ళు తిరిగి పడిపోవడం, స్పృహ కోల్పోవడం",
    "Eyes or urine turning yellow (jaundice)": "కళ్ళు లేదా మూత్రం పసుపు రంగులోకి మారడం (కామెర్లు)",
    "Eyes or urine turning yellow, vomiting again and again, or not feeling like eating: stop the TB medicines and come to the hospital at once": "కళ్ళు లేదా మూత్రం పసుపు రంగులోకి మారడం, మళ్ళీ మళ్ళీ వాంతులు, లేదా తినాలనిపించకపోవడం: TB మందులను ఆపి వెంటనే ఆసుపత్రికి రండి",
    "Feeling sad or hopeless most of the time, not able to sleep, or thoughts of hurting yourself or baby": "ఎక్కువ సమయం బాధగా లేదా నిరాశగా ఉండటం, నిద్ర పట్టకపోవడం, లేదా మిమ్మల్ని మీరు లేదా బిడ్డను గాయపరచాలనే ఆలోచనలు రావడం",
    "Feeling sad, hopelessness, not able to sleep, thoughts of hurting yourself or baby": "బాధ, నిరాశ, నిద్ర పట్టకపోవడం, మిమ్మల్ని మీరు లేదా బిడ్డను గాయపరచాలనే ఆలోచనలు రావడం",
    "Fever higher than 100.4 F (38 C)": "100.4 F (38 C) కంటే ఎక్కువ జ్వరం",
    "Fever that comes back, or lasts more than 3 days after going home": "జ్వరం మళ్ళీ రావడం, లేదా ఇంటికి వెళ్ళిన తర్వాత 3 రోజుల కంటే ఎక్కువ ఉండటం",
    "Fits (seizures)": "ఫిట్స్ (మూర్ఛ) రావడం",
    "Heart beating fast or unevenly": "గుండె వేగంగా లేదా క్రమం తప్పి (అస్తవ్యస్తంగా) కొట్టుకోవడం",
    "Heavy bleeding from the vagina (more than 1 pad soaked in an hour) or passing clots": "యోని నుండి ఎక్కువగా రక్తస్రావం (1 గంటలో 1 కంటే ఎక్కువ ప్యాడ్ తడిసిపోవడం) లేదా రక్తం గడ్డలు పడటం",
    "Heavy bleeding from the vagina (more than 1 pad soaked in an hour), passing clots": "యోని నుండి ఎక్కువగా రక్తస్రావం (1 గంటలో 1 కంటే ఎక్కువ ప్యాడ్ తడిసిపోవడం), రక్తం గడ్డలు పడటం",
    "High fever with chills": "వణుకుతో కూడిన తీవ్రమైన జ్వరం",
    "High fever with shivering": "వణుకుతో కూడిన తీవ్రమైన జ్వరం",
    "Lips or fingertips turning blue, too much sleepiness or confusion": "పెదవులు లేదా వేలికొనలు నీలంగా మారడం, మరీ ఎక్కువ నిద్ర రావడం లేదా గందరగోళంగా ఉండటం",
    "More and more swelling of the feet or legs": "పాదాలు లేదా కాళ్ళ వాపు పెరుగుతూ ఉండటం",
    "More phlegm, or phlegm turning yellow or green": "కఫం ఎక్కువ కావడం, లేదా కఫం పసుపు లేదా ఆకుపచ్చ రంగులోకి మారడం",
    "Not able to pass urine": "మూత్రం పోయలేకపోవడం",
    "Numbness, tingling, blue colour or severe swelling of the operated hand": "ఆపరేషన్ చేసిన చేతిలో తిమ్మిరి, జలదరింపు, నీలం రంగు లేదా ఎక్కువ వాపు",
    "Numbness, tingling, blue colour or severe swelling of the operated leg": "ఆపరేషన్ చేసిన కాలిలో తిమ్మిరి, జలదరింపు, నీలం రంగు లేదా ఎక్కువ వాపు",
    "Operated hand: numbness, tingling, blue colour, severe swelling": "ఆపరేషన్ చేసిన చేయి: తిమ్మిరి, జలదరింపు, నీలం రంగు, ఎక్కువ వాపు",
    "Operated leg: numbness, tingling, blue colour, severe swelling": "ఆపరేషన్ చేసిన కాలు: తిమ్మిరి, జలదరింపు, నీలం రంగు, ఎక్కువ వాపు",
    "Pain in the calf or a swollen leg (could be a blood clot in a leg vein)": "పిక్కలో నొప్పి లేదా కాలు వాపు (కాలి రక్తనాళంలో రక్తం గడ్డకట్టడం కావచ్చు)",
    "Passing much less urine than usual": "మామూలు కంటే చాలా తక్కువగా మూత్రం రావడం",
    "Rash or itching all over the skin": "శరీరమంతా చర్మంపై దద్దుర్లు లేదా దురద",
    "Redness, swelling, pus or fluid coming out from the wound": "గాయం ఎర్రబడటం, వాపు రావడం, లేదా గాయం నుండి చీము లేదా నీరు కారడం",
    "Severe headache, blurred eyesight or pain in the upper belly": "తీవ్రమైన తలనొప్పి, చూపు మసకబారడం లేదా కడుపు పై భాగంలో నొప్పి",
    "Severe headache, blurred eyesight, pain in the upper belly": "తీవ్రమైన తలనొప్పి, చూపు మసకబారడం, కడుపు పై భాగంలో నొప్పి",
    "Shortness of breath even when resting or lying flat": "విశ్రాంతిగా ఉన్నప్పుడు లేదా వెల్లకిలా పడుకున్నప్పుడు కూడా ఊపిరి ఆడకపోవడం",
    "Shortness of breath or trouble breathing": "ఊపిరి ఆడకపోవడం లేదా శ్వాస తీసుకోవడంలో ఇబ్బంది",
    "Shortness of breath, trouble breathing": "ఊపిరి ఆడకపోవడం, శ్వాస తీసుకోవడంలో ఇబ్బంది",
    "Signs of low sugar (sweating, shaking, confusion): take 3 small spoons of sugar or glucose in water at once and tell the hospital; if very sleepy, give nothing to eat or drink - bring to hospital": "షుగర్ తగ్గిన లక్షణాలు (చెమటలు పట్టడం, వణుకు, గందరగోళం): వెంటనే నీటిలో 3 చిన్న చెంచాల పంచదార లేదా గ్లూకోజ్ కలుపుకుని తాగండి మరియు ఆసుపత్రికి తెలియజేయండి; "
    "ఒకవేళ మరీ నిద్రగా ఉంటే తినడానికి లేదా తాగడానికి ఏమీ ఇవ్వకుండా నేరుగా ఆసుపత్రికి తీసుకురండి",
    "So short of breath that you cannot finish a sentence": "ఒక వాక్యం కూడా పూర్తిగా మాట్లాడలేనంత ఆయాసం",
    "Sudden weakness in the face, arm or leg, or unclear speech": "ముఖం, చేయి లేదా కాలులో అకస్మాత్తుగా బలహీనత, లేదా మాట స్పష్టంగా రాకపోవడం",
    "Sudden weakness in the face, arm, leg or unclear speech": "ముఖం, చేయి, కాలులో అకస్మాత్తుగా బలహీనత లేదా మాట స్పష్టంగా రాకపోవడం",
    "Swelling or bad pain in the scrotum (testicle bag)": "వృషణాల సంచిలో వాపు లేదా తీవ్రమైన నొప్పి",
    "Vomiting that does not stop or not able to eat or drink": "వాంతులు ఆగకపోవడం లేదా ఏమీ తినలేకపోవడం, తాగలేకపోవడం",
    "Vomiting that does not stop, not able to eat or drink": "వాంతులు ఆగకపోవడం, ఏమీ తినలేకపోవడం, తాగలేకపోవడం",
    "Vomiting, belly pain, breathing fast or too much sleepiness": "వాంతులు, కడుపు నొప్పి, వేగంగా శ్వాస తీసుకోవడం లేదా మరీ ఎక్కువ నిద్ర రావడం",
    "Vomiting, belly pain, breathing fast, too much sleepiness": "వాంతులు, కడుపు నొప్పి, వేగంగా శ్వాస తీసుకోవడం, మరీ ఎక్కువ నిద్ర రావడం",
    "Weight going up by more than 2 kg in 3 days": "3 రోజుల్లో బరువు 2 kg కంటే ఎక్కువ పెరగడం",
    "Wheezing or shortness of breath not getting better with the reliever inhaler": "ఉపశమనం ఇచ్చే ఇన్‌హేలర్ వాడినా పిల్లికూతలు (విజిల్ లాంటి శబ్దం) లేదా ఆయాసం తగ్గకపోవడం",
    "Wheezing, shortness of breath not getting better with the reliever inhaler": "ఉపశమనం ఇచ్చే ఇన్‌హేలర్ వాడినా పిల్లికూతలు, ఆయాసం తగ్గకపోవడం",
    "Wound redness, swelling, pus or fluid coming out": "గాయం ఎర్రబడటం, వాపు రావడం, చీము లేదా నీరు కారడం",
    # wound care
    "After using the toilet, wash the private area with clean water, change the pad every 4-6 hours": "టాయిలెట్ వాడిన తర్వాత, మర్మాంగాలను శుభ్రమైన నీటితో కడగండి, ప్రతి 4-6 గంటలకు ప్యాడ్ మార్చండి",
    "After using the toilet, wash the private area with clean water; change the pad every 4-6 hours": "టాయిలెట్ వాడిన తర్వాత, మర్మాంగాలను శుభ్రమైన నీటితో కడగండి; ప్రతి 4-6 గంటలకు ప్యాడ్ మార్చండి",
    "Do not open the dressing; it will be changed at your check-up": "కట్టు (డ్రెస్సింగ్) విప్పవద్దు; చెకప్‌లో దాన్ని మారుస్తారు",
    "Do not put oil, turmeric (haldi) or powder on the wound": "గాయంపై నూనె, పసుపు లేదా పౌడర్ వేయవద్దు",
    "Keep the plaster dry and do not push anything under it": "ప్లాస్టర్‌ను పొడిగా ఉంచండి మరియు దాని లోపల ఏమీ దూర్చవద్దు",
    "Keep the wound clean and dry": "గాయాన్ని శుభ్రంగా, పొడిగా ఉంచండి",
    "Sit in a tub of warm water twice a day for 1 week": "1 వారం పాటు రోజుకు రెండుసార్లు గోరువెచ్చని నీటి తొట్టిలో కూర్చోండి",
    "You may bathe after 48 hours - gently dry the wound by patting with a clean cloth": "48 గంటల తర్వాత స్నానం చేయవచ్చు; శుభ్రమైన గుడ్డతో గాయాన్ని నెమ్మదిగా అద్ది ఆరబెట్టండి",
    "You may bathe after 48 hours; gently dry the wound by patting with a clean cloth": "48 గంటల తర్వాత స్నానం చేయవచ్చు; శుభ్రమైన గుడ్డతో గాయాన్ని నెమ్మదిగా అద్ది ఆరబెట్టండి",
}
ADVICE_TE = {key(k): v for k, v in _ADVICE.items()}

# ----------------------------------------------------------------------------------------------- diagnosis
SIDE = {"right": "కుడి", "left": "ఎడమ"}
WALL = {"anterior": "ముందు", "inferior": "కింది", "lateral": "పక్క"}
LOBE = {"lower": "కింది", "middle": "మధ్య", "upper": "పై"}
DATE = r"(\d{4}-\d{2}-\d{2})"  # dates are converted to ISO before the rules run


def _side(m: re.Match, g: int = 1) -> str:
    return SIDE[m.group(g).lower()]


# the same patterns, in the same order, as phrases_hi.DIAG_RULES (a test checks it)
DIAG_RULES: list[tuple[str, object]] = [
    (r"Hypothyroidism", "థైరాయిడ్ లోపం (హైపోథైరాయిడిజం)"),
    (r"\s*\(on treatment\)", " (చికిత్స జరుగుతోంది)"),
    (
        r"Acute decompensated heart failure \(HFrEF, (?:LV)?EF (\d+)%\)",
        r"గుండె బలహీనత (హార్ట్ ఫెయిల్యూర్) అకస్మాత్తుగా పెరగడం, గుండె తక్కువగా పంప్ చేస్తోంది (పంపింగ్ \1%)",
    ),
    (
        r"COPD with acute exacerbation|Acute exacerbation of COPD",
        "COPD (ఊపిరితిత్తుల దీర్ఘకాలిక వ్యాధి) అకస్మాత్తుగా పెరగడం",
    ),
    (r"Systemic hypertension", "హై బీపీ (అధిక రక్తపోటు)"),
    (r"Dyslipidaemia", "రక్తంలో కొవ్వు (కొలెస్ట్రాల్) ఎక్కువగా ఉండటం"),
    (r"Type (\d) diabetes mellitus", r"టైప్ \1 డయాబెటిస్ (షుగర్)"),
    (r"\s*-\s*uncontrolled", " - అదుపులో లేదు"),
    (
        r"\s*-\s*secondary OHA failure, initiated on insulin",
        " - షుగర్ మాత్రలు ఇక పనిచేయడం లేదు, అందుకే ఇన్సులిన్ మొదలుపెట్టారు",
    ),
    (r"\s*\(ketosis-prone\)", " (రక్తంలో కీటోన్లు/యాసిడ్ తయారయ్యే ప్రమాదం)"),
    (
        r"Diabetic ketoacidosis \(moderate\)\s*-\s*resolved",
        "షుగర్ బాగా పెరిగి రక్తంలో యాసిడ్ తయారవడం (DKA, మధ్యస్థం) - ఇప్పుడు తగ్గింది",
    ),
    (
        r"Acute decompensated heart failure \(HFrEF\)",
        "గుండె బలహీనత (హార్ట్ ఫెయిల్యూర్) అకస్మాత్తుగా పెరగడం, గుండె తక్కువగా పంప్ చేస్తోంది",
    ),
    (
        r"Ischaemic cardiomyopathy, LVEF (\d+)%",
        r"గుండె రక్తనాళాల వ్యాధి వల్ల గుండె కండరం బలహీనపడటం; గుండె పంపింగ్ \1%",
    ),
    (r"Dilated cardiomyopathy, LVEF (\d+)%", r"గుండె వ్యాకోచించి బలహీనపడటం; గుండె పంపింగ్ \1%"),
    (r"Acute coronary syndrome\s*-\s*NSTEMI", "గుండెపోటు (NSTEMI, రక్త పరీక్ష మరియు ECG ద్వారా తెలిసింది)"),
    (
        r"Acute coronary syndrome\s*-\s*(Anterior|Inferior|Lateral) wall STEMI",
        lambda m: f"పెద్ద గుండెపోటు (గుండె {WALL[m.group(1).lower()]} గోడ)",
    ),
    (
        r"CAD\s*-\s*SVD; s/p (primary )?PCI with (\d+) DES to (LAD|RCA|LCx)",
        lambda m: (
            f"గుండెలోని ఒక రక్తనాళంలో అడ్డంకి; {'వెంటనే ' if m.group(1) else ''}యాంజియోప్లాస్టీ ద్వారా "
            f"{m.group(2)} స్టెంట్ వేశారు ({m.group(3)} రక్తనాళంలో)"
        ),
    ),
    (
        r"Atrial fibrillation with fast ventricular rate \(non-valvular\)",
        "గుండె వేగంగా, క్రమం తప్పి కొట్టుకోవడం (ఏట్రియల్ ఫిబ్రిలేషన్), వాల్వ్ వ్యాధి లేకుండా",
    ),
    (
        r"Atrial fibrillation with fast ventricular rate",
        "గుండె వేగంగా, క్రమం తప్పి కొట్టుకోవడం (ఏట్రియల్ ఫిబ్రిలేషన్)",
    ),
    (
        r"Rheumatic heart disease\s*-\s*moderate mitral stenosis",
        "రుమాటిక్ జ్వరం వల్ల గుండె వాల్వ్ వ్యాధి - మైట్రల్ వాల్వ్ మధ్యస్థంగా ఇరుకుగా మారింది",
    ),
    (r"Symptomatic cholelithiasis", "పిత్తాశయంలో రాళ్ళు, వాటి వల్ల ఇబ్బంది ఉంది"),
    (
        r"s/p Laparoscopic cholecystectomy \(" + DATE + r"\)",
        r"దుర్బిణి (ల్యాప్రోస్కోపీ) ద్వారా పిత్తాశయాన్ని తీసివేశారు (\1)",
    ),
    (r"Acute appendicitis with localised perforation", "అపెండిక్స్ వాపు, దానిలో చిన్న రంధ్రం"),
    (r"Acute appendicitis", "అపెండిక్స్ అకస్మాత్తుగా వాచడం (అపెండిసైటిస్)"),
    (r"s/p Laparoscopic appendicectomy \(" + DATE + r"\)", r"దుర్బిణి ద్వారా అపెండిక్స్ తీసివేశారు (\1)"),
    (r"s/p Open appendicectomy \(" + DATE + r"\)", r"కోత పెట్టి అపెండిక్స్ తీసివేశారు (\1)"),
    (
        r"(Left|Right) inguinal hernia \((direct|indirect), reducible\)",
        lambda m: (
            f"{_side(m)} వైపు గజ్జల దగ్గర హెర్నియా "
            f"({'డైరెక్ట్' if m.group(2).lower() == 'direct' else 'ఇన్‌డైరెక్ట్'}, లోపలికి నొక్కితే వెళ్ళిపోయేది)"
        ),
    ),
    (
        r"s/p Lichtenstein tension-free mesh hernioplasty \(" + DATE + r"\)",
        r"మెష్ (జాలీ) పెట్టి హెర్నియా ఆపరేషన్ (\1)",
    ),
    (
        r"s/p Laparoscopic TEP mesh repair \(" + DATE + r"\)",
        r"దుర్బిణి ద్వారా మెష్ (జాలీ) పెట్టి హెర్నియా ఆపరేషన్ (\1)",
    ),
    (
        r"Acute exacerbation of COPD \(infective\)",
        "COPD (ఊపిరితిత్తుల దీర్ఘకాలిక వ్యాధి) ఇన్ఫెక్షన్ వల్ల అకస్మాత్తుగా పెరగడం",
    ),
    (r"Acute severe asthma \(exacerbation of bronchial asthma\)", "తీవ్రమైన ఆస్తమా (ఉబ్బసం) దాడి"),
    (
        r"Pulmonary tuberculosis\s*-\s*new, microbiologically confirmed \(drug-sensitive\)",
        "ఊపిరితిత్తుల TB - కొత్తది, పరీక్షలో నిర్ధారణ అయింది; సాధారణ TB మందులతో తగ్గేది",
    ),
    (
        r"Community-acquired pneumonia \(right middle lobe\)",
        "న్యుమోనియా (ఊపిరితిత్తుల ఇన్ఫెక్షన్), కుడి ఊపిరితిత్తి మధ్య భాగంలో",
    ),
    (
        r"Community-acquired pneumonia \((left|right) (lower|upper) lobe\)",
        lambda m: f"న్యుమోనియా (ఊపిరితిత్తుల ఇన్ఫెక్షన్), {_side(m)} ఊపిరితిత్తి {LOBE[m.group(2).lower()]} భాగంలో",
    ),
    (r"\s*-\s*CURB-(\d+) score (\d+)", r" - తీవ్రత స్కోర్ (CURB-\1): \2"),
    (r"Acute pyelonephritis \(UTI\)", "కిడ్నీ వరకు చేరిన మూత్ర ఇన్ఫెక్షన్ (పైలోనెఫ్రైటిస్)"),
    (r"BPH", "ప్రోస్టేట్ పెరగడం"),
    (r"Primary open-angle glaucoma", "నీటి కాసులు (గ్లాకోమా)"),
    (r"Cellulitis (left|right) foot", lambda m: f"{_side(m)} పాదం చర్మంలో ఇన్ఫెక్షన్ (సెల్యులైటిస్)"),
    (
        r"Primary osteoarthritis (left|right) knee \(KL grade (\d)\)",
        lambda m: f"{_side(m)} మోకాలు అరిగిపోవడం (ఆస్టియోఆర్థరైటిస్), గ్రేడ్ {m.group(2)}",
    ),
    (r"s/p (Left|Right) TKR \(" + DATE + r"\)", lambda m: f"{_side(m)} మోకాలి కీలు మార్చారు ({m.group(2)})"),
    (
        r"(?:Status post|s/p) (left|right) (?:total knee replacement|TKR) \((?:done on )?" + DATE + r"\)",
        lambda m: f"{_side(m)} మోకాలి కీలు మార్చారు ({m.group(2)})",
    ),
    (
        r"(?:(Severe|Moderate|Mild) )?(?:primary )?osteoarthritis (?:of )?(?:the )?(left|right) knee",
        lambda m: (
            f"{_side(m, 2)} మోకాలు "
            f"{ {'severe': 'తీవ్రంగా ', 'moderate': 'మధ్యస్థంగా ', 'mild': 'కొద్దిగా '}.get((m.group(1) or '').lower(), '') }"
            "అరిగిపోవడం (ఆస్టియోఆర్థరైటిస్)"
        ),
    ),
    (
        r"Intertrochanteric fracture (left|right) femur",
        lambda m: f"{_side(m)} తొడ ఎముక తుంటి దగ్గర విరగడం",
    ),
    (
        r"s/p Closed reduction and PFN fixation \(" + DATE + r"\)",
        r"కోత లేకుండా ఎముకను సరిచేసి, లోపల మేకు (PFN) తో అతికించారు (\1)",
    ),
    (
        r"Closed bimalleolar fracture (left|right) ankle",
        lambda m: f"{_side(m)} చీలమండ రెండు వైపులా ఎముక విరగడం (చర్మంపై గాయం లేదు)",
    ),
    (
        r"Closed fracture distal end (left|right) radius",
        lambda m: f"{_side(m)} మణికట్టు దగ్గర ముంజేయి ఎముక (రేడియస్) విరగడం (చర్మంపై గాయం లేదు)",
    ),
    (
        r"s/p ORIF with plating and malleolar screw \(" + DATE + r"\)",
        r"ఆపరేషన్ చేసి ఎముకను ప్లేట్ మరియు స్క్రూలతో అతికించారు (\1)",
    ),
    (
        r"s/p ORIF with volar locking plate \(" + DATE + r"\)",
        r"ఆపరేషన్ చేసి మణికట్టు ఎముకను ప్లేట్‌తో అతికించారు (\1)",
    ),
    (r"G(\d)P(\d)L(\d)", r"గర్భాలు \1, ప్రసవాలు \2, జీవించి ఉన్న పిల్లలు \3"),
    (
        r"Pre-eclampsia with severe features at (\d+) wks",
        r"తీవ్రమైన ప్రీ-ఎక్లాంప్సియా (గర్భధారణలో బాగా పెరిగిన బీపీ), \1 వారాలప్పుడు",
    ),
    (r"FTNVD with RMLE on " + DATE, r"నెలలు నిండిన తర్వాత సాధారణ ప్రసవం, చిన్న కోత మరియు కుట్లతో (\1 న)"),
    (r"FTNVD on " + DATE, r"నెలలు నిండిన తర్వాత సాధారణ ప్రసవం (\1 న)"),
    (r"Delivered by induced vaginal delivery \(NVD\) on " + DATE, r"నొప్పులు తెప్పించి సాధారణ ప్రసవం జరిగింది (\1 న)"),
    (r"Delivered by NVD on " + DATE, r"సాధారణ ప్రసవం జరిగింది (\1 న)"),
    (
        r"Delivered by (Emergency|elective) LSCS on " + DATE,
        lambda m: (
            f"{'అత్యవసరంగా' if m.group(1).lower() == 'emergency' else 'ముందే నిర్ణయించిన'} "
            f"సిజేరియన్ ఆపరేషన్ (LSCS) ద్వారా ప్రసవం ({m.group(2)} న)"
        ),
    ),
    (
        r"Emergency LSCS for fetal distress on " + DATE,
        r"బిడ్డకు ఇబ్బంది ఉన్నందువల్ల అత్యవసరంగా సిజేరియన్ ఆపరేషన్ (LSCS) (\1 న)",
    ),
    (
        r"Emergency LSCS for non-progress of labour on " + DATE,
        r"ప్రసవం ముందుకు సాగనందువల్ల అత్యవసరంగా సిజేరియన్ ఆపరేషన్ (LSCS) (\1 న)",
    ),
    (
        r"Emergency LSCS for breech presentation in labour on " + DATE,
        r"బిడ్డ అడ్డం (కాళ్ళు కిందికి) ఉన్నందువల్ల అత్యవసరంగా సిజేరియన్ ఆపరేషన్ (LSCS) (\1 న)",
    ),
    (
        r"Emergency LSCS for previous LSCS with scar tenderness on " + DATE,
        r"ఇంతకు ముందు సిజేరియన్ కుట్టు దగ్గర నొప్పి ఉన్నందువల్ల అత్యవసరంగా సిజేరియన్ ఆపరేషన్ (LSCS) (\1 న)",
    ),
    (r"GDM on metformin", "గర్భధారణలో వచ్చిన షుగర్, Metformin వాడుతున్నారు"),
    (r"GDM on insulin", "గర్భధారణలో వచ్చిన షుగర్, ఇన్సులిన్ వాడుతున్నారు"),
]
DIAG_COMPILED = [(re.compile(p, re.I), r) for p, r in DIAG_RULES]

# meaning in brackets after the first use of these words in a visit line
GLOSS_TE = {
    "OPD": "చెకప్ కోసం వచ్చే క్లినిక్",
    "HbA1c": "గత మూడు నెలల సగటు షుగర్",
}

SHORT_WORDS_TITLE = "ఈ షీట్‌లో వాడిన చిన్న పదాల అర్థం"
SHORT_WORDS = {
    "Cap.": "క్యాప్సూల్",
    "E/D": "కంట్లో వేసే చుక్కల మందు",
    "FDC": "ఒక మాత్రలో చాలా మందులు",
    "MDI": "పఫ్ ఇన్‌హేలర్",
    "Oint.": "ఆయింట్‌మెంట్ (పూసే మందు)",
    "Rotacap": "యంత్రం ద్వారా శ్వాసతో పీల్చే క్యాప్సూల్; దీన్ని మింగవద్దు",
    "SR": "రోజంతా నెమ్మదిగా పనిచేసే మందు",
    "Syp.": "సిరప్ (తాగే మందు)",
    "Tab.": "మాత్ర",
    "XL": "రోజంతా నెమ్మదిగా పనిచేసే మందు",
    "cm2": "విస్తీర్ణం కొలత",
    "cumm": "రక్త కణాల లెక్క యూనిట్",
    "deg": "డిగ్రీ (వంచే కోణం)",
    "g/dl": "హీమోగ్లోబిన్ యూనిట్",
    "L/min": "పీక్ ఫ్లో (శ్వాస బలం) యూనిట్",
    "lakh/cumm": "ప్లేట్‌లెట్ లెక్క యూనిట్",
    "IU": "యూనిట్ (మందు పరిమాణం)",
    "mcg": "మైక్రోగ్రామ్ (మందు యొక్క చాలా చిన్న పరిమాణం)",
    "mEq/L": "రక్తంలో లవణాల యూనిట్",
    "mg": "మిల్లీగ్రామ్ (మందు పరిమాణం)",
    "mg/dl": "బ్లడ్ షుగర్ మరియు ఇతర రక్త పరీక్షల యూనిట్",
    "mg/L": "CRP పరీక్ష యూనిట్",
    "mIU/L": "థైరాయిడ్ పరీక్ష యూనిట్",
    "ml": "మిల్లీలీటర్ (ద్రవం కొలత)",
    "ml/min": "కిడ్నీ వడపోత యూనిట్",
    "mmHg": "బీపీ యూనిట్",
    "ng/ml": "ట్రోపోనిన్ పరీక్ష యూనిట్",
    "pg/ml": "NT-proBNP పరీక్ష యూనిట్",
    "tsp": "చిన్న చెంచా",
    "U/L": "లివర్ ఎంజైమ్ యూనిట్",
}

DO_NOT_TAKE = "{name} వేసుకోవద్దు. దీన్ని మళ్ళీ వేసుకునే ముందు మీ డాక్టర్‌ను అడగండి."
TAPER_UNCLEAR = (
    "మోతాదు తగ్గించే పూర్తి ప్లాన్‌ను చదవలేకపోయాం: మీ డిశ్చార్జ్ సమ్మరీలో రాసిన ప్లాన్‌ను పాటించండి మరియు మోతాదు మార్చే ముందు మీ డాక్టర్‌ను అడగండి."
)

# ----------------------------------------------------------------------------------------------- screen words
# the same keys as app.views.UI["hi"] (a test checks it)
UI = {
    "title": "నా మందులు - ఫ్రిడ్జ్‌పై పెట్టే షీట్",
    "warning": "వీటిలో ఏది జరిగినా వెంటనే ఆసుపత్రికి వెళ్లండి",
    "emergency_phone": "అత్యవసర ఫోన్",
    "medicines": "నా మందులు",
    "medicine": "మందు",
    "how_much": "ఎంత",
    "food": "ఆహారం",
    "how_long": "ఎంత కాలం",
    "when": "ఎప్పుడు",
    "only_when_needed": "అవసరమైనప్పుడు మాత్రమే",
    "stop": "ఈ మందులను ఆపండి",
    "visits": "మళ్ళీ ఆసుపత్రికి ఎప్పుడు రావాలి",
    "phone": "ఆసుపత్రి ఫోన్: ____________________",
    "approved": "డాక్టర్/నర్స్ తనిఖీ చేసి ఆమోదించారు",
    "not_approved": "ఇంకా ఆమోదం రాలేదు - ముందు డాక్టర్/నర్స్ దీన్ని తనిఖీ చేయాలి",
    "print": "ప్రింట్ / PDF సేవ్ చేయండి",
    "listen": "వినండి (చదివి వినిపిస్తుంది)",
    "continue": "మీరు ముందు నుంచీ వాడుతున్న మందులను ఎప్పటిలాగే కొనసాగించండి",
    "week": "నా వారం",
    "sos": "అవసరమైనప్పుడు మాత్రమే వేసుకోండి (ప్రతిరోజూ కాదు)",
    "day": "రోజు",
    "years": "సంవత్సరాలు",
    "this_week": "ఈ వారంలో 1 సారి",
    "see_back": "ఇంటి కోసం సలహాలు వెనుక పేజీలో ఉన్నాయి",
    "back_title": "వెనుక పేజీ: ఇంటి కోసం సలహాలు",
    "front_only": "1 పేజీ షీట్ మాత్రమే ప్రింట్ చేయండి",
    "with_back": "వెనుక పేజీ కూడా చూపించండి",
    "week_done": "— = మందు కోర్సు పూర్తయింది: ఆ రోజు ఈ మందు వేసుకోవద్దు",
    "week_unclear": "మోతాదు తగ్గించే ప్లాన్‌ను మీ డిశ్చార్జ్ సమ్మరీలో చూడండి; మీ డాక్టర్‌ను అడగండి.",
    "pending": "పరీక్షల ఫలితాలు ఇంకా రాలేదు",
    "short_words": "ఈ షీట్‌లో వాడిన చిన్న పదాల అర్థం",
    "ask_time": "(సమయం రాయలేదు: ఎప్పుడు వేసుకోవాలో మీ డాక్టర్‌ను అడగండి)",
    "packet": "మందు వేసుకునే ముందు, దాని స్ట్రిప్ లేదా డబ్బాపై ముద్రించిన ఇంగ్లీష్ పేరును కింద రాసిన పేరుతో సరిపోల్చుకోండి.",
    "advice_title": "ఇంటి కోసం సలహాలు",
    "qr_caption": "ఫోన్‌తో స్కాన్ చేయండి: ఇదే షీట్ మరియు తెలుగు వాయిస్",
    "code_title": "కుటుంబ PIN టైప్ చేయండి",
    "code_help": "రోగి ఇంటికి వెళ్ళిన రోజు మరియు నెలను 4 అంకెలుగా టైప్ చేయండి: మార్చి 5 = 0503.",
    "code_wrong": "PIN తప్పు. మళ్ళీ ప్రయత్నించండి.",
    "code_locked": "5 సార్లు తప్పు PIN: 5 నిమిషాల తర్వాత మళ్ళీ ప్రయత్నించండి.",
    "open": "తెరవండి",
    "link_gone": "ఈ లింక్ ఇక పనిచేయదు. ఆసుపత్రిని కొత్త షీట్ అడగండి.",
    "save_copy": "ఈ ఫోన్‌లో సేవ్ చేయండి (ఇంటర్నెట్ లేకుండా తెరుచుకుంటుంది)",
    "audio_title": "వినండి (వాయిస్)",
}

# ----------------------------------------------------------------------------------------------- spoken numbers
# the audio says every number as a word (a voice may misread "100.4"); same idea as speech_hi
ONES = [
    "సున్నా", "ఒకటి", "రెండు", "మూడు", "నాలుగు", "ఐదు", "ఆరు", "ఏడు", "ఎనిమిది", "తొమ్మిది",
    "పది", "పదకొండు", "పన్నెండు", "పదమూడు", "పద్నాలుగు", "పదిహేను", "పదహారు", "పదిహేడు", "పద్దెనిమిది",
    "పందొమ్మిది",
]  # fmt: skip
TENS = {2: "ఇరవై", 3: "ముప్పై", 4: "నలభై", 5: "యాభై", 6: "అరవై", 7: "డెబ్బై", 8: "ఎనభై", 9: "తొంభై"}
POINT = "పాయింట్"
HALF = {0.5: "అర", 1.5: "ఒకటిన్నర", 2.5: "రెండున్నర"}


def int_words(n: int) -> str:
    """0 to 99,999 as Telugu words: 21 ఇరవై ఒకటి, 100 వంద, 150 నూట యాభై, 300 మూడు వందలు, 2000 రెండు వేలు."""
    if n < 0 or n >= 100_000:
        raise ValueError(n)
    if n < 20:
        return ONES[n]
    if n < 100:
        t, o = divmod(n, 10)
        return TENS[t] + (f" {ONES[o]}" if o else "")
    if n < 1000:
        h, rest = divmod(n, 100)
        if h == 1:
            return "వంద" if not rest else f"నూట {int_words(rest)}"
        return f"{ONES[h]} వందలు" if not rest else f"{ONES[h]} వందల {int_words(rest)}"
    th, rest = divmod(n, 1000)
    if th == 1:
        return "వెయ్యి" if not rest else f"వెయ్యి {int_words(rest)}"
    return f"{int_words(th)} వేలు" if not rest else f"{int_words(th)} వేల {int_words(rest)}"


# ----------------------------------------------------------------------------------------------- writer words
# words the Hindi writer keeps inline (writer_hi / sheet_notes), here for Telugu
FIRST = "ముందుగా"
FOR_DAYS = "{n} రోజుల పాటు"
FOR_DAY_ONE = "1 రోజు పాటు"
HALF_TABLET = "½ మాత్ర"
HALF_OF = "{strength} ఉన్న మాత్రలో ½"
ONE_OF = {"tablet": "1 మాత్ర", "capsule": "1 క్యాప్సూల్", "sachet": "1 సాచెట్ (పొట్లం)"}
CLOCK = {"am": "ఉదయం", "night": "రాత్రి", "noon": "మధ్యాహ్నం", "evening": "సాయంత్రం", "at": "{part} {time} గంటలకు"}
ONLY = "మాత్రమే"
AND = " మరియు "
NEW = "కొత్త"
FILMS = "ఫిల్ములు"
HOSPITAL = "ఆసుపత్రి"
EMERGENCY_PHONE = "అత్యవసర ఫోన్: {phones}."
TAPER_HOW = "మోతాదును ఇలా తగ్గించండి: {steps}."
TAPER_THEN_STOP = " → ఆ తర్వాత ఆపేయండి"
STRENGTH_WORDS = {"iron": "ఐరన్", "folic acid": "ఫోలిక్ యాసిడ్"}
PENDING = "మీరు ఆసుపత్రి నుండి వెళ్ళేటప్పుడు ఈ పరీక్ష ఫలితం ఇంకా రాలేదు: {test}."
MAX_UNIT_WORDS = {"tablet": "మాత్రలు", "tablets": "మాత్రలు", "tab": "మాత్రలు", "tabs": "మాత్రలు"}

# extra instructions in brackets after a medicine: keyed by extras.EXTRA_RULES' English ({a}, {b} = numbers)
EXTRAS = {
    "Use it with the spacer.": "దీన్ని స్పేసర్‌తో కలిపి వాడండి.",
    "Use it with the Rotahaler device.": "దీన్ని రోటాహేలర్ పరికరంతో వాడండి.",
    "Gargle after each use.": "ప్రతిసారీ వాడిన తర్వాత పుక్కిలించండి.",
    "Rinse your mouth with water after each use.": "ప్రతిసారీ వాడిన తర్వాత నీటితో నోరు పుక్కిలించండి.",
    "If the chest pain does not go, you may put 1 more tablet under the tongue every {a} minutes, up to {b} tablets in all.": "ఛాతీ నొప్పి తగ్గకపోతే, ప్రతి {a} నిమిషాలకు మరో 1 మాత్ర నాలుక కింద పెట్టుకోవచ్చు, మొత్తం {b} మాత్రల వరకు.",
    "This is part of the first {a} weeks of TB treatment (intensive phase).": "ఇది TB చికిత్స మొదటి {a} వారాల (ప్రారంభ దశ) భాగం.",
    "After that, the doctor will check you before the next phase of treatment (continuation phase).": "ఆ తర్వాత, చికిత్స తదుపరి దశకు ముందు డాక్టర్ మిమ్మల్ని పరీక్షిస్తారు.",
    "The dose is set by your body weight.": "మోతాదును మీ శరీర బరువును బట్టి నిర్ణయించారు.",
    "Inject under the skin of the belly.": "కడుపు చర్మం కింద ఇంజెక్షన్ చేయండి.",
    "Take it on the same day every week.": "దీన్ని ప్రతి వారం ఒకే రోజున వేసుకోండి.",
    "Take it with a glass of milk.": "దీన్ని ఒక గ్లాసు పాలతో వేసుకోండి.",
    "Take it with milk.": "దీన్ని పాలతో వేసుకోండి.",
    "Do not drink alcohol while you take this medicine.": "ఈ మందు వాడుతున్నంత కాలం మద్యం తాగవద్దు.",
    "Avoid alcohol.": "మద్యం తాగవద్దు.",
    "The doctor will set your dose from your INR blood test (how thin the blood is).": "మీ INR రక్త పరీక్ష (రక్తం ఎంత పలుచగా ఉంది) ఆధారంగా డాక్టర్ మీ మోతాదును నిర్ణయిస్తారు.",
    "Keep a gap of {a} hours between this medicine and calcium or iron tablets.": "ఈ మందుకు మరియు కాల్షియం లేదా ఐరన్ మాత్రలకు మధ్య {a} గంటల తేడా ఉంచండి.",
    "Put the drops in both eyes.": "రెండు కళ్ళలోనూ చుక్కలు వేయండి.",
}
