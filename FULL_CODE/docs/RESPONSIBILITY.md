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

## When the engine is unsure

| Situation | What CareSetu does |
|---|---|
| A medicine field cannot be read (dose, frequency, duration, taper) | best rule-based value, plus a flag on that medicine for review |
| A line in the medication section is not used | accounting alarm (`leftover_line`); the line is shown, nothing is guessed |
| A drug is mentioned that has no label | accounting alarm (`unlabelled_drug`) |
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

## Limits we state openly

- Rules are fitted to this pack's five summary styles; a new format needs new rules.
- Hindi is a reviewed phrase bank, not open translation.
- Readability is a Flesch-Kincaid estimate of the English text, not a test with patients.
- The web app has no login and keeps approvals in memory. A real deployment needs authentication, an audit
  log of approvals and secure storage, which are outside this challenge.
