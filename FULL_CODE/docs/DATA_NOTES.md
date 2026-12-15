# DATA NOTES

## Pack tree (Chunk 01, extracted into the repo root; zip top folder `H2_Discharge_Summary_to_Care_Plan/` flattened)

| Path | Rows / files | Notes |
|---|---|---|
| `data/summaries/*.txt` | 2,016 files | 2,000 `H2S-XXXXXXXX.txt` + 16 `H2S-… (2).txt` byte-identical duplicates (shipped in the zip). Always iterate by id from `splits.csv` / `summaries.jsonl`, never by globbing the folder. |
| `data/summaries.jsonl` | 2,000 | `{summary_id, text}` |
| `data/splits.csv` | 2,000 | `summary_id, split`: test 300, dev 200, unlabelled 1,500 |
| `data/test_ids.csv` | 300 | `summary_id` |
| `data/dev_ids.csv` | 200 | `summary_id` |
| `data/dev_fact_key.jsonl` | 200 | conditions: postop 47, cardiac 42, respiratory 40, diabetes 38, maternity 33. 895 medicines, 48 stops, 312 follow-ups. |
| `data/drug_reference.csv` | 81 | 71 `yes`, 10 `no (hospital use only)` (value is the full string, not just `no`) |
| `data/abbreviation_glossary.csv` | 257 | `abbreviation, expansion, plain_language, category` |
| `data/gold_examples/` | 50 folders + `gold_examples.jsonl` + `index.csv` + `index (2).csv` (identical duplicate) | |
| `evaluate.py`, `baseline/baseline.py`, `sample_submission.jsonl` (300), `PACK_README.md` | | at the repo root |

Paths match CLAUDE.md §1 exactly; `config.py` needs no change.

## Inventory (Chunk 02, `FULL_CODE/scripts/inventory.py` → `outputs/inventory.json`)

Five fixed templates, one per "doctor style"; the medication heading identifies the template:

| Med heading | n | Layout | Other headings in that template |
|---|---|---|---|
| `DISCHARGE MEDICATIONS:` | 445 | ASCII table `| No | Medicine | Dose | Route | Frequency | Duration | Instructions |` | DIAGNOSIS, BRIEF HISTORY, HOSPITAL COURSE, KEY INVESTIGATIONS, CONDITION AT DISCHARGE, ADVICE (Diet/Activity/Wound care/Other), RETURN TO EMERGENCY IMMEDIATELY IF, FOLLOW-UP, MEDICINES TO BE STOPPED |
| `Medications at Discharge:` | 406 | `- Tab. X 500 mg 1-0-1 after food x 7 days` (slot notation) | Final Diagnosis, Brief History, Course in Hospital, Advice on Discharge, Danger signs - report…, Follow-up |
| `Rx on discharge:` | 459 | `1) T. Crocin 650 mg TDS PC x 5/7` (terse brand-heavy) | Adv (Diet/Activity/Wound/Others), Review SOS if, F/U |
| `ADV ON DISCHARGE -` | 389 | `• Tab. X 100 mg PO BD till next visit` (mixed generic/brand) | Diagnosis -, Hospital course -, Instructions - (Diet/Activity/Others), Report immediately to Casualty in case of -, Follow up - |
| `TREATMENT ADVISED ON DISCHARGE:` | 301 | `1. Tablet X (Brand) 40 mg once daily …` (narrative) | HISTORY, COURSE IN THE HOSPITAL, GENERAL ADVICE (Diet/Physical activity/Other instructions), COME BACK TO THE HOSPITAL IMMEDIATELY IF, REVIEW, PLEASE STOP |

- Medication section found in 2,000/2,000 (simple heading match).
- Date formats (all day-first): dd/mm/yyyy 4,499 · dd Month yyyy 1,371 · dd-Mon-yy 1,251 · dd-mm-yyyy 1,163 ·
  dd.mm.yyyy 875 · ddth Month yyyy 650. Follow-up dates may carry a weekday `(Thu)`.
- Durations in med sections: lifelong 2,795 · N days 1,866 · till review 1,287 · N months 721 · x N/7 593 ·
  N weeks 346 · x N/12 317 · x N/52 137 · N years 77.
- Prefixes: Tab. 4,902 · T. 1,748 · Tablet 1,112 · Inj. 421 · Inh. 224 · Cap. 133 · Syp. 118 · Rotacap 100 ·
  Inhaler 88 · C. 83 · Injection 69 · MDI 68 · Sachet 51 · Capsule 22 · E/D 22 · Syrup 13 · Eye drops 5.
- STOP lines inside med sections: 345; STOP also appears in separate blocks `MEDICINES TO BE STOPPED` (126) and
  `PLEASE STOP` (74). "Continue previous…" in 123 summaries.
- Only non-ASCII characters: `•` (8,731) and `½` (555). (A `�` in console output is only the Windows console.)

## Fact key (dev, 895 medicines)
- dose_unit: mg 713 · tablets 42 · units 40 · puffs 38 · mcg 36 · ml 15 · IU 6 · drops 5.
- frequency_code: OD 396 · BD 219 · SOS 114 · TDS 81 · HS 79 · WEEKLY 6. slot_pattern present in 377.
- timing: none 436 · after_food 223 · before_breakfast 91 · empty_stomach 35 · after_dinner 33 · after_lunch 25 ·
  after_breakfast 21 · at_10pm 10 · before_bf_dinner_30 8 · before_meals_30 7 · before_meals_15 3 · with_evening_meal 3.
- duration_type: days 369 · lifelong 285 · till_review 127 · none 114 (= all SOS).
- taper 9 · slot_doses (split insulin) 10 · requires_half 4 (`½ tablet`, e.g. spironolactone 25 mg → 12.5 mg).
- Two dose alternatives (124): Shelcal `500 mg` | `1 tablet`; IFA `1 tablet` | `60 mg + 500 mcg`;
  Augmentin `625 mg` | `500 mg + 125 mg`; tiotropium `18 mcg` | `1 capsule`; Vymada `50 mg` | `24 + 26 mg`;
  D3 `60000 IU` | `1 sachet/capsule`; half tablets `per-dose mg` | `strength + half`.
- extra_instructions: max_4_day 33, max_3_day 33, with_spacer 19, rinse_mouth 19, max_8_puffs 19, under_tongue 17,
  max_2_day 12, inj_abdomen 10, rotahaler 10, weight_band 9, complete_ip 9, then_review_cp 9, same_day_weekly 6,
  with_milk 6, both_eyes 5, no_alcohol 4, gap_4h 4.
- continue_previous_medications true in 26/200. 48 stops. 312 follow-ups.
- `drugs_mentioned_anywhere` = medicines + stops + hospital-course drugs (0–3 extra per summary).

## Gold plan structure (English `care_plan_en.txt`; Hindi mirrors it line by line)
```
MY CARE PLAN - Chandrapuri District Hospital          | मेरी देखभाल योजना - चंद्रपुरी जिला अस्पताल
Name / Age / Went home from hospital on: ISO (d Month yyyy)
WHY YOU WERE IN HOSPITAL (1–2 plain sentences)
YOUR MEDICINES (take exactly as written)
1. <Generic or Combination (Brand)> <dose>
   - Take 1 tablet (100 mg) twice a day, after food, for 6 months.   | दिन में 2 बार, खाने के बाद: 1 गोली (500 mg) लें; 6 महीने तक जारी रखें।
   - Do not take more than 4 doses in a day.  (SOS max on its own line)
   - What it is for: <plain_language_purpose>
MEDICINES TO STOP: - STOP Aspirin 75 mg. Do not take it any more: <reason>.
GO TO HOSPITAL IMMEDIATELY IF YOU HAVE ANY OF THESE (one simplified line per source line)
FOOD / ACTIVITY / (CARE OF THE WOUND) / OTHER ADVICE
YOUR NEXT HOSPITAL VISITS: - ISO (Weekday, d Month yyyy): <OPD>. <purpose>. Bring with you: <tests>.
Emergency line + "If anything here is unclear, ask your doctor or nurse before changing any medicine."
```
Gold JSON: `name` = generic (or combination in plain words) + `(Brand)` when a brand was written; `frequency` =
code (`SOS (only when needed)`); `timing` plain or ""; `duration` "6 months" / "till next review" / "";
`follow_ups[*]` adds `bring` list; extra keys `wound_care`, `other_advice`.
