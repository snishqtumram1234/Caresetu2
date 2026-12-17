"""Hindi phrase bank (style taken from the 50 official gold Hindi plans).

Rules for every entry (checked by tests/test_phrases_hi.py):
- drug names, doses, numbers stay in Latin script with Western digits; dates stay YYYY-MM-DD;
- a Hindi sentence holds exactly the numbers of the English sentence it translates (no number added or lost);
- no drug name is brought in.

ADVICE_HI is a translation memory keyed on OUR OWN plain-English sentences (plain_en.simplify output, normalised by
`key()`): the advice vocabulary of the summaries is closed (148 distinct plain sentences in 2,000 summaries).
A sentence that is not in the bank is never dropped: writer_hi wraps it in a Hindi frame and flags it for review.
"""

from __future__ import annotations

import re

# ----------------------------------------------------------------------------------------------- headings
TITLE = "मेरी देखभाल योजना"
NAME = "नाम"
AGE = "उम्र"
YEARS = "साल"
WENT_HOME = "अस्पताल से छुट्टी की तारीख़"
WHY = "आपको अस्पताल में क्यों भर्ती किया गया"
TREATED_BY = "आपका इलाज {dept} विभाग में इन बीमारियों के लिए हुआ:"
MEDICINES = "आपकी दवाइयाँ (ठीक वैसे ही लें जैसा लिखा है)"
NO_MEDICINES = "घर पर लेने के लिए कोई नई दवा नहीं लिखी गई है।"
STOP = "ये दवाइयाँ बंद करें"
WARNING = "इनमें से कुछ भी हो तो तुरंत अस्पताल जाएँ"
DIET = "खाना"
ACTIVITY = "चलना-फिरना और काम"
WOUND = "घाव की देखभाल"
OTHER = "अन्य सलाह"
VISITS = "अगली बार अस्पताल कब आना है"
EMERGENCY = "इमरजेंसी में {hosp} की कैज़ुअल्टी (दिन-रात खुली) में जाएँ।"
EMERGENCY_GENERIC = "इमरजेंसी में तुरंत अस्पताल की कैज़ुअल्टी में जाएँ।"
UNCLEAR = "अगर कुछ भी समझ न आए, तो कोई भी दवा बदलने से पहले अपने डॉक्टर या नर्स से पूछें।"
SHOW = "यह योजना आपकी डिस्चार्ज समरी से बनी है। हर बार जाँच के समय इसे अपने डॉक्टर को दिखाएँ।"
PURPOSE = "यह किसलिए है"
BRING = "साथ लाएँ"
REASON = "कारण"
FALLBACK = "डॉक्टर की यह सलाह मानें (अंग्रेज़ी में लिखी है, डॉक्टर या नर्स से समझ लें)"

HOSPITALS = {"Chandrapuri District Hospital": "चंद्रपुरी जिला अस्पताल"}

DEPARTMENTS = {
    "cardiology": "हृदय रोग (कार्डियोलॉजी)",
    "general medicine": "जनरल मेडिसिन",
    "medicine": "मेडिसिन",
    "general surgery": "जनरल सर्जरी",
    "obg": "महिला रोग और प्रसूति",
    "obstetrics & gynaecology": "महिला रोग और प्रसूति",
    "orthopaedics": "हड्डी रोग (ऑर्थोपेडिक्स)",
    "pulmonary medicine": "फेफड़ों के रोग (पल्मोनरी मेडिसिन)",
}

MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
DAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]

# ----------------------------------------------------------------------------------------------- medicines
FREQ = {
    "OD": "दिन में 1 बार",
    "BD": "दिन में 2 बार",
    "TDS": "दिन में 3 बार",
    "QID": "दिन में 4 बार",
    "HS": "रात को सोते समय, दिन में 1 बार",
    "WEEKLY": "हफ़्ते में 1 बार",
    "SOS": "सिर्फ़ ज़रूरत होने पर",
}
TIMING = {
    "after_food": "खाने के बाद",
    "before_food": "खाने से पहले",
    "before_breakfast": "नाश्ते से पहले",
    "empty_stomach": "खाली पेट",
    "after_breakfast": "नाश्ते के बाद",
    "after_lunch": "दोपहर के खाने के बाद",
    "after_dinner": "रात के खाने के बाद",
    "with_evening_meal": "शाम के खाने के साथ",
    "before_meals_15": "खाने से 15 मिनट पहले के अंदर",
    "before_meals_30": "खाने से आधा घंटा पहले",
    "before_bf_dinner_30": "नाश्ते और रात के खाने से आधा घंटा पहले",
    "at_10pm": "रात 10 बजे",
}
HALF_HOUR_BEFORE_BREAKFAST = "नाश्ते से आधा घंटा पहले"
SLOT_MEALS = ["नाश्ते से पहले", "दोपहर के खाने से पहले", "रात के खाने से पहले", "सोते समय"]
SOS_FOR = {
    "for breathlessness / wheeze": "सांस फूलने या सीटी जैसी आवाज़ आने पर",
    "for wheeze or breathlessness": "सांस फूलने या सीटी जैसी आवाज़ आने पर",
    "for wheeze": "सांस में सीटी जैसी आवाज़ आने पर",
    "for breathlessness": "सांस फूलने पर",
    "for vomiting": "उल्टी होने पर",
    "for nausea": "जी मिचलाने पर",
    "for headache": "सिर दर्द होने पर",
    "for cough": "खांसी होने पर",
    "for constipation": "कब्ज़ होने पर",
    "for acidity": "एसिडिटी (पेट में जलन) होने पर",
    "for chest pain": "सीने में दर्द होने पर",
    "for fever": "बुखार होने पर",
    "for fever / pain": "बुखार या दर्द होने पर",
    "for fever or pain": "बुखार या दर्द होने पर",
    "for nausea / vomiting": "जी मिचलाने या उल्टी होने पर",
    "for nausea or vomiting": "जी मिचलाने या उल्टी होने पर",
    "for pain": "दर्द होने पर",
    "for severe pain": "तेज़ दर्द होने पर",
    "for severe pain only": "सिर्फ़ तेज़ दर्द होने पर",
}
FORM_WORD = {  # count units
    "tablets": "गोली",
    "capsules": "कैप्सूल",
    "puffs": "पफ",
    "drops": "बूंद",
    "sachets": "पाउच (sachet)",
}
VERB = {
    "inhaler": "लें (सांस से अंदर खींचें)",
    "rotacap": "लें (सांस से अंदर खींचें)",
    "injection": "लगाएँ",
    "eye drops": "डालें",
}
TAKE = "लें"
SL_VERB = "जीभ के नीचे रखें (वहीं घुलने दें)"
THEN = "फिर"
THEN_STOP = "इसके बाद बंद कर दें।"
DUR_DAYS = "{n} दिन तक जारी रखें"
DUR_WEEKS = "{n} हफ़्ते तक जारी रखें"
DUR_MONTHS = "{n} महीने तक जारी रखें"
DUR_YEARS = "{n} साल तक जारी रखें"
DUR_REVIEW = "अगली जाँच (review) तक जारी रखें"
DUR_LIFELONG = "जीवन भर रोज़ लें (अपने आप बंद न करें)"
MAX_DOSES = "दिन भर में {n} बार से ज़्यादा न लें।"
MAX_UNITS = "दिन भर में {n} {unit} से ज़्यादा न लें।"
MAX_OTHER = "एक दिन की सीमा: {s}"
STOP_LINE = "{name} लेना बंद करें। इसे अब बिल्कुल न लें।"
STOP_OLD_DOSE = "पुरानी {strength} वाली खुराक बंद करें: {name}। इसे अब बिल्कुल न लें।"
CONTINUE = "पहले से चल रही {what} की दवाइयाँ पहले की तरह ही लेते रहें; उनमें कोई बदलाव न करें।"
CONTINUE_GENERIC = "पहले से चल रही दवाइयाँ पहले की तरह ही लेते रहें; उनमें कोई बदलाव न करें।"
CONDITIONS = {
    "htn": "हाई ब्लड प्रेशर",
    "t2dm": "टाइप 2 डायबिटीज़",
    "bph": "प्रोस्टेट बढ़ने",
    "hypothyroidism": "थायरॉइड की कमी",
    "glaucoma": "काला मोतिया (ग्लूकोमा)",
    "dyslipidaemia": "बढ़े कोलेस्ट्रॉल",
}

PURPOSES = {  # drug_reference plain_language_purpose -> Hindi
    "relieves pain and swelling": "दर्द और सूजन कम करने के लिए",
    "thins the blood to prevent clots and stroke; needs regular INR blood tests": "खून पतला करके थक्के और लकवे से बचाने के लिए; इसके लिए INR खून की जाँच नियमित रूप से करानी होती है",
    "lowers blood pressure": "ब्लड प्रेशर कम करने के लिए",
    "antibiotic that kills the germs causing infection": "संक्रमण करने वाले कीटाणुओं को मारने वाली एंटीबायोटिक",
    "thins the blood to prevent clots and stroke": "खून पतला करके थक्के और लकवे से बचाने के लिए",
    "thins the blood to prevent clots": "खून पतला करके थक्के बनने से रोकने के लिए",
    "lowers cholesterol and protects the heart and blood vessels": "कोलेस्ट्रॉल कम करने और दिल व खून की नसों को बचाने के लिए",
    "slows the heart rate and protects the heart": "दिल की धड़कन धीमी करने और दिल को बचाने के लिए",
    "daily controller inhaler that keeps the airways open and calm": "रोज़ लेने वाला इनहेलर, जो सांस की नलियों को खुला और शांत रखता है",
    "calcium for strong bones": "हड्डियों को मज़बूत रखने के लिए कैल्शियम",
    "slows the heart rate and helps a weak heart": "दिल की धड़कन धीमी करने और कमज़ोर दिल की मदद के लिए",
    "antibiotic injection before surgery": "ऑपरेशन से पहले दिया जाने वाला एंटीबायोटिक इंजेक्शन",
    "injectable antibiotic": "इंजेक्शन वाली एंटीबायोटिक",
    "vitamin d for strong bones": "हड्डियों को मज़बूत रखने के लिए विटामिन डी",
    "helps the heart and kidneys; in diabetes it also lowers blood sugar": "दिल और गुर्दों की मदद करती है; डायबिटीज़ में ब्लड शुगर भी कम करती है",
    "painkiller": "दर्द कम करने वाली दवा",
    "controls a fast, irregular heartbeat": "तेज़ और अनियमित धड़कन को काबू में रखने के लिए",
    "slows a fast heartbeat": "तेज़ धड़कन को धीमा करने के लिए",
    "lowers blood pressure and protects the heart and kidneys": "ब्लड प्रेशर कम करने और दिल व गुर्दों को बचाने के लिए",
    "injection that prevents blood clots in the legs": "पैरों की नसों में खून के थक्के बनने से रोकने वाला इंजेक्शन",
    "iron tablet that builds up blood (haemoglobin)": "खून (हीमोग्लोबिन) बढ़ाने वाली आयरन की गोली",
    "blood thinner injection": "खून पतला करने वाला इंजेक्शन",
    "removes extra water from the body by making you pass more urine": "ज़्यादा पेशाब कराकर शरीर से फ़ालतू पानी निकालने के लिए",
    "lowers blood sugar": "ब्लड शुगर कम करने के लिए",
    "steroid injection": "स्टेरॉयड का इंजेक्शन",
    "quick-acting insulin that controls the sugar rise after meals": "जल्दी असर करने वाली इंसुलिन, जो खाने के बाद शुगर बढ़ने से रोकती है",
    "long-acting insulin that controls blood sugar through the day and night": "देर तक असर करने वाली इंसुलिन, जो दिन-रात ब्लड शुगर काबू में रखती है",
    "mixed insulin taken before breakfast and dinner to control blood sugar": "मिली-जुली इंसुलिन, जो नाश्ते और रात के खाने से पहले ब्लड शुगर काबू में रखने के लिए ली जाती है",
    "short-acting insulin that controls the sugar rise after meals": "कम समय तक असर करने वाली इंसुलिन, जो खाने के बाद शुगर बढ़ने से रोकती है",
    "nebulised airway opener": "भाप (नेबुलाइज़र) से दी जाने वाली, सांस की नलियाँ खोलने वाली दवा",
    "tb medicine (4 medicines in one tablet) that kills the tb germs; the full course must be completed": "TB की दवा (एक गोली में 4 दवाएँ), जो TB के कीटाणुओं को मारती है; पूरा कोर्स ज़रूर पूरा करें",
    "quick relief of chest pain; put it under the tongue": "सीने के दर्द में जल्दी आराम के लिए; इसे जीभ के नीचे रखें",
    "softens stools and prevents constipation": "मल को नरम करके कब्ज़ से बचाने के लिए",
    "thyroid hormone for an underactive thyroid": "कम काम करने वाले थायरॉइड के लिए थायरॉइड हार्मोन",
    "keeps your blood sugar under control": "ब्लड शुगर को काबू में रखने के लिए",
    "injection that prevents fits in pre-eclampsia": "प्री-एक्लेम्पसिया में दौरे रोकने वाला इंजेक्शन",
    "antibiotic for infection in the belly": "पेट के संक्रमण के लिए एंटीबायोटिक",
    "helps prevent asthma attacks": "दमे (अस्थमा) के दौरे रोकने में मदद के लिए",
    "antibiotic ointment for the wound": "घाव पर लगाने वाली एंटीबायोटिक क्रीम",
    "stops nausea and vomiting": "जी मिचलाना और उल्टी रोकने के लिए",
    "injection that helps the womb contract after delivery": "प्रसव के बाद गर्भाशय को सिकुड़ने में मदद करने वाला इंजेक्शन",
    "reduces stomach acid and protects the stomach": "पेट का एसिड कम करने और पेट को बचाने के लिए",
    "relieves pain and fever": "दर्द और बुखार कम करने के लिए",
    "potassium given through a drip": "ड्रिप से दिया जाने वाला पोटैशियम",
    "steroid that reduces swelling in the airways": "सांस की नलियों की सूजन कम करने वाला स्टेरॉयड",
    "beta-blocker (can tighten the airways in asthma)": "बीटा-ब्लॉकर (दमे में सांस की नलियाँ सिकोड़ सकता है)",
    "vitamin b6 that prevents nerve side effects of tb medicine": "विटामिन B6, जो TB की दवा से नसों पर होने वाले बुरे असर से बचाता है",
    "helps a weak heart pump better and lowers blood pressure": "कमज़ोर दिल को बेहतर पंप करने में मदद और ब्लड प्रेशर कम करने के लिए",
    "reliever inhaler that opens the airways quickly when you are breathless": "आराम देने वाला इनहेलर, जो सांस फूलने पर सांस की नलियाँ जल्दी खोलता है",
    "helps a weak heart and removes extra water": "कमज़ोर दिल की मदद और शरीर से फ़ालतू पानी निकालने के लिए",
    "helps urine flow in prostate enlargement": "प्रोस्टेट बढ़ने पर पेशाब आसानी से आने के लिए",
    "eye drop that lowers pressure inside the eye (glaucoma)": "आँख के अंदर का दबाव कम करने वाली आई ड्रॉप (काला मोतिया)",
    "daily inhaler that keeps the airways open": "रोज़ लेने वाला इनहेलर, जो सांस की नलियाँ खुली रखता है",
    "strong painkiller, only if the pain is severe": "तेज़ दर्द की दवा, सिर्फ़ बहुत ज़्यादा दर्द होने पर",
}

PURPOSES = {k.lower(): v for k, v in PURPOSES.items()}  # lookup is by lower-case purpose

SWITCHED = "इसकी जगह अब {new} दी गई है"
STOP_REASONS = {
    "gdm - not needed after delivery": "गर्भावस्था की डायबिटीज़ के लिए थी; प्रसव के बाद ज़रूरत नहीं",
    "not required post delivery": "प्रसव के बाद इसकी ज़रूरत नहीं",
    "nsaid - avoid in heart disease": "यह दर्द की ऐसी दवा है जो दिल की बीमारी में नहीं लेनी चाहिए",
    "antenatal aspirin - not needed after delivery": "यह गर्भावस्था के लिए थी; प्रसव के बाद ज़रूरत नहीं",
    "can precipitate bronchospasm": "इससे सांस की नलियाँ सिकुड़ सकती हैं",
    "contraindicated in hfref": "कमज़ोर दिल (कम पंपिंग) में यह दवा नहीं दी जाती",
    "hypoglycaemia risk": "इससे शुगर बहुत कम होने का खतरा है",
    "low-dose aspirin of pregnancy - stop after delivery": "यह गर्भावस्था की कम खुराक वाली दवा थी; प्रसव के बाद बंद",
    "not safe with heart disease": "दिल की बीमारी में यह सुरक्षित नहीं",
    "not suitable in weak heart (low ef)": "कमज़ोर दिल (कम पंपिंग) में यह ठीक नहीं",
    "not to be restarted (euglycaemic dka risk)": "इसे दोबारा शुरू न करें (खून में एसिड बनने का खतरा)",
    "now on anticoagulant": "अब खून पतला करने की दूसरी दवा चल रही है",
    "now on insulin": "अब इंसुलिन चल रही है",
    "risk of ketoacidosis - do not restart": "खून में एसिड बनने का खतरा; दोबारा शुरू न करें",
    "risk of low sugar": "शुगर बहुत कम होने का खतरा",
    "since started on anticoagulant": "क्योंकि खून पतला करने की दूसरी दवा शुरू की गई है",
    "since started on insulin": "क्योंकि इंसुलिन शुरू की गई है",
    "worsens asthma": "इससे दमा (अस्थमा) बढ़ता है",
}

# ----------------------------------------------------------------------------------------------- follow-ups
PLACES = {
    "children's vaccination clinic (6-week dose)": "बच्चों का टीकाकरण क्लिनिक (6 हफ़्ते वाली खुराक)",
    "children's vaccination clinic": "बच्चों का टीकाकरण क्लिनिक",
    "cardiology (heart) opd": "हृदय रोग (कार्डियोलॉजी) OPD",
    "chest (lung) opd": "फेफड़ों के रोग (चेस्ट) OPD",
    "diabetes clinic, medicine opd": "डायबिटीज़ क्लिनिक, मेडिसिन OPD",
    "general medicine opd": "जनरल मेडिसिन OPD",
    "heart failure clinic, cardiology opd": "कमज़ोर दिल (हार्ट फ़ेल्योर) क्लिनिक, कार्डियोलॉजी OPD",
    "hospital laboratory": "अस्पताल की लैब (जाँच घर)",
    "medicine opd": "मेडिसिन OPD",
    "obstetrics & gynaecology (women's) opd": "महिला रोग और प्रसूति OPD",
    "orthopaedics (bone) opd": "हड्डी रोग (ऑर्थोपेडिक्स) OPD",
    "physiotherapy dept": "फिज़ियोथेरेपी विभाग",
    "physiotherapy department": "फिज़ियोथेरेपी विभाग",
    "surgery opd": "सर्जरी OPD",
    "tb clinic (dots centre)": "TB क्लिनिक (DOTS केंद्र)",
}
PURPOSES_FU = {
    "2d echo (ultrasound scan of the heart) and check-up": "दिल का अल्ट्रासाउंड (2D Echo) और जाँच (review)",
    "75 g sugar drink test (ogtt)": "75 g ग्लूकोज़ पीकर शुगर की जाँच (OGTT)",
    "baby's 6-week vaccines": "बच्चे के 6 हफ़्ते वाले टीके",
    "baby's vaccines": "बच्चे के टीके",
    "blood pressure check with blood pressure chart": "ब्लड प्रेशर चार्ट के साथ ब्लड प्रेशर की जाँच",
    "breathing test (spirometry)": "सांस की जाँच (स्पाइरोमेट्री)",
    "check-up 6 weeks after delivery": "प्रसव के 6 हफ़्ते बाद की जाँच",
    "check-up with hba1c": "HbA1c रिपोर्ट के साथ जाँच (review)",
    "check-up with lft (liver tests)": "लिवर की जाँच (LFT) के साथ जाँच (review)",
    "check-up with blood pressure chart": "ब्लड प्रेशर चार्ट के साथ जाँच (review)",
    "check-up with follow-up x-ray": "नए X-ray के साथ जाँच (review)",
    "check-up with lab report on the removed tissue": "निकाले गए हिस्से की लैब रिपोर्ट (HPE) के साथ जाँच (review)",
    "check-up with sugar chart": "शुगर चार्ट के साथ जाँच (review)",
    "check-up with your reports": "अपनी रिपोर्टों के साथ जाँच (review)",
    "chest x-ray again": "छाती का X-ray दोबारा",
    "fasting cholesterol test": "खाली पेट कोलेस्ट्रॉल की जाँच",
    "follow-up x-ray and check-up": "नया X-ray और जाँच (review)",
    "hba1c and check-up": "HbA1c जाँच और review",
    "hba1c and check-up with kidney blood test (creatinine)": "HbA1c जाँच और गुर्दे की खून की जाँच (क्रिएटिनिन) के साथ review",
    "heart scan (2d echo) again and check-up": "दिल का अल्ट्रासाउंड (2D Echo) दोबारा और जाँच (review)",
    "blood test to check how thin the blood is (inr)": "खून कितना पतला है, इसकी जाँच (INR)",
    "kidney blood test (creatinine) and blood salts (sodium, potassium)": "गुर्दे की खून की जाँच (क्रिएटिनिन) और खून में नमक (सोडियम, पोटैशियम) की जाँच",
    "lft (liver tests) and check-up": "लिवर की जाँच (LFT) और review",
    "phlegm test at the end of the first phase of tb treatment": "TB इलाज के पहले चरण के अंत में बलगम की जाँच",
    "physiotherapy": "फिज़ियोथेरेपी (कसरत से इलाज)",
    "rft (kidney tests) and blood salts (sodium, potassium)": "गुर्दे की जाँच (RFT) और खून में नमक (सोडियम, पोटैशियम) की जाँच",
    "removal of skin clips (staples) and wound check": "त्वचा की क्लिप (स्टेपल) निकालना और घाव की जाँच",
    "removal of stitches": "टाँके निकालना",
    "wound check": "घाव की जाँच",
}
TESTS = {
    "hpe": "निकाले गए हिस्से की लैब जाँच (HPE)",
    "cbc": "पूरी खून की जाँच (CBC)",
    "ecg": "दिल की जाँच (ECG)",
    "fbs": "खाली पेट शुगर की जाँच (FBS)",
    "hb": "Hb (हीमोग्लोबिन)",
    "inr": "खून पतलेपन की जाँच (INR)",
    "ppbs": "खाने के बाद शुगर की जाँच (PPBS)",
    "s. creatinine": "गुर्दे की खून की जाँच (क्रिएटिनिन)",
    "s. electrolytes": "खून में नमक की जाँच (इलेक्ट्रोलाइट्स)",
    "urine routine": "पेशाब की जाँच",
    "weight chart": "वज़न का चार्ट",
    "x-ray": "X-ray",
}
REPORTS = "की रिपोर्ट"

# ----------------------------------------------------------------------------------------------- advice


def key(s: str) -> str:
    """Normalise a plain-English sentence for lookup: lower case, punctuation-insensitive."""
    s = s.lower().strip().rstrip(".")
    s = re.sub(r"[;:,()\-]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_ADVICE = {
    # activity
    "Breathe out slowly through lips pressed together and walk every day as much as you are comfortable with": "होंठ सिकोड़कर धीरे-धीरे सांस बाहर छोड़ें, और रोज़ उतना टहलें जितना आराम से हो सके",
    "Do not drive for 1 week": "1 हफ़्ते तक गाड़ी न चलाएँ",
    "Do not lift more than 5 kg for 4 weeks": "4 हफ़्ते तक 5 kg से ज़्यादा वज़न न उठाएँ",
    "Do not lift more than 5 kg for 6 weeks": "6 हफ़्ते तक 5 kg से ज़्यादा वज़न न उठाएँ",
    "Do not squat or sit cross-legged; use only a western (sitting) toilet": "उकड़ूँ न बैठें और पालथी मारकर न बैठें; सिर्फ़ वेस्टर्न (बैठने वाला) टॉयलेट इस्तेमाल करें",
    "Do pelvic floor (Kegel) exercises every day": "रोज़ पेल्विक फ़्लोर (कीगल) की कसरत करें",
    "Do the knee bending and thigh muscle exercises the physiotherapist showed you, 3-4 times a day": "फिज़ियोथेरेपिस्ट की सिखाई घुटना मोड़ने और जाँघ की मांसपेशी की कसरत दिन में 3-4 बार करें",
    "Do the knee bending and thigh muscle exercises the physiotherapist showed you, 3-4 times/day": "फिज़ियोथेरेपिस्ट की सिखाई घुटना मोड़ने और जाँघ की मांसपेशी की कसरत दिन में 3-4 बार करें",
    "For the first 2 weeks, walk on flat ground for 10-15 minutes twice a day; do not climb many stairs": "पहले 2 हफ़्ते, समतल ज़मीन पर दिन में दो बार 10-15 मिनट टहलें; बहुत सीढ़ियाँ न चढ़ें",
    "Hold a pillow against the wound when you cough or sneeze; do not strain": "खाँसते या छींकते समय घाव पर तकिया दबाकर रखें; ज़ोर न लगाएँ",
    "Keep away from dust, smoke and cold air (they can start an asthma attack)": "धूल, धुएँ और ठंडी हवा से दूर रहें (इनसे दमे का दौरा पड़ सकता है)",
    "Keep away from smoke of a wood or cow-dung stove (chulha) and dust": "लकड़ी या उपले वाले चूल्हे के धुएँ और धूल से दूर रहें",
    "Keep the hand raised higher than your heart and move your fingers often": "हाथ को दिल से ऊपर उठाकर रखें और उंगलियाँ बार-बार हिलाएँ",
    "Keep the hand raised higher than your heart; move your fingers often": "हाथ को दिल से ऊपर उठाकर रखें; उंगलियाँ बार-बार हिलाएँ",
    "Put no weight at all on the operated leg; use a walker or crutches": "ऑपरेशन वाले पैर पर बिल्कुल भी वज़न न डालें; वॉकर या बैसाखी का सहारा लें",
    "Rest with the leg raised on pillows and move your toes often": "आराम करते समय पैर को तकियों पर ऊँचा रखें और पैर की उंगलियाँ बार-बार हिलाएँ",
    "Rest with the leg raised on pillows; move your toes often": "आराम करते समय पैर को तकियों पर ऊँचा रखें; पैर की उंगलियाँ बार-बार हिलाएँ",
    "Slowly walk a little more each day as much as you are comfortable with": "हर दिन थोड़ा-थोड़ा ज़्यादा टहलें, जितना आराम से हो सके",
    "Take 10 deep breaths every hour while you are awake": "जागते समय हर घंटे 10 बार गहरी सांस लें",
    "Take enough rest - only light housework for 6 weeks": "पूरा आराम करें; 6 हफ़्ते तक सिर्फ़ हल्का घरेलू काम करें",
    "Take enough rest; light housework only for 6 weeks": "पूरा आराम करें; 6 हफ़्ते तक सिर्फ़ हल्का घरेलू काम करें",
    "Walk around the house many times a day": "दिन में कई बार घर के अंदर टहलें",
    "Walk with a walker; let only your toes touch the ground on the operated leg": "वॉकर के सहारे चलें; ऑपरेशन वाले पैर की सिर्फ़ उंगलियाँ ज़मीन को छुएँ",
    "Walk with a walker; you can put full weight on the leg as much as you are comfortable with": "वॉकर के सहारे चलें; पैर पर पूरा वज़न डाल सकते हैं, जितना आराम से हो सके",
    "You may go back to office (desk) work after 2 weeks": "2 हफ़्ते बाद आप दफ़्तर (बैठकर करने वाला) काम फिर शुरू कर सकते हैं",
    # diet
    "Do not drink any alcohol": "शराब बिल्कुल न पिएँ",
    "Drink 2 to 3 litres of fluids a day": "दिन में 2 से 3 लीटर पानी/तरल पिएँ",
    "Drink no more than 1.5 litres of fluids a day in total (count water, tea, milk and dal)": "पूरे दिन में कुल 1.5 लीटर से ज़्यादा पानी/तरल न पिएँ (पानी, चाय, दूध और दाल सब गिनें)",
    "Eat small meals often - never miss a meal": "थोड़ा-थोड़ा करके बार-बार खाएँ; कोई भी खाना न छोड़ें",
    "Eat small meals often; never miss a meal": "थोड़ा-थोड़ा करके बार-बार खाएँ; कोई भी खाना न छोड़ें",
    "Eat your normal food, as much as you are comfortable with": "अपना सामान्य खाना खाएँ, जितना आराम से खा सकें",
    "Food for diabetes: no sugar, sweets, jaggery, honey and fruit juice": "डायबिटीज़ वाला खाना: चीनी, मिठाई, गुड़, शहद और फलों का जूस न लें",
    "Food for diabetes: no sugar, sweets, jaggery, honey, fruit juice": "डायबिटीज़ वाला खाना: चीनी, मिठाई, गुड़, शहद और फलों का जूस न लें",
    "Food that is good for the heart: lots of vegetables, fruit and whole grains; keep away from fried food or too much oil": "दिल के लिए अच्छा खाना: खूब सब्ज़ियाँ, फल और साबुत अनाज; तली चीज़ों और ज़्यादा तेल से दूर रहें",
    "Food that is good for the heart: lots of vegetables, fruit and whole grains; no fried food or too much oil": "दिल के लिए अच्छा खाना: खूब सब्ज़ियाँ, फल और साबुत अनाज; तली चीज़ें और ज़्यादा तेल न लें",
    "Food with lots of fibre and plenty to drink so that you do not get constipated": "रेशे (फ़ाइबर) वाला खाना और खूब पानी/तरल लें, ताकि कब्ज़ न हो",
    "Food with lots of fibre with plenty to drink so that you do not get constipated": "रेशे (फ़ाइबर) वाला खाना और खूब पानी/तरल लें, ताकि कब्ज़ न हो",
    "Food with plenty of protein (dal, eggs, milk, paneer) to help healing": "घाव भरने में मदद के लिए प्रोटीन वाला खाना (दाल, अंडे, दूध, पनीर) खाएँ",
    "Food with plenty of protein (dal, eggs, milk, soya)": "प्रोटीन वाला खाना (दाल, अंडे, दूध, सोया) खाएँ",
    "Food with plenty of protein - dal, eggs, milk, paneer - to help healing": "घाव भरने में मदद के लिए प्रोटीन वाला खाना (दाल, अंडे, दूध, पनीर) खाएँ",
    "Food with plenty of protein - dal, eggs, milk, soya": "प्रोटीन वाला खाना (दाल, अंडे, दूध, सोया) खाएँ",
    "Healthy food and extra meal daily; GLV (green leafy vegetables), milk, dal; plenty to drink": "पौष्टिक खाना खाएँ और रोज़ एक बार ज़्यादा (अलग से) खाना लें: हरी पत्तेदार सब्ज़ियाँ, दूध और दाल; खूब पानी/तरल पिएँ",
    "Healthy food with 1 extra meal every day - green leafy vegetables, milk, dal; plenty to drink": "पौष्टिक खाना खाएँ और रोज़ 1 बार ज़्यादा (अलग से) खाना लें: हरी पत्तेदार सब्ज़ियाँ, दूध और दाल; खूब पानी/तरल पिएँ",
    "Less than 5 g of salt a day - no pickle, papad, namkeen": "दिन में 5 g से कम नमक; अचार, पापड़ और नमकीन न खाएँ",
    "Less than 5 g of salt a day; keep away from pickle, papad or namkeen": "दिन में 5 g से कम नमक; अचार, पापड़ और नमकीन से दूर रहें",
    "Low-fat food - no fried or oily food, ghee, red meat": "कम चिकनाई वाला खाना: तली या तेल वाली चीज़ें, घी और लाल मांस न खाएँ",
    "Low-fat food; keep away from fried or oily food, ghee, red meat": "कम चिकनाई वाला खाना; तली या तेल वाली चीज़ों, घी और लाल मांस से दूर रहें",
    "No sugar or sweets; keep your weight healthy": "चीनी या मिठाई न लें; अपना वज़न ठीक रखें",
    "Soft food that is easy to digest for 1 week, then your normal food": "1 हफ़्ते तक नरम और आसानी से पचने वाला खाना, फिर अपना सामान्य खाना",
    # other advice
    "Always keep sugar or glucose with you": "हमेशा अपने पास चीनी या ग्लूकोज़ रखें",
    "Change the injection spot each time (belly or thigh); keep insulin in the fridge, not in the freezer": "हर बार इंजेक्शन की जगह बदलें (पेट या जाँघ); इंसुलिन को फ़्रिज में रखें, फ़्रीज़र में नहीं",
    "Check your blood pressure at home twice a day and write it in a chart": "घर पर दिन में दो बार ब्लड प्रेशर जाँचें और चार्ट में लिखें",
    "Check your blood sugar 4 times a day (before meals and at bedtime) and write it in a chart": "दिन में 4 बार (खाने से पहले और सोते समय) ब्लड शुगर जाँचें और चार्ट में लिखें",
    "Check your own blood sugar four times a day (before meals and at bedtime) and write it in a sugar chart": "दिन में चार बार (खाने से पहले और सोते समय) खुद ब्लड शुगर जाँचें और शुगर चार्ट में लिखें",
    "Check your sugar at home twice a week, before eating and after a meal, and write it down": "हफ़्ते में दो बार घर पर शुगर जाँचें, खाने से पहले और खाने के बाद, और लिखकर रखें",
    "Cover your mouth when you cough, spit phlegm into a closed container, and keep the room airy": "खाँसते समय मुँह ढकें, बलगम ढक्कन वाले बर्तन में थूकें, और कमरे में हवा आने-जाने दें",
    "Do not buy painkillers from the chemist unless a doctor tells you to": "डॉक्टर के कहे बिना केमिस्ट से दर्द की दवा न खरीदें",
    "Do not change the blood thinner dose yourself; tell your doctor before you start any new medicine": "खून पतला करने वाली दवा की खुराक खुद न बदलें; कोई भी नई दवा शुरू करने से पहले डॉक्टर को बताएँ",
    "Do not smoke or use tobacco in any form": "धूम्रपान न करें और किसी भी रूप में तंबाकू न लें",
    "Do not stop your blood thinners on your own, even for dental work or small procedures, without asking the heart doctor": "दिल के डॉक्टर से पूछे बिना खून पतला करने वाली दवाइयाँ खुद बंद न करें, दाँत के इलाज या छोटे ऑपरेशन के लिए भी नहीं",
    "Feed the baby only breast milk for 6 months": "6 महीने तक बच्चे को सिर्फ़ माँ का दूध दें, और कुछ नहीं",
    "Get the baby's vaccines on the dates in the vaccine card": "टीकाकरण कार्ड में लिखी तारीख़ों पर बच्चे को टीके लगवाएँ",
    "Get the flu vaccine and the pneumonia vaccine": "फ़्लू का टीका और निमोनिया का टीका लगवाएँ",
    "If you get chest pain: sit down and put 1 tablet under your tongue; you may repeat it every 5 minutes, but not more than 3 tablets": "सीने में दर्द हो तो: बैठ जाएँ और 1 गोली जीभ के नीचे रखें; हर 5 मिनट पर दोबारा ले सकते हैं, पर 3 गोलियों से ज़्यादा नहीं",
    "Look at your feet every day, always wear footwear and never walk barefoot": "रोज़ अपने पैर देखें, हमेशा चप्पल/जूते पहनें और कभी नंगे पैर न चलें",
    "People living with you should get checked for TB at the nearest health centre": "आपके साथ रहने वाले लोग पास के स्वास्थ्य केंद्र में TB की जाँच करवाएँ",
    "Put an ice pack (cold pack) on the knee for 15-20 minutes, three or four times a day": "दिन में तीन-चार बार घुटने पर 15-20 मिनट बर्फ़ की थैली (ठंडी पट्टी) रखें",
    "Put an ice pack on the knee for 15-20 minutes, 3-4 times a day": "दिन में 3-4 बार घुटने पर 15-20 मिनट बर्फ़ की थैली रखें",
    "Steroid medicine can raise sugar: check your blood sugar every day during this course": "स्टेरॉयड दवा से शुगर बढ़ सकती है: इस कोर्स के दौरान रोज़ ब्लड शुगर जाँचें",
    "TB medicines make birth-control pills work less well; use a condom or copper-T instead": "TB की दवाइयों से गर्भनिरोधक गोलियाँ कम असर करती हैं; इनकी जगह कंडोम या कॉपर-टी इस्तेमाल करें",
    "Take the TB medicines every day without missing a dose, and finish the full course": "TB की दवाइयाँ रोज़ लें, कोई खुराक न छोड़ें, और पूरा कोर्स पूरा करें",
    "Talk about family planning at your check-up after delivery; wait at least 2 years before the next baby": "प्रसव के बाद की जाँच में परिवार नियोजन पर बात करें; अगले बच्चे से पहले कम से कम 2 साल का अंतर रखें",
    "To prevent falls: keep a night light on, remove loose mats, and walk with support": "गिरने से बचने के लिए: रात में हल्की रोशनी जलाकर रखें, ढीली चटाइयाँ हटा दें, और सहारा लेकर चलें",
    "Urine may turn orange-red because of the TB medicine; this is harmless": "TB की दवा से पेशाब का रंग नारंगी-लाल हो सकता है; इससे कोई नुकसान नहीं",
    "Use the inhaler with the spacer, the way you were shown": "इनहेलर को स्पेसर के साथ वैसे ही लें जैसा आपको सिखाया गया",
    "Weigh yourself every morning and write it down": "रोज़ सुबह अपना वज़न लें और लिखकर रखें",
    "When you are ill, never stop insulin; check your sugar every 4 hours and call the hospital": "बीमार होने पर भी इंसुलिन कभी बंद न करें; हर 4 घंटे पर शुगर जाँचें और अस्पताल को फ़ोन करें",
    # warning signs
    "A painful, red, hard lump in the breast with fever": "स्तन में दर्द वाली, लाल, सख़्त गाँठ और साथ में बुखार",
    "Baby not feeding well, unusually sleepy, has fever, or skin turning yellow": "बच्चा ठीक से दूध न पिए, बहुत सुस्त रहे, बुखार हो, या त्वचा पीली पड़े",
    "Baby: not feeding well, unusually sleepy, fever, skin turning yellow": "बच्चा: ठीक से दूध न पिए, बहुत सुस्त रहे, बुखार हो, या त्वचा पीली पड़े",
    "Bad-smelling discharge from the vagina": "योनि से बदबूदार पानी आना",
    "Belly pain that is severe or getting worse": "पेट में तेज़ दर्द, या दर्द का बढ़ते जाना",
    "Belly swelling up, not passing stool or gas": "पेट फूलना, और मल या गैस न निकलना",
    "Bleeding from anywhere (gums, urine, black or red stool, blood in vomit)": "कहीं से भी खून आना (मसूड़े, पेशाब, काला या लाल मल, उल्टी में खून)",
    "Bleeding from anywhere: gums, urine, black or red stool, blood in vomit": "कहीं से भी खून आना: मसूड़े, पेशाब, काला या लाल मल, उल्टी में खून",
    "Bleeding from the wound or dressing getting soaked": "घाव से खून आना या पट्टी का भीग जाना",
    "Bleeding from wound, dressing getting soaked": "घाव से खून आना, पट्टी का भीग जाना",
    "Blood in your cough": "खाँसी में खून आना",
    "Blood pressure of 150/100 or more when checked at home": "घर पर जाँच में ब्लड प्रेशर 150/100 या उससे ज़्यादा आना",
    "Blood sugar higher than 300 mg/dl two times": "दो बार जाँच में ब्लड शुगर 300 mg/dl से ज़्यादा आना",
    "Blurred eyesight or trouble telling colours apart": "धुंधला दिखना या रंगों में फ़र्क करने में दिक्कत",
    "Blurred eyesight, trouble telling colours apart": "धुंधला दिखना, रंगों में फ़र्क करने में दिक्कत",
    "Burning or pain while passing urine": "पेशाब करते समय जलन या दर्द",
    "Chest pain that has not gone after 3 tablets under the tongue, taken 5 minutes apart": "5-5 मिनट के अंतर पर जीभ के नीचे 3 गोलियाँ रखने के बाद भी सीने का दर्द न जाना",
    "Chest pain, chest heaviness or sweating": "सीने में दर्द, सीने में भारीपन या पसीना आना",
    "Dizziness, fainting or passing out": "चक्कर आना, बेहोशी या होश खो देना",
    "Dizziness, fainting, passing out": "चक्कर आना, बेहोशी, होश खो देना",
    "Eyes or urine turning yellow (jaundice)": "आँखों या पेशाब का पीला होना (पीलिया)",
    "Eyes or urine turning yellow, vomiting again and again, or not feeling like eating: stop the TB medicines and come to the hospital at once": "आँखें या पेशाब पीला होना, बार-बार उल्टी, या भूख न लगना: TB की दवाइयाँ रोक दें और तुरंत अस्पताल आएँ",
    "Feeling sad or hopeless most of the time, not able to sleep, or thoughts of hurting yourself or baby": "ज़्यादातर समय उदासी या निराशा रहना, नींद न आना, या खुद को या बच्चे को नुकसान पहुँचाने के विचार आना",
    "Feeling sad, hopelessness, not able to sleep, thoughts of hurting yourself or baby": "उदासी, निराशा, नींद न आना, खुद को या बच्चे को नुकसान पहुँचाने के विचार आना",
    "Fever higher than 100.4 F (38 C)": "100.4 F (38 C) से ज़्यादा बुखार",
    "Fever that comes back, or lasts more than 3 days after going home": "बुखार का लौट आना, या घर जाने के बाद 3 दिन से ज़्यादा रहना",
    "Fits (seizures)": "दौरे (झटके) पड़ना",
    "Heart beating fast or unevenly": "दिल का तेज़ या बेतरतीब धड़कना",
    "Heavy bleeding from the vagina (more than 1 pad soaked in an hour) or passing clots": "योनि से बहुत ज़्यादा खून आना (1 घंटे में 1 से ज़्यादा पैड भीग जाना) या थक्के निकलना",
    "Heavy bleeding from the vagina (more than 1 pad soaked in an hour), passing clots": "योनि से बहुत ज़्यादा खून आना (1 घंटे में 1 से ज़्यादा पैड भीग जाना), थक्के निकलना",
    "High fever with chills": "कंपकंपी के साथ तेज़ बुखार",
    "High fever with shivering": "कंपकंपी के साथ तेज़ बुखार",
    "Lips or fingertips turning blue, too much sleepiness or confusion": "होंठ या उंगलियों के सिरे नीले पड़ना, बहुत ज़्यादा नींद आना या उलझन होना",
    "More and more swelling of the feet or legs": "पैरों या टाँगों की सूजन का बढ़ते जाना",
    "More phlegm, or phlegm turning yellow or green": "बलगम का बढ़ना, या बलगम का पीला या हरा होना",
    "Not able to pass urine": "पेशाब न कर पाना",
    "Numbness, tingling, blue colour or severe swelling of the operated hand": "ऑपरेशन वाले हाथ में सुन्नपन, झनझनाहट, नीला रंग या बहुत सूजन",
    "Numbness, tingling, blue colour or severe swelling of the operated leg": "ऑपरेशन वाले पैर में सुन्नपन, झनझनाहट, नीला रंग या बहुत सूजन",
    "Operated hand: numbness, tingling, blue colour, severe swelling": "ऑपरेशन वाला हाथ: सुन्नपन, झनझनाहट, नीला रंग, बहुत सूजन",
    "Operated leg: numbness, tingling, blue colour, severe swelling": "ऑपरेशन वाला पैर: सुन्नपन, झनझनाहट, नीला रंग, बहुत सूजन",
    "Pain in the calf or a swollen leg (could be a blood clot in a leg vein)": "पिंडली में दर्द या टाँग में सूजन (पैर की नस में खून का थक्का हो सकता है)",
    "Passing much less urine than usual": "पहले से बहुत कम पेशाब आना",
    "Rash or itching all over the skin": "पूरे शरीर की त्वचा पर दाने या खुजली",
    "Redness, swelling, pus or fluid coming out from the wound": "घाव पर लाली, सूजन, या घाव से मवाद या पानी निकलना",
    "Severe headache, blurred eyesight or pain in the upper belly": "तेज़ सिरदर्द, धुंधला दिखना, या पेट के ऊपरी हिस्से में दर्द",
    "Severe headache, blurred eyesight, pain in the upper belly": "तेज़ सिरदर्द, धुंधला दिखना, पेट के ऊपरी हिस्से में दर्द",
    "Shortness of breath even when resting or lying flat": "आराम करते समय या सीधा लेटने पर भी सांस फूलना",
    "Shortness of breath or trouble breathing": "सांस फूलना या सांस लेने में तकलीफ़",
    "Shortness of breath, trouble breathing": "सांस फूलना, सांस लेने में तकलीफ़",
    "Signs of low sugar (sweating, shaking, confusion): take 3 small spoons of sugar or glucose in water at once and tell the hospital; if very sleepy, give nothing to eat or drink - bring to hospital": "शुगर कम होने के लक्षण (पसीना, कंपकंपी, उलझन): तुरंत पानी में 3 छोटे चम्मच चीनी या ग्लूकोज़ लें और अस्पताल को बताएँ; "
    "अगर बहुत नींद आ रही हो तो मुँह से कुछ भी न दें, सीधे अस्पताल लाएँ",
    "So short of breath that you cannot finish a sentence": "इतनी सांस फूलना कि पूरा वाक्य न बोल पाएँ",
    "Sudden weakness in the face, arm or leg, or unclear speech": "चेहरे, बाँह या टाँग में अचानक कमज़ोरी, या बोली साफ़ न होना",
    "Sudden weakness in the face, arm, leg or unclear speech": "चेहरे, बाँह, टाँग में अचानक कमज़ोरी, या बोली साफ़ न होना",
    "Swelling or bad pain in the scrotum (testicle bag)": "अंडकोष की थैली में सूजन या तेज़ दर्द",
    "Vomiting that does not stop or not able to eat or drink": "उल्टी का न रुकना या कुछ भी खा-पी न पाना",
    "Vomiting that does not stop, not able to eat or drink": "उल्टी का न रुकना, कुछ भी खा-पी न पाना",
    "Vomiting, belly pain, breathing fast or too much sleepiness": "उल्टी, पेट दर्द, तेज़ सांस चलना या बहुत ज़्यादा नींद आना",
    "Vomiting, belly pain, breathing fast, too much sleepiness": "उल्टी, पेट दर्द, तेज़ सांस चलना, बहुत ज़्यादा नींद आना",
    "Weight going up by more than 2 kg in 3 days": "3 दिन में वज़न 2 kg से ज़्यादा बढ़ जाना",
    "Wheezing or shortness of breath not getting better with the reliever inhaler": "आराम देने वाले इनहेलर से भी सीटी जैसी आवाज़ या सांस फूलना ठीक न होना",
    "Wheezing, shortness of breath not getting better with the reliever inhaler": "आराम देने वाले इनहेलर से भी सीटी जैसी आवाज़, सांस फूलना ठीक न होना",
    "Wound redness, swelling, pus or fluid coming out": "घाव पर लाली, सूजन, मवाद या पानी निकलना",
    # wound care
    "After using the toilet, wash the private area with clean water, change the pad every 4-6 hours": "टॉयलेट के बाद गुप्तांग को साफ़ पानी से धोएँ, हर 4-6 घंटे में पैड बदलें",
    "After using the toilet, wash the private area with clean water; change the pad every 4-6 hours": "टॉयलेट के बाद गुप्तांग को साफ़ पानी से धोएँ; हर 4-6 घंटे में पैड बदलें",
    "Do not open the dressing; it will be changed at your check-up": "पट्टी न खोलें; जाँच के समय इसे बदला जाएगा",
    "Do not put oil, turmeric (haldi) or powder on the wound": "घाव पर तेल, हल्दी या पाउडर न लगाएँ",
    "Keep the plaster dry and do not push anything under it": "प्लास्टर को सूखा रखें और उसके अंदर कुछ भी न डालें",
    "Keep the wound clean and dry": "घाव को साफ़ और सूखा रखें",
    "Sit in a tub of warm water twice a day for 1 week": "1 हफ़्ते तक दिन में दो बार गुनगुने पानी के टब में बैठें",
    "You may bathe after 48 hours - gently dry the wound by patting with a clean cloth": "48 घंटे बाद नहा सकते हैं; घाव को साफ़ कपड़े से हल्के-हल्के थपथपाकर सुखाएँ",
    "You may bathe after 48 hours; gently dry the wound by patting with a clean cloth": "48 घंटे बाद नहा सकते हैं; घाव को साफ़ कपड़े से हल्के-हल्के थपथपाकर सुखाएँ",
}
ADVICE_HI = {key(k): v for k, v in _ADVICE.items()}
# Hindi a named reviewer typed in the app for a sentence that was kept in English (key(sentence) -> Hindi).
# Filled only by the app from outputs/hindi_memory.json; empty in the command-line run, so the submission
# never depends on it.
LEARNED: dict[str, str] = {}

# ----------------------------------------------------------------------------------------------- diagnosis
SIDE = {"right": "दाएँ", "left": "बाएँ"}
SIDE_F = {"right": "दाईं", "left": "बाईं"}
WALL = {"anterior": "आगे की", "inferior": "नीचे की", "lateral": "बगल की"}
LOBE = {"lower": "निचले", "middle": "बीच के", "upper": "ऊपरी"}
DATE = r"(\d{4}-\d{2}-\d{2})"  # dates are converted to ISO before the rules run


def _side(m: re.Match, g: int = 1, fem: bool = False) -> str:
    return (SIDE_F if fem else SIDE)[m.group(g).lower()]


DIAG_RULES: list[tuple[str, object]] = [
    (r"Hypothyroidism", "थायरॉइड की कमी (हाइपोथायरॉइडिज़्म)"),
    (r"\s*\(on treatment\)", " (इलाज चल रहा है)"),
    (
        r"Acute decompensated heart failure \(HFrEF, (?:LV)?EF (\d+)%\)",
        r"दिल की कमज़ोरी (हार्ट फ़ेल्योर) का अचानक बढ़ना, दिल कम पंप कर रहा है (पंपिंग \1%)",
    ),
    (r"COPD with acute exacerbation|Acute exacerbation of COPD", "COPD (फेफड़ों की पुरानी बीमारी) का अचानक बढ़ना"),
    (r"Systemic hypertension", "हाई ब्लड प्रेशर"),
    (r"Dyslipidaemia", "खून में चर्बी (कोलेस्ट्रॉल) बढ़ी हुई"),
    (r"Type (\d) diabetes mellitus", r"टाइप \1 डायबिटीज़ (शुगर)"),
    (r"\s*-\s*uncontrolled", " - काबू में नहीं"),
    (
        r"\s*-\s*secondary OHA failure, initiated on insulin",
        " - शुगर की गोलियाँ अब काम नहीं कर रहीं, इसलिए इंसुलिन शुरू की गई",
    ),
    (r"\s*\(ketosis-prone\)", " (खून में कीटोन/एसिड बनने का खतरा)"),
    (
        r"Diabetic ketoacidosis \(moderate\)\s*-\s*resolved",
        "शुगर बहुत बढ़ने से खून में एसिड बनना (डीकेए, मध्यम) - अब ठीक",
    ),
    (
        r"Acute decompensated heart failure \(HFrEF\)",
        "दिल की कमज़ोरी (हार्ट फ़ेल्योर) का अचानक बढ़ना, दिल कम पंप कर रहा है",
    ),
    (
        r"Ischaemic cardiomyopathy, LVEF (\d+)%",
        r"दिल की नसों की बीमारी से दिल की मांसपेशी कमज़ोर; दिल की पंपिंग \1%",
    ),
    (r"Dilated cardiomyopathy, LVEF (\d+)%", r"दिल फैलकर कमज़ोर होना; दिल की पंपिंग \1%"),
    (r"Acute coronary syndrome\s*-\s*NSTEMI", "दिल का दौरा (एनस्टेमी, खून की जाँच और ECG से पता चला)"),
    (
        r"Acute coronary syndrome\s*-\s*(Anterior|Inferior|Lateral) wall STEMI",
        lambda m: f"बड़ा दिल का दौरा (दिल की {WALL[m.group(1).lower()]} दीवार)",
    ),
    (
        r"CAD\s*-\s*SVD; s/p (primary )?PCI with (\d+) DES to (LAD|RCA|LCx)",
        lambda m: (
            f"दिल की एक नस में रुकावट; {'तुरंत ' if m.group(1) else ''}एंजियोप्लास्टी से "
            f"{m.group(2)} स्टेंट डाला गया ({m.group(3)} नस में)"
        ),
    ),
    (
        r"Atrial fibrillation with fast ventricular rate \(non-valvular\)",
        "दिल की तेज़ और अनियमित धड़कन (एट्रियल फ़िब्रिलेशन), वाल्व की बीमारी के बिना",
    ),
    (r"Atrial fibrillation with fast ventricular rate", "दिल की तेज़ और अनियमित धड़कन (एट्रियल फ़िब्रिलेशन)"),
    (
        r"Rheumatic heart disease\s*-\s*moderate mitral stenosis",
        "रूमेटिक बुखार से दिल के वाल्व की बीमारी - माइट्रल वाल्व मध्यम रूप से सिकुड़ा हुआ",
    ),
    (r"Symptomatic cholelithiasis", "पित्त की थैली में पथरी, जिससे तकलीफ़ थी"),
    (
        r"s/p Laparoscopic cholecystectomy \(" + DATE + r"\)",
        r"दूरबीन (लैप्रोस्कोपी) से पित्त की थैली निकाली गई (\1)",
    ),
    (r"Acute appendicitis with localised perforation", "अपेंडिक्स में सूजन, और उसमें छोटा छेद"),
    (r"Acute appendicitis", "अपेंडिक्स में अचानक सूजन (अपेंडिसाइटिस)"),
    (r"s/p Laparoscopic appendicectomy \(" + DATE + r"\)", r"दूरबीन से अपेंडिक्स निकाला गया (\1)"),
    (r"s/p Open appendicectomy \(" + DATE + r"\)", r"चीरा लगाकर अपेंडिक्स निकाला गया (\1)"),
    (
        r"(Left|Right) inguinal hernia \((direct|indirect), reducible\)",
        lambda m: (
            f"{_side(m, fem=True)} तरफ़ जाँघ के जोड़ के पास हर्निया "
            f"({'डायरेक्ट' if m.group(2).lower() == 'direct' else 'इनडायरेक्ट'}, अंदर दबाने पर चला जाने वाला)"
        ),
    ),
    (
        r"s/p Lichtenstein tension-free mesh hernioplasty \(" + DATE + r"\)",
        r"हर्निया का ऑपरेशन, जाली (मेश) लगाकर (\1)",
    ),
    (r"s/p Laparoscopic TEP mesh repair \(" + DATE + r"\)", r"दूरबीन से हर्निया का ऑपरेशन, जाली (मेश) लगाकर (\1)"),
    (r"Acute exacerbation of COPD \(infective\)", "COPD (फेफड़ों की पुरानी बीमारी) का संक्रमण से अचानक बढ़ना"),
    (r"Acute severe asthma \(exacerbation of bronchial asthma\)", "दमे (अस्थमा) का गंभीर दौरा"),
    (
        r"Pulmonary tuberculosis\s*-\s*new, microbiologically confirmed \(drug-sensitive\)",
        "फेफड़ों की TB - नई, जाँच से पक्की; आम TB दवाओं से ठीक होने वाली",
    ),
    (
        r"Community-acquired pneumonia \(right middle lobe\)",
        "निमोनिया (फेफड़े का संक्रमण), दाएँ फेफड़े के बीच के हिस्से में",
    ),
    (
        r"Community-acquired pneumonia \((left|right) (lower|upper) lobe\)",
        lambda m: f"निमोनिया (फेफड़े का संक्रमण), {_side(m)} फेफड़े के {LOBE[m.group(2).lower()]} हिस्से में",
    ),
    (r"\s*-\s*CURB-(\d+) score (\d+)", r" - गंभीरता स्कोर (CURB-\1): \2"),
    (r"Acute pyelonephritis \(UTI\)", "गुर्दे तक पहुँचा पेशाब का संक्रमण (पायलोनेफ्राइटिस)"),
    (r"BPH", "प्रोस्टेट का बढ़ना"),
    (r"Primary open-angle glaucoma", "काला मोतिया (ग्लूकोमा)"),
    (r"Cellulitis (left|right) foot", lambda m: f"{_side(m)} पैर की त्वचा में संक्रमण (सेल्युलाइटिस)"),
    (
        r"Primary osteoarthritis (left|right) knee \(KL grade (\d)\)",
        lambda m: f"{_side(m)} घुटने का घिसना (ऑस्टियोआर्थराइटिस), ग्रेड {m.group(2)}",
    ),
    (r"s/p (Left|Right) TKR \(" + DATE + r"\)", lambda m: f"{_side(m)} घुटने का जोड़ बदला गया ({m.group(2)})"),
    (
        r"(?:Status post|s/p) (left|right) (?:total knee replacement|TKR) \((?:done on )?" + DATE + r"\)",
        lambda m: f"{_side(m)} घुटने का जोड़ बदला गया ({m.group(2)})",
    ),
    (
        r"(?:(Severe|Moderate|Mild) )?(?:primary )?osteoarthritis (?:of )?(?:the )?(left|right) knee",
        lambda m: (
            f"{_side(m, 2)} घुटने का "
            f"{ {'severe': 'गंभीर ', 'moderate': 'मध्यम ', 'mild': 'हल्का '}.get((m.group(1) or '').lower(), '') }"
            "घिसना (ऑस्टियोआर्थराइटिस)"
        ),
    ),
    (
        r"Intertrochanteric fracture (left|right) femur",
        lambda m: f"{_side(m, fem=True)} जाँघ की हड्डी कूल्हे के पास टूटना",
    ),
    (
        r"s/p Closed reduction and PFN fixation \(" + DATE + r"\)",
        r"हड्डी को बिना चीरे के बैठाकर अंदर कील (PFN) से जोड़ा गया (\1)",
    ),
    (
        r"Closed bimalleolar fracture (left|right) ankle",
        lambda m: f"{_side(m)} टखने की दोनों तरफ़ की हड्डी टूटना (त्वचा पर घाव नहीं)",
    ),
    (
        r"Closed fracture distal end (left|right) radius",
        lambda m: f"{_side(m, fem=True)} कलाई के पास बाँह की हड्डी (रेडियस) टूटना (त्वचा पर घाव नहीं)",
    ),
    (
        r"s/p ORIF with plating and malleolar screw \(" + DATE + r"\)",
        r"ऑपरेशन करके हड्डी को प्लेट और पेंच से जोड़ा गया (\1)",
    ),
    (
        r"s/p ORIF with volar locking plate \(" + DATE + r"\)",
        r"ऑपरेशन करके कलाई की हड्डी को प्लेट से जोड़ा गया (\1)",
    ),
    (r"G(\d)P(\d)L(\d)", r"गर्भ \1, प्रसव \2, जीवित बच्चे \3"),
    (
        r"Pre-eclampsia with severe features at (\d+) wks",
        r"गंभीर प्री-एक्लेम्पसिया (गर्भावस्था में बहुत बढ़ा ब्लड प्रेशर), \1 हफ़्ते पर",
    ),
    (r"FTNVD with RMLE on " + DATE, r"पूरे समय पर सामान्य प्रसव, छोटे कट और टाँकों के साथ (\1 को)"),
    (r"FTNVD on " + DATE, r"पूरे समय पर सामान्य प्रसव (\1 को)"),
    (r"Delivered by induced vaginal delivery \(NVD\) on " + DATE, r"दर्द शुरू करवाकर सामान्य प्रसव हुआ (\1 को)"),
    (r"Delivered by NVD on " + DATE, r"सामान्य प्रसव हुआ (\1 को)"),
    (
        r"Delivered by (Emergency|elective) LSCS on " + DATE,
        lambda m: (
            f"{'इमरजेंसी में' if m.group(1).lower() == 'emergency' else 'पहले से तय'} "
            f"सिज़ेरियन ऑपरेशन (LSCS) से प्रसव ({m.group(2)} को)"
        ),
    ),
    (
        r"Emergency LSCS for fetal distress on " + DATE,
        r"बच्चे को तकलीफ़ होने के कारण इमरजेंसी में सिज़ेरियन ऑपरेशन (LSCS) (\1 को)",
    ),
    (
        r"Emergency LSCS for non-progress of labour on " + DATE,
        r"प्रसव आगे न बढ़ने के कारण इमरजेंसी में सिज़ेरियन ऑपरेशन (LSCS) (\1 को)",
    ),
    (
        r"Emergency LSCS for breech presentation in labour on " + DATE,
        r"बच्चा उल्टा (पैर नीचे) होने के कारण इमरजेंसी में सिज़ेरियन ऑपरेशन (LSCS) (\1 को)",
    ),
    (
        r"Emergency LSCS for previous LSCS with scar tenderness on " + DATE,
        r"पिछले सिज़ेरियन के निशान में दर्द के कारण इमरजेंसी में सिज़ेरियन ऑपरेशन (LSCS) (\1 को)",
    ),
    (r"GDM on metformin", "गर्भावस्था की डायबिटीज़, Metformin पर"),
    (r"GDM on insulin", "गर्भावस्था की डायबिटीज़, इंसुलिन पर"),
]
DIAG_COMPILED = [(re.compile(p, re.I), r) for p, r in DIAG_RULES]


# meaning in brackets after the first use of these words in a Hindi visit line (English: plain_en.EXTRA_GLOSS)
GLOSS_HI = {
    "OPD": "जाँच के लिए आने वाला क्लिनिक",
    "HbA1c": "पिछले तीन महीने की औसत शुगर",
}

# units and medicine forms used in the plan, explained once at the end (English: plain_en.short_words)
SHORT_WORDS_TITLE = "ऊपर लिखे छोटे शब्दों का मतलब"
SHORT_WORDS = {
    "Cap.": "कैप्सूल",
    "E/D": "आँख में डालने की दवा",
    "FDC": "एक गोली में कई दवाएँ",
    "MDI": "पफ़ वाला इनहेलर",
    "Oint.": "मलहम (क्रीम)",
    "Rotacap": "मशीन से साँस में लेने वाला कैप्सूल; इसे निगलें नहीं",
    "SR": "दिन भर धीरे-धीरे असर करने वाली दवा",
    "Syp.": "सिरप (पीने वाली दवा)",
    "Tab.": "गोली",
    "XL": "दिन भर धीरे-धीरे असर करने वाली दवा",
    "cm2": "जगह का नाप",
    "cumm": "खून की कोशिकाओं की गिनती की इकाई",
    "deg": "डिग्री (मोड़ने का कोण)",
    "g/dl": "हीमोग्लोबिन की इकाई",
    "L/min": "पीक फ़्लो (साँस की ताकत) की इकाई",
    "lakh/cumm": "प्लेटलेट गिनती की इकाई",
    "IU": "यूनिट (दवा की मात्रा)",
    "mcg": "माइक्रोग्राम (दवा की बहुत छोटी मात्रा)",
    "mEq/L": "खून में नमक (साल्ट) की इकाई",
    "mg": "मिलीग्राम (दवा की मात्रा)",
    "mg/dl": "ब्लड शुगर और दूसरी खून की जाँचों की इकाई",
    "mg/L": "CRP जाँच की इकाई",
    "mIU/L": "थायराइड जाँच की इकाई",
    "ml": "मिलीलीटर (तरल का नाप)",
    "ml/min": "गुर्दे (किडनी) की छनाई की इकाई",
    "mmHg": "ब्लड प्रेशर की इकाई",
    "ng/ml": "ट्रोपोनिन जाँच की इकाई",
    "pg/ml": "NT-proBNP जाँच की इकाई",
    "tsp": "छोटा चम्मच",
    "U/L": "लिवर एंजाइम की इकाई",
}

# safety lines (audit 2026-12-16); English: writer_en.do_not_line / writer_en.TAPER_UNCLEAR
DO_NOT_TAKE = "{name} न लें। इसे दोबारा लेने से पहले अपने डॉक्टर से पूछें।"
TAPER_UNCLEAR = (
    "खुराक घटाने का पूरा प्लान पढ़ा नहीं जा सका: अपनी डिस्चार्ज समरी में लिखा प्लान मानें और खुराक बदलने से "
    "पहले अपने डॉक्टर से पूछें।"
)
