# RESPONSIBILITY — CareSetu assists clinicians; it does not replace them

## Role

CareSetu drafts a patient care plan from the discharge summary a clinician has already written. It does not
diagnose, prescribe or change treatment. The treating doctor or nurse remains responsible for what the
patient receives. **This is not medical advice.** All data in this project is synthetic.

## Human in the loop: the approval gate

1. The review screen shows the source summary next to the plan. Medicine lines are highlighted green and
   STOP lines red, and each medicine shows the exact source line it came from.
2. Every engine flag and accounting alarm is listed at the top. The clinician must tick each one, then tick
   "I have compared every medicine, dose, stop and date below with the source summary".
3. Only then do the fridge sheet and the week timetable unlock. Before that they show
   "NOT YET APPROVED" and no medicine content. The printed sheet carries the approval stamp.
4. Only a signed-in doctor or nurse, with an account the admin made, can open the staff pages; approving,
   saving Hindi or editing the source needs that person's own PIN (passwords and PINs stored as salted hashes;
   5 wrong tries lock entry for 5 minutes). With no account, the staff pages are closed except for the
   first-start page on the computer running the app.
5. Every Hindi line made by the offline translator is shown next to its English in an edit box. The reviewer
   corrects a wrong line there; the correction is saved with their name and the machine line it replaced, used
   from then on, and the plan must be approved again.

## When the engine is unsure

| Situation | What CareSetu does |
|---|---|
| A medicine field cannot be read (dose, frequency, duration, taper) | best rule-based value, plus a flag on that medicine for review |
| A line in the medication section is not used | accounting alarm (`leftover_line`); the line is shown, nothing is guessed |
| A line under the medicines heading has nothing of a medicine in it ('Drink plenty of water') | moved, as written, to the patient's advice list; flagged `advice_in_medicine_list`. Any drug name, a word close to one ('Metfromin'), a medicine word (tablet, syrup, insulin, antibiotic …), a dose, a frequency or a time slot keeps it a medicine line with an alarm |
| A dose is a bare number ('T Pan 45') that is not a usual strength of that drug | the number is kept as written, the unit comes from the drug list as before, and it is flagged `unit_not_written` |
| A drug is mentioned that has no label | accounting alarm (`unlabelled_drug`) |
| A follow-up line has no date that can be read ('Review after 2 weeks', 'on 19/03', '31/02/2026') | shown to the patient as written under the visits; flagged `follow_up_no_date`; no date is invented |
| The same medicine is listed twice | both lines kept; flagged `same_medicine_twice` (possible double dose) |
| A follow-up date is before the discharge date | kept as written; flagged `follow_up_before_discharge` |
| A hospital-only drug is in the medication section | not listed as a take-home medicine; flag explains why |
| An advice sentence has no Hindi in the phrase bank | kept in English inside a Hindi frame, flagged `hindi_fallback` |
| Any engine error | the error is logged, a valid but empty plan is returned, and an `engine_error` flag tells the clinician to check the whole plan |

On all 2,000 pack summaries: 0 alarms, 0 engine errors, 0 Hindi fall-backs. These paths exist for summaries
that do not look like the pack.

## Safety and escalation in the plan itself

- The red box at the top of the fridge sheet lists every warning sign from the summary, under "Go to hospital
  immediately if…", with a space for the hospital phone number.
- Every plan ends with the emergency line (casualty, open day and night) and "If anything here is unclear,
  ask your doctor or nurse before changing any medicine".
- STOP medicines have their own box, so a patient does not keep taking a stopped drug.
- Daily maximums for SOS medicines are printed on their own line.

## Faithfulness safeguards (tested)

- No invented medicines or drug names in the text, and no stop entries that are not STOP lines: checked on
  every line with the official scorer's rules (`selfcheck.py`, `check_all.py`).
- Rewording never adds a number or a drug name: enforced in code and unit-tested.
- Each Hindi phrase-bank entry has exactly the numbers of its English sentence (unit test over the whole bank).
- Hindi audio never reads digits: every number becomes Hindi words, is parsed back, and must equal the sheet's
  number, or no audio is made (`speech_hi.py`; all 2,000 pack plans: 60,724 numbers, 0 refused). Codes such as
  HbA1c stay as written. A planted fault (decimals dropped) is caught in the tests.

## Hindi audio and data leaving the computer

- Audio exists only for an approved plan, is made by a listed reviewer (with PIN), and is tied to that exact
  text: a changed plan cannot play old audio.
- The cloud voice (ElevenLabs) is used only after the reviewer ticks consent. It receives the plan's medical
  text, never the name, age, hospital or ids. The log records who made it and whether it was sent; never the
  key or the text.
- Without internet or a key, an offline voice (Piper) makes the audio on the computer.

## Limits we state openly

- The audio's pronunciation has been heard on test lines only; no native speaker has checked whole plans.

- Rules are fitted to this pack's five summary styles; a new format needs new rules.
- Hindi is a phrase bank for every pack sentence; new sentences use an offline translator behind automatic
  checks, and every machine line is shown to the reviewer. No native-speaking clinician has checked the Hindi.
  `python FULL_CODE/scripts/hindi_check_sheet.py` prints a checking sheet for a Hindi reader: the 32 words on
  every sheet and the audio's own sentences, plus the 40 Hindi lines families see most (61% of all changing
  lines on the 2,000 sheets), each with its English and right / wrong / hard to understand boxes. Not filled
  in yet.
- Readability is a Flesch-Kincaid estimate of the English text, not a test with patients.
- Sign-in is a demo-grade safeguard: hashed passwords and PINs, signed sessions and lockouts, but plain HTTP
  on this computer, and the accounts and the log are ordinary files. A real deployment needs the hospital's own sign-in, HTTPS and a tamper-proof
  audit store, which are outside this challenge.
