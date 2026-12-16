"""Plain-English rewording of advice, diagnosis and follow-up lines (deterministic rules, no model).

Two layers, both general:
1. PHRASE_RULES: ordered (pattern, replacement) pairs that swap medical wording for everyday words
   ('breathlessness' -> 'shortness of breath', 'diet' -> 'food', ' / ' -> ', ').  Each rule is a phrase
   pattern, never a whole source sentence; the meaning of the line must stay the same.
2. Glossary expansion: an abbreviation from the official glossary gets its plain meaning in brackets
   the first time it appears in a line ('LSCS' -> 'LSCS (caesarean operation)').

Safety: a replacement or expansion that would bring in a drug name is never used (no invented drug in
the text), and numbers are never created: every digit in the output already exists in the input line.
"""

from __future__ import annotations

import re
from functools import lru_cache

from . import reference

# --- 1. phrase rules (applied in order, case-insensitive; '•' bullets were removed before) -----------
PHRASE_RULES: list[tuple[str, str]] = [
    # warning signs
    (r"\bfever\s*(?:>|above)\s*(?=\d+(?:\.\d+)?\s*F\b)", "fever higher than "),
    (r"\bhigh[- ]grade fever\b", "high fever"),
    (r"\bbreathlessness\b", "shortness of breath"),
    (r"\b(?:difficulty|trouble) in breathing\b", "trouble breathing"),
    (r"\bbreathless\b", "short of breath"),
    (
        r"\bpalpitations\s*(?:-|\()\s*fast\s*(?:/|or)\s*irregular heart ?beat\)?",
        "heart beating fast or unevenly",
    ),
    (r"\bwound site\b", "wound"),
    (r"\bdischarge from the wound\b", "fluid coming out of the wound"),
    (r"\bpus or discharge\b", "pus or fluid coming out"),
    (r"\bdressing soakage\b|\bsoakage of dressing\b", "dressing getting soaked"),
    (r"\bburning micturition\s*/\s*pain while passing urine\b", "burning or pain while passing urine"),
    (r"\bburning micturition\b", "burning while passing urine"),
    (r"\bLOC\b", "passing out"),
    (r"\b(?:inability|unable) to pass urine\b", "not able to pass urine"),
    (
        r"\burine output markedly reduced\b|\bmarked decrease in urine output\b",
        "passing much less urine than usual",
    ),
    (r"\bpersistent vomiting\b", "vomiting that does not stop"),
    (r"\bnot able to take orally\b|\bunable to take food and fluids orally\b", "not able to eat or drink"),
    (r"\babdominal distension\b|\bdistension of abdomen\b", "belly swelling up"),
    (r"\bwith no passage of stool or gas\b", ", not passing stool or gas"),
    (r"\bno passage of stool or gas\b|\bnot passing stools\s*/\s*flatus\b", "not passing stool or gas"),
    (
        r"\bsevere\s*/\s*increasing abdominal pain\b|\bsevere or increasing pain in abdomen\b",
        "belly pain that is severe or getting worse",
    ),
    (r"\bpain abdomen\b|\bpain in abdomen\b|\babdominal pain\b", "belly pain"),
    (r"\bepigastric pain\b|\bpain in upper abdomen\b", "pain in the upper belly"),
    (r"\babdomen\b", "belly"),
    (r"\bblurring of vision\b|\bblurred vision\b", "blurred eyesight"),
    (r"\bdifficulty in (?:distinguishing colours|telling colours apart)\b", "trouble telling colours apart"),
    (r"\bconvulsions\s*(?:/|or)\s*seizures\b|\bfits \(convulsions\)", "fits (seizures)"),
    (r"\bconvulsions\b", "fits"),
    (r"\bgiddiness\b", "dizziness"),
    (r"\bloss of consciousness\b", "passing out"),
    (
        r"\bgeneralised skin rash\s*(?:/|or)\s*itching\b|\bskin rash or itching all over the body\b",
        "rash or itching all over the skin",
    ),
    (
        r"\bincreasing pedal oedema \(swelling of feet\s*/\s*legs\)|\bincreasing swelling of feet or legs\b",
        "more and more swelling of the feet or legs",
    ),
    (r"\bpedal oedema\b", "swelling of the feet"),
    (r"\bat rest\s*(?:/|or)\s*on lying (?:down )?flat\b", "even when resting or lying flat"),
    (r"\bweight gain of more than\b|\bwt gain >\s*", "weight going up by more than "),
    (r"\bweight going up by more than (\d)", r"weight going up by more than \1"),
    (r"\bhaemoptysis \(coughing out blood\)|\bcoughing up blood\b", "blood in your cough"),
    (
        r"\bincrease in sputum quantity or change to yellow/green colour\b|"
        r"\bincreased sputum\s*/\s*sputum turning yellow or green\b",
        "more phlegm, or phlegm turning yellow or green",
    ),
    (r"\bsputum\b", "phlegm"),
    (r"\bbluish lips\s*(?:/|or)\s*fingertips\b", "lips or fingertips turning blue"),
    (r"\bdrowsiness\b", "too much sleepiness"),
    (r"\bdrowsy\b", "very sleepy"),
    (r"\brapid breathing\b|\bfast breathing\b", "breathing fast"),
    (
        r"\btoo breathless to complete sentences\b|\bunable to speak full sentences due to breathlessness\b",
        "so short of breath that you cannot finish a sentence",
    ),
    (r"\bwheeze\b", "wheezing"),
    (
        r"\bnot (?:settling with|relieved by) the reliever inhaler\b|\bnot settling with reliever inhaler\b",
        "not getting better with the reliever inhaler",
    ),
    (r"\bslurring of speech\b|\bslurred speech\b", "unclear speech"),
    (r"\bsudden weakness of\b", "sudden weakness in the"),
    (
        r"\bcalf pain\s*/\s*leg swelling\s*-\s*\?\s*DVT \(clot in leg vein\)|"
        r"\bpain in the calf or swelling of the leg \(possible DVT - clot in leg vein\)",
        "pain in the calf or a swollen leg (could be a blood clot in a leg vein)",
    ),
    (r"\bbluish (?:discolouration|colour)\b", "blue colour"),
    (r"\b(operated (?:hand|leg))\s*-\s*", r"\1: "),
    (
        r"\byellow discolouration of eyes or urine\b|\byellowish eyes\s*/\s*urine \(jaundice\)",
        "eyes or urine turning yellow (jaundice)",
    ),
    (r"\byellowish skin\b|\byellow skin\b", "skin turning yellow"),
    (r"\blethargy\b|\bvery sleepy\b", "unusually sleepy"),
    (r"\bpoor feeding\b|\bnot feeding well\b", "not feeding well"),
    (
        r"\bexcessive PV bleeding \(> 1 pad soaked per hour\)|"
        r"\bheavy bleeding per vaginum \(soaking more than 1 pad in an hour\)",
        "heavy bleeding from the vagina (more than 1 pad soaked in an hour)",
    ),
    (r"\bfoul[- ]smelling\b", "bad-smelling"),
    (r"\blochia\s*/\s*vaginal discharge\b", "discharge from the vagina"),
    (r"\bvaginal discharge\b", "discharge from the vagina"),
    (
        r"\bbreast\s*-\s*painful red hard swelling with fever\b|\bpainful, red, hard swelling of the breast with fever\b",
        "a painful, red, hard lump in the breast with fever",
    ),
    (r"\bpersistent low mood\b|\bfeeling low\b", "feeling sad"),
    (r"\binsomnia\b|\bunable to sleep\b", "not able to sleep"),
    (r"\bharming self\b", "hurting yourself"),
    (
        r"\bscrotal swelling\s*/\s*severe scrotal pain\b|\bswelling or severe pain in the scrotum\b",
        "swelling or bad pain in the scrotum (testicle bag)",
    ),
    (
        r"\brecurrence of fever\s*/\s*fever > 3 days after discharge\b|"
        r"\bfever recurring, or persisting for more than 3 days after discharge\b",
        "fever that comes back, or lasts more than 3 days after going home",
    ),
    (r"\bhigh fever with chills\b", "high fever with shivering"),
    (
        r"\bchest pain\s*(?:/|,)\s*heaviness\s*(?:/|or)\s*sweating\b",
        "chest pain, chest heaviness or sweating",
    ),
    (
        r"\bchest pain not relieved after 3 SL tablets taken 5 min apart\b|"
        r"\bchest pain persisting after 3 doses of SL tablet \(5 min apart\)",
        "chest pain that has not gone after 3 tablets under the tongue, taken 5 minutes apart",
    ),
    (r"\bany bleeding\s*-\s*gums\b", "bleeding from anywhere: gums"),
    (r"\bbleeding from any site \(gums\b", "bleeding from anywhere (gums"),
    (r"\bblack or red stools\b", "black or red stool"),
    (r"\bvomiting blood\b|\bblood vomiting\b", "blood in vomit"),
    (
        r"\bsugar\s*>\s*300 mg/dl on 2 readings\b|\bblood sugar above 300 mg/dl on two readings\b",
        "blood sugar higher than 300 mg/dl two times",
    ),
    (
        r"\bhome BP\s*>=\s*150/100 mmHg\b|\bBP 150/100 mmHg or higher on home check\b",
        "blood pressure of 150/100 or more when checked at home",
    ),
    (
        r"\bhypoglycaemia\s*-\s*sweating\s*/\s*tremors\s*/\s*confusion\b|"
        r"\blow sugar symptoms \(sweating, shakiness, confusion\)",
        "signs of low sugar (sweating, shaking, confusion)",
    ),
    (
        r"3 tsp glucose or sugar in water immediately and report\b|"
        r"take 3 tsp sugar or glucose in water at once and report\b",
        "take 3 small spoons of sugar or glucose in water at once and tell the hospital",
    ),
    (r"\bnothing orally\b|\bgive nothing by mouth\b", "give nothing to eat or drink"),
    (
        r"\bjaundice\s*/\s*repeated vomiting\s*/\s*loss of appetite: stop ATT and report immediately\b|"
        r"\byellow eyes or urine, repeated vomiting or loss of appetite - stop TB tablets and report immediately\b",
        "eyes or urine turning yellow, vomiting again and again, or not feeling like eating: "
        "stop the TB medicines and come to the hospital at once",
    ),
    # diet
    (r"\bnormal diet as tolerated\b", "eat your normal food, as much as you are comfortable with"),
    (r"\bas tolerated\b", "as much as you are comfortable with"),
    (r"\bdiabetic diet\s*-\s*avoid\b|\bDM diet: no\b", "food for diabetes: no"),
    (r"\bfruit juices?\b", "fruit juice"),
    (
        r"\blow salt diet\s*-\s*less than 5 g salt per day\b|\bsalt\s*<\s*5 g/day\b",
        "less than 5 g of salt a day",
    ),
    (r"\bpickles?\s*(?:,|/)\s*papad\s*(?:,|/)\s*namkeen\b", "pickle, papad or namkeen"),
    (r"\bavoid pickle\b|\bno pickle\b", "no pickle"),
    (
        r"\b(?:heart[- ]healthy diet)\s*(?:-|:)\s*(?:more )?vegetables, fruits(?: and|,) whole grains\b",
        "food that is good for the heart: lots of vegetables, fruit and whole grains",
    ),
    (r"\bfried food\s*/\s*excess oil\b|\bfried food and excess oil\b", "fried food or too much oil"),
    (r"\bhigh[- ]fibre diet\b", "food with lots of fibre"),
    (r"\bto avoid constipation\b|\(avoid constipation\)", "so that you do not get constipated"),
    (r"\bhigh[- ]protein(?: nutritious)? diet\b", "food with plenty of protein"),
    (r"\bfor healing\b", "to help healing"),
    (r"\blow[- ]fat diet\b", "low-fat food"),
    (r"\bfried\s*(?:and|/)\s*oily food\b", "fried or oily food"),
    (r"\bnutritious diet\b", "healthy food"),
    (r"\bextra meal daily\b|\b1 extra meal a day\b", "1 extra meal every day"),
    (r"\bplenty of (?:oral )?fluids\b", "plenty to drink"),
    (
        r"\badequate oral fluids\s*-\s*2 to 3 litres per day\b|\boral fluids 2-3 L/day\b",
        "drink 2 to 3 litres of fluids a day",
    ),
    (
        r"\bfluid restriction\s*-\s*not more than 1\.5 L/day\b|\btotal fluids max 1\.5 litres/day\b",
        "drink no more than 1.5 litres of fluids a day in total",
    ),
    (
        r"\bincluding water, tea, milk, dal\b|\(incl\. water\s*/\s*tea\s*/\s*milk\s*/\s*dal\)",
        "(count water, tea, milk and dal)",
    ),
    (r"\bsoft, easily digestible diet\b|\bsoft diet\b", "soft food that is easy to digest"),
    (r"\bthen normal diet\b", "then your normal food"),
    (r"\bsmall,? frequent meals\b", "eat small meals often"),
    (r"\bdo not skip (?:any )?meals?\b", "never miss a meal"),
    (r"\bavoid alcohol completely\b|\bstrictly no alcohol\b", "do not drink any alcohol"),
    (r"\bmaintain healthy body weight\b|\bkeep a healthy weight\b", "keep your weight healthy"),
    (r"\bavoid sugar and sweets\b|\bno sugar\s*/\s*sweets\b", "no sugar or sweets"),
    (r"\bdiet\b", "food"),
    # activity
    (r"\badequate rest\b", "take enough rest"),
    (r"\blight household work\b", "light housework"),
    (r"\bavoid driving\b|\bno driving\b", "do not drive"),
    (r"\bavoid lifting weight >\s*", "do not lift more than "),
    (r"\bno heavy lifting \(more than (\d+ kg)\)", r"do not lift more than \1"),
    (r"\bcan resume office work\b|\bmay resume desk work\b", "you may go back to office (desk) work"),
    (r"\bearly ambulation\s*-\s*", ""),
    (r"\bgradual(?:ly)? increase(?: in)? walking\b", "slowly walk a little more each day"),
    (
        r"\bdeep breathing exercises\s*-?\s*10 (?:breaths|times) every hour (?:when|while) awake\b",
        "take 10 deep breaths every hour while you are awake",
    ),
    (
        r"\bavoid triggers\s*-\s*dust\s*/\s*smoke\s*/\s*cold air\b|\bavoid dust, smoke and cold air \(asthma triggers\)",
        "keep away from dust, smoke and cold air (they can start an asthma attack)",
    ),
    (
        r"\bavoid exposure to chulha \(wood/cow-dung\) smoke and dust\b|\bno exposure to biomass \(chulha\) smoke\s*/\s*dust\b",
        "keep away from smoke of a wood or cow-dung stove (chulha) and dust",
    ),
    (r"\bpursed[- ]lip breathing\b", "breathe out slowly through lips pressed together"),
    (r"\bdaily walk(?:ing)?\b", "walk every day"),
    (
        r"\bsplint wound with pillow on coughing\s*/\s*sneezing\b|"
        r"\bsupport the wound with a pillow while coughing or sneezing\b",
        "hold a pillow against the wound when you cough or sneeze",
    ),
    (r"\bavoid straining\b", "do not strain"),
    (
        r"\bkeep hand elevated above heart level\b|\blimb elevation \(hand above heart level\)",
        "keep the hand raised higher than your heart",
    ),
    (r"\bmove fingers frequently\b|\bactive finger movements\b", "move your fingers often"),
    (
        r"\bkeep the leg elevated on pillows while resting\b|\bleg elevation on pillows at rest\b",
        "rest with the leg raised on pillows",
    ),
    (r"\bmove toes frequently\b|\bactive toe movements\b", "move your toes often"),
    (
        r"\bpelvic floor \(kegel\) exercises daily\b|\bkegel's exercises daily\b",
        "do pelvic floor (Kegel) exercises every day",
    ),
    (
        r"\bknee ROM \+ quadriceps exercises as taught by physio\b|"
        r"\bknee bending and quadriceps exercises as taught by physiotherapist\b",
        "do the knee bending and thigh muscle exercises the physiotherapist showed you",
    ),
    (
        r"\blevel-ground walking 10-15 min BD x first 2 weeks\b|"
        r"\bwalk 10-15 min twice daily on level ground for first 2 weeks\b",
        "for the first 2 weeks, walk on flat ground for 10-15 minutes twice a day",
    ),
    (r"\bavoid repeated stair climbing\b|\bavoid climbing many stairs\b", "do not climb many stairs"),
    (
        r"\bavoid squatting and sitting cross-legged\b|\bno squatting\s*/\s*cross-legged sitting\b",
        "do not squat or sit cross-legged",
    ),
    (r"\buse western toilet\b|\bwestern toilet only\b", "use only a western (sitting) toilet"),
    (
        r"\bmobilise with walker\s*-\s*FWB as tolerated\b|\bwalk with walker support; full weight bearing as tolerated\b",
        "walk with a walker; you can put full weight on the leg as much as you are comfortable with",
    ),
    (
        r"\bNWB operated limb \(walker\s*/\s*crutches\)|\bstrict non-weight bearing on operated leg; use walker or crutches\b",
        "put no weight at all on the operated leg; use a walker or crutches",
    ),
    (
        r"\bwalker-assisted mobilisation\s*-\s*PWB \(toe touch\) on operated limb\b|"
        r"\bwalk with walker; partial \(toe-touch\) weight bearing on operated leg\b",
        "walk with a walker; let only your toes touch the ground on the operated leg",
    ),
    (
        r"\bwalk in the house several times a day\b|\bwalk around the house several times a day\b",
        "walk around the house many times a day",
    ),
    # wound care
    (r"\bkeep (?:the )?wound(?: site)? clean and dry\b", "keep the wound clean and dry"),
    (r"\bbath allowed after 48 h\b|\bmay bathe after 48 hours\b", "you may bathe after 48 hours"),
    (
        r"\bpat (?:the )?wound dry with (?:a )?clean cloth\b",
        "gently dry the wound by patting with a clean cloth",
    ),
    (
        r"\bdo not apply oil, turmeric or powder on the wound\b|\bnothing \(oil\s*/\s*haldi\s*/\s*powder\) to be applied on wound\b",
        "do not put oil, turmeric (haldi) or powder on the wound",
    ),
    (
        r"\bdo not remove the dressing; it will be changed at review\b|\bdressing not to be opened\s*-\s*will be changed at review\b",
        "do not open the dressing; it will be changed at your check-up",
    ),
    (
        r"\bkeep the plaster slab dry; do not insert anything under it\b|"
        r"\bslab to be kept dry\s*-\s*nothing to be inserted under slab\b",
        "keep the plaster dry and do not push anything under it",
    ),
    (
        r"\bperineal (?:care|hygiene)\s*(?::|-)\s*wash with clean water after toilet\b",
        "after using the toilet, wash the private area with clean water",
    ),
    (r"\bchange pads? (?:every )?4-6 hour(?:ly|s)\b", "change the pad every 4-6 hours"),
    (
        r"\bsitz bath \(warm water\) twice daily for 1 week\b|\bwarm sitz bath BD x 1 week\b",
        "sit in a tub of warm water twice a day for 1 week",
    ),
    # other advice
    (
        r"\balways carry sugar or glucose with you\b|\bcarry glucose\s*/\s*sugar at all times\b",
        "always keep sugar or glucose with you",
    ),
    (
        r"\bavoid OTC painkillers \(NSAIDs\) without medical advice\b|"
        r"\bdo not take painkillers from the chemist without doctor's advice\b",
        "do not buy painkillers from the chemist unless a doctor tells you to",
    ),
    (
        r"\bbaby's immunisation as per the card given\b|\bimmunisation of baby as per schedule card\b",
        "get the baby's vaccines on the dates in the vaccine card",
    ),
    (
        r"\bcheck BP at home twice daily and maintain a chart\b|\bhome BP monitoring BD\s*-\s*keep chart\b",
        "check your blood pressure at home twice a day and write it in a chart",
    ),
    (
        r"\bcheck blood sugar 4 times a day \(before meals and at bedtime\) and maintain a chart\b",
        "check your blood sugar 4 times a day (before meals and at bedtime) and write it in a chart",
    ),
    (
        r"\bSMBG QID \(pre-meals \+ bedtime\)\s*-\s*maintain sugar chart\b",
        "check your own blood sugar four times a day (before meals and at bedtime) and write it in a sugar chart",
    ),
    (
        r"\bcheck fasting and post-meal blood sugar at home twice a week and keep a record\b|"
        r"\bSMBG\s*-\s*FBS & PPBS twice weekly, maintain diary\b",
        "check your sugar at home twice a week, before eating and after a meal, and write it down",
    ),
    (
        r"\bcheck weight every morning and keep a record\b|\bdaily morning weight\s*-\s*maintain record\b",
        "weigh yourself every morning and write it down",
    ),
    (
        r"\bchest pain\s*-\s*sit, 1 tab SL; repeat q5min up to 3 tabs\b|"
        r"\bfor chest pain: sit down, put 1 SL tablet under tongue; may repeat every 5 min, max 3 tablets\b",
        "if you get chest pain: sit down and put 1 tablet under your tongue; you may repeat it every "
        "5 minutes, but not more than 3 tablets",
    ),
    (
        r"\bcontraception to be discussed at postnatal visit; spacing of at least 2 years advised\b|"
        r"\bfamily planning counselling at PNC visit\s*-\s*spacing >= 2 years\b",
        "talk about family planning at your check-up after delivery; wait at least 2 years before the next baby",
    ),
    (
        r"\bcough hygiene\s*-\s*cover mouth, sputum in covered container, ventilated room\b|"
        r"\bcover mouth while coughing; spit sputum into a covered container; keep room well ventilated\b",
        "cover your mouth when you cough, spit phlegm into a closed container, and keep the room airy",
    ),
    (
        r"\bcryotherapy \(ice\) 15-20 min TDS-QID over knee\b",
        "put an ice pack (cold pack) on the knee for 15-20 minutes, three or four times a day",
    ),
    (
        r"\bice pack over the knee for 15-20 min, 3-4 times a day\b",
        "put an ice pack on the knee for 15-20 minutes, 3-4 times a day",
    ),
    (
        r"\bdaily ATT without missing doses\s*-\s*full course to be completed\b|"
        r"\btake TB medicines daily without missing a dose; complete the full course\b",
        "take the TB medicines every day without missing a dose, and finish the full course",
    ),
    (
        r"\bdaily foot care\s*-\s*inspect feet, always wear footwear, no barefoot walking\b|"
        r"\bfoot care: daily inspection, footwear always, avoid walking barefoot\b",
        "look at your feet every day, always wear footwear and never walk barefoot",
    ),
    (
        r"\b(?:antiplatelets\s*/\s*anticoagulant not to be stopped without cardiologist's advice "
        r"\(incl\. dental\s*/\s*minor procedures\))|"
        r"\bdo not stop blood thinners on your own, even for dental or minor procedures, without asking cardiologist\b",
        "do not stop your blood thinners on your own, even for dental work or small procedures, "
        "without asking the heart doctor",
    ),
    (
        r"\bdo not change blood-thinner dose on your own; inform doctor before starting any new medicine\b|"
        r"\bno self-adjustment of anticoagulant dose; consult before any new drug\b",
        "do not change the blood thinner dose yourself; tell your doctor before you start any new medicine",
    ),
    (
        r"\bdo not stop insulin on sick days; check sugar every 4 hours and contact hospital\b|"
        r"\bsick-day rule: never stop insulin, check sugar 4-hourly, contact hospital\b",
        "when you are ill, never stop insulin; check your sugar every 4 hours and call the hospital",
    ),
    (r"\bexclusive breast ?feeding (?:x|for) 6 months\b", "feed the baby only breast milk for 6 months"),
    (
        r"\bfall precautions: night lamp, no loose mats, walk with support\b|"
        r"\bfall prevention\s*-\s*night light, remove loose rugs, use support while walking\b",
        "to prevent falls: keep a night light on, remove loose mats, and walk with support",
    ),
    (
        r"\bfamily members to be screened for TB at the nearest health centre\b|"
        r"\bhousehold contacts\s*-\s*TB screening at nearest PHC\b",
        "people living with you should get checked for TB at the nearest health centre",
    ),
    (
        r"\bflu \+ pneumococcal vaccine advised\b|\binfluenza and pneumococcal vaccination advised\b",
        "get the flu vaccine and the pneumonia vaccine",
    ),
    (
        r"\binhaler technique (?:demonstrated|taught)\s*(?:-|;)\s*(?:to )?use with spacer\b",
        "use the inhaler with the spacer, the way you were shown",
    ),
    (
        r"\binjection technique explained: rotate sites \(abdomen\s*/\s*thigh\)|"
        r"\binsulin technique taught\s*-\s*rotate injection sites \(abdomen/thigh\)",
        "change the injection spot each time (belly or thigh)",
    ),
    (
        r"\bkeep insulin in fridge \(not freezer\)|\bstore insulin in fridge, not freezer\b",
        "keep insulin in the fridge, not in the freezer",
    ),
    (
        r"\bmonitor blood sugar daily while on prednisolone course\b|"
        r"\bsugar may rise while on steroid\s*-\s*check blood sugar daily during the course\b",
        "steroid medicine can raise sugar: check your blood sugar every day during this course",
    ),
    (
        r"\bno smoking\s*/\s*no tobacco in any form\b|\bstop smoking and all forms of tobacco\b",
        "do not smoke or use tobacco in any form",
    ),
    (
        r"\bOCPs unreliable with rifampicin\s*-\s*use barrier method\s*/\s*IUCD\b|"
        r"\brifampicin reduces the effect of contraceptive pills\s*-\s*use condom\s*/\s*IUCD for contraception\b",
        "TB medicines make birth-control pills work less well; use a condom or copper-T instead",
    ),
    (
        r"\borange-red urine expected with rifampicin \(harmless\)|"
        r"\burine may turn orange-red due to TB medicine\s*-\s*harmless\b",
        "urine may turn orange-red because of the TB medicine; this is harmless",
    ),
    # follow-up purposes and places
    (r"\breview with reports\b", "check-up with your reports"),
    (r"\breview with\b", "check-up with"),
    (r"\band review\b|\+ review\b", "and check-up"),
    (r"\breview\b", "check-up"),
    (r"\bremoval of sutures\b|\bsuture removal\b", "removal of stitches"),
    (
        r"\bremoval of skin staples \+ wound inspection\b|\bstaple removal and wound check\b",
        "removal of skin clips (staples) and wound check",
    ),
    (r"\bwound inspection\b", "wound check"),
    (r"\bpostnatal check-up \(6 weeks\)|\bPNC visit at 6 weeks\b", "check-up 6 weeks after delivery"),
    (r"\binfant immunisation\s*-\s*6 week dose\b|\bbaby's 6-week vaccines\b", "baby's 6-week vaccines"),
    (r"\binfant immunisation\b", "baby's vaccines"),
    (
        r"\bsputum AFB at end of IP\b|\bsputum examination at end of intensive phase\b",
        "phlegm test at the end of the first phase of TB treatment",
    ),
    (r"\bS\. electrolytes\b|\belectrolytes \(Na, K\)", "blood salts (sodium, potassium)"),
    (r"\bS\. Creatinine\b", "kidney blood test (creatinine)"),
    (r"\b(?:fasting lipid profile|lipid profile \(fasting\))", "fasting cholesterol test"),
    (r"\b(?:PFT\s*/\s*spirometry|spirometry \(PFT\))", "breathing test (spirometry)"),
    (r"\b(?:repeat CXR|repeat chest X-ray)\b", "chest X-ray again"),
    (r"\bcheck X-ray\b", "follow-up X-ray"),
    (r"\bphysiotherapy session\b", "physiotherapy"),
    (r"\bPT/INR check\b|\bINR test\b", "blood test to check how thin the blood is (INR)"),
    (r"\b75 g OGTT \(glucose tolerance test\)|\b75 g OGTT\b", "75 g sugar drink test (OGTT)"),
    (r"\bhistopathology report\b|\bHPE report\b", "lab report on the removed tissue"),
    (r"\bSMBG chart\b|\bsugar chart\b", "sugar chart"),
    (r"\bBP chart\b|\bhome BP chart\b", "blood pressure chart"),
    (r"\bBP review\b", "blood pressure check"),
    (r"\bRepeat 2D Echo\b", "heart scan (2D Echo) again"),
    (r"\bOBG OPD\b|\bObstetrics & Gynaecology OPD\b", "Obstetrics & Gynaecology (women's) OPD"),
    (r"\bGen\. Medicine OPD\b", "General Medicine OPD"),
    (r"\bOrtho OPD\b", "Orthopaedics (bone) OPD"),
    (r"\bOrthopaedics OPD\b", "Orthopaedics (bone) OPD"),
    (r"\bChest OPD\b|\bPulmonary Medicine \(Chest\) OPD\b", "Chest (lung) OPD"),
    (r"\bDM clinic, Medicine OPD\b|\bDiabetes Clinic \(Medicine OPD\)", "Diabetes clinic, Medicine OPD"),
    (
        r"\bHF clinic \(Cardiology OPD\)|\bHeart Failure Clinic, Cardiology OPD\b",
        "Heart failure clinic, Cardiology OPD",
    ),
    (r"\bCardiology OPD\b", "Cardiology (heart) OPD"),
    (r"\bDOTS centre\s*/\s*TB clinic\b|\bTB clinic \(DOTS centre\)", "TB clinic (DOTS centre)"),
    (r"\bCentral lab\b|\bHospital laboratory\b", "hospital laboratory"),
    (r"\bPhysiotherapy Dept\.|\bPhysiotherapy OPD\b", "Physiotherapy department"),
    (
        r"\b6 week dose in (?:Immunisation clinic \(Paediatrics\)|Paediatric immunisation clinic)",
        "Children's vaccination clinic (6-week dose)",
    ),
    (
        r"\bImmunisation clinic \(Paediatrics\)|\bPaediatric immunisation clinic\b",
        "Children's vaccination clinic",
    ),
    (r"\bGeneral Surgery OPD\b", "Surgery OPD"),
    # leftovers
    (r"\bavoid\b", "keep away from"),
    (r"\s+\+\s+", " and "),
    (r"\s+/\s*|\s*/\s+", ", "),
    (r"(?<=[a-z]) x (\d)", r" for \1"),
]

_COMPILED = [(re.compile(p, re.I), r) for p, r in PHRASE_RULES]

# glossary abbreviations whose plain meaning depends on context (or would name a drug): never auto-expanded
NO_EXPAND = {
    "DM",
    "IP",
    "GA",
    "ER",
    "LA",
    "MS",
    "MV / MVA",
    "CP",
    "CC",
    "ST",
    "K",
    "Na",
    "PR",
    "RA",
    "SA",
    "TB",
    "BP",
    "x",
    "d",
    "g",
    "U",
    "IU",
    "C.",
    "T.",
    "tab",
    "tabs",
    "cap",
    "Inj.",
    "Inh.",
    "Inh",
    "BE",
    "SC",
    "s/c",
    "?",
}
EXPAND_CATEGORIES = {
    "diet",
    "condition",
    "investigation",
    "maternity",
    "medicine",
    "procedure",
    "symptom",
    "anatomy",
    "history",
}


# Glossary terms the general rule above skips (an 'administrative' row, or a plain meaning that holds a number
# in digits, a drug name or ' / '), with that meaning re-worded from the same glossary row: numbers in words, no
# drug name.  Added only to the English text (expand_abbreviations(extra=True)); the Hindi writer looks its
# sentences up by the English text without them and adds its own meaning (phrases_hi.GLOSS_HI).
EXTRA_GLOSS = {
    "OPD": "the clinic where you come for check-ups",
    "OBG": "pregnancy and women's health department",
    "Dept": "department",  # also matches "Dept." (simplify drops a final full stop first)
    "s/p": "after the operation",
    "wks": "weeks",
    "HbA1c": "average sugar of the last three months",
    "PPBS": "sugar test two hours after a meal",
    "NSAIDs": "a group of painkillers",
    "NSAID": "a type of painkiller",
}

# units and medicine forms: explained once, in a short list at the end of the plan, not inside the medicine lines
LEGEND_CATEGORIES = {"unit", "dose_form"}


def _pattern(abbr: str) -> re.Pattern:
    return re.compile(r"(?<![\w/])" + re.escape(abbr) + r"(?![\w/])")


@lru_cache(maxsize=1)
def _glossary() -> list[tuple[re.Pattern, str, str]]:
    rows = []
    for r in reference.load_glossary():
        abbr, plain, cat = r["abbreviation"], r["plain_language"], r["category"]
        if cat not in EXPAND_CATEGORIES or abbr in NO_EXPAND or not plain or not abbr:
            continue
        if " / " in plain or reference.find_drugs(plain):  # ambiguous, or would bring in a drug name
            continue
        abbr = re.sub(r"\s*\(.*\)$", "", abbr)  # 'G1P1L1 (GxPxLx)' -> 'G1P1L1'
        if abbr in ("GxPxLx", "G1P1L1"):
            pat = re.compile(r"\bG\dP\dL\d\b")
        else:
            pat = _pattern(abbr)
        rows.append((pat, abbr, plain))
    rows.sort(key=lambda x: -len(x[1]))  # longest first
    return rows


@lru_cache(maxsize=1)
def _extra_glossary() -> list[tuple[re.Pattern, str, str]]:
    rows = [(_pattern(a), a, p) for a, p in EXTRA_GLOSS.items()]
    return _glossary() + sorted(rows, key=lambda x: -len(x[1]))


@lru_cache(maxsize=1)
def _legend_rows() -> list[tuple[re.Pattern, str, str]]:
    rows = []
    for r in reference.load_glossary():
        abbr, plain, cat = r["abbreviation"], r["plain_language"], r["category"]
        if (
            cat in LEGEND_CATEGORIES
            and (abbr not in NO_EXPAND or abbr == "IU")
            and len(abbr) >= 2
            and plain
            and " / " not in plain
        ):
            if not reference.find_drugs(plain) and not re.search(r"\d", plain):
                rows.append((_pattern(abbr), abbr, plain))
    return rows


def short_words(text: str) -> list[tuple[str, str]]:
    """Units and medicine-form words (mg, ml, XL, ...) used in the text and not already explained there:
    [(abbreviation, glossary plain meaning)], in glossary order."""
    out = []
    for pat, abbr, plain in _legend_rows():
        if pat.search(text) and plain.lower() not in text.lower():
            out.append((abbr, plain))
    return out


def expand_abbreviations(line: str, extra: bool = True) -> str:
    """Add the glossary's plain meaning in brackets after the first use of each abbreviation in the line.
    `extra=False` leaves out EXTRA_GLOSS (the Hindi writer's lookup keys)."""
    out = line
    done: set[str] = set()
    for pat, _abbr, plain in _extra_glossary() if extra else _glossary():
        m = pat.search(out)
        if not m or plain.lower() in out.lower() or plain in done:
            continue
        if not set(_digits(plain)) <= set(_digits(out)):
            continue  # never bring in a number the line does not hold
        if out[m.start() - 1 : m.start()] == "(" and out[m.end() : m.end() + 1] == ")":
            continue  # '(NVD)': the source already gives the long form just before
        if re.match(r" ?\((?!\d)", out[m.end() :]):
            continue  # already explained in the source (a bracket that starts with a digit is a date, not a meaning)
        out = out[: m.end()] + f" ({plain})" + out[m.end() :]
        done.add(plain)
    return out


def _drugs(s: str) -> set[str]:
    return {d.generic for d in reference.find_drugs(s)}


def _digits(s: str) -> list[str]:
    return sorted(re.findall(r"\d+(?:\.\d+)?", s))


def apply_rules(src: str, rules: list, guard: bool = True) -> str:
    """One left-to-right pass: at each position the longest matching rule wins (ties: the earlier rule), and
    replaced text is not rewritten again.  `rules` = [(compiled pattern, replacement string or function)].
    With `guard`, a replacement is used only if it brings in no new drug name and no number that the source
    does not hold."""
    src_drugs, src_digits = _drugs(src), set(_digits(src))
    out: list[str] = []
    i = 0
    while i < len(src):
        best = None
        for pat, rep in rules:
            m = pat.match(src, i)
            if m and m.end() > i and (best is None or m.end() > best[0].end()):
                best = (m, rep)
        if best:
            m, rep = best
            new = rep(m) if callable(rep) else m.expand(rep)
            if not guard or (_drugs(new) <= src_drugs and set(_digits(new)) <= src_digits):
                out.append(new)
                i = m.end()
                continue
        out.append(src[i])
        i += 1
    return "".join(out)


def _rewrite(src: str) -> str:
    return apply_rules(src, _COMPILED)


@lru_cache(maxsize=8192)
def simplify(line: str, extra: bool = True) -> str:
    """Plain-English version of one advice / follow-up line.  Same meaning, same numbers, no new drug.
    `extra=False`: without the EXTRA_GLOSS meanings (the key the Hindi writer looks sentences up by)."""
    src = line.strip().rstrip(".")
    out = _rewrite(src)
    out = expand_abbreviations(out, extra)
    out = re.sub(r"\s+([,;:.])", r"\1", out)
    out = re.sub(r"\s{2,}", " ", out).strip(" ;,-")
    return out[:1].upper() + out[1:]


def sentence(line: str) -> str:
    """simplify() + a full stop, so readability counts each advice line as its own sentence."""
    s = simplify(line)
    return s if s.endswith((".", "!", "?")) else s + "."
