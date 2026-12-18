# DEMO SCRIPT: 5 minutes

Two summaries:
- **H2S-9U1YB63F**, from the official pack (dev). Asthma: two inhalers, an SOS reliever with a daily
  maximum, a 4-step prednisolone taper and a STOP line. It reads with no flags.
- **`docs/demo_new_summary.txt`**, made up by us in a terse style that the pack never uses. It shows what
  happens with a summary the engine has never seen.

All patients are synthetic.

## Before the day (once)

1. Make the accounts. Start the app: with no accounts, the login page opens "First start" on this computer;
   make the admin there, then add a doctor on the Accounts page (or run
   `python FULL_CODE/scripts/add_account.py --add`). The flow is: sign in → upload + language → review and
   approve with your PIN → fridge sheet in that language. (The steps below still describe the older screens:
   the script is rewritten last, once the screens are final.)
   The family PIN is the day and month of discharge (DDMM: 10 June = 1006). The voice is made by the
   family-link button (needs ElevenLabs credits: about 2,000-2,700 per language per summary).
2. Check the translator is installed: the home page says "Offline translator: ready". If it says "not
   installed", see README "Get the offline translator". Without it, part 3 shows English lines in the Hindi
   plan instead of machine lines.
3. Hindi voice. This laptop has no Hindi voice (Windows: Settings > Time & language > Speech > Add voices >
   Hindi). Without one, "Listen" on the Hindi sheet says there is no Hindi voice: demo Listen in English, or
   skip it.
4. Rehearse the whole script once. This fills the translator cache, so the new summary opens in about
   2 seconds instead of about 20.

## 15 minutes before

Terminal 1 (repository root, venv active):
```
python FULL_CODE/scripts/demo_reset.py
cd FULL_CODE
python -m uvicorn app.main:app --port 8000
```
- `demo_reset.py` moves the rehearsal's approvals and Hindi corrections into `outputs/demo_backup/`. Every
  plan is then locked again and every machine Hindi line is shown again. Nothing is deleted.
- Wait for "Offline translator: ready" on http://localhost:8000.

Browser tabs:
1. http://localhost:8000/review/H2S-9U1YB63F
2. http://localhost:8000 (home page; copy `docs/demo_new_summary.txt` to the clipboard)

Terminal 2 (repository root), for part 4.

## 0:00 to 0:30 · The problem

- A discharge summary is written for doctors, for example:
  - `Tablet Prednisolone (Wysolone) 40 mg once daily … for 3 days, then 30 mg … then stop`;
  - `T Pan 40 1-0-0 ac x5d`.
- The patient goes home with it and must get every dose right, in Hindi, often with low literacy.
- Our rule: never add, drop or change a medicine, dose, frequency, duration or instruction. When unsure, do
  not guess: flag it for the clinician.

## 0:30 to 1:45 · Review a pack summary (tab 1)

- **Source and plan side by side.**
  - Left: the source. Medicine lines are green, and the STOP line is red.
  - Right: each medicine has its source line underneath.
  - Point at the taper: all four steps, 40, 30, 20 and 10 mg, for 12 days.
- **The sheet is locked.**
  - There are no flags on this summary.
  - The fridge sheet still stays locked until the clinician ticks "I have compared every medicine…".
- **Approve.** Type the name and the PIN.
  - First type a wrong PIN: "Not saved. Wrong PIN". Then the right one.
  - The approval is saved under the listed name. Every approval and refusal goes to a log; the PIN never
    does.

## 1:45 to 2:45 · Fridge sheet and week (buttons on the review page)

- **Sheet, Hindi.**
  - The red box first: danger signs, in Hindi.
  - Above the table: "match the English name on the strip or box with the name below". Drug names stay in
    English, as on the packet; each row has a coloured dot with its number (the same on the week page).
  - The medicine table: dose in digits, morning / afternoon / night ticks (with sun and moon pictures) only
    where the summary gives them. Where it gives "twice a day" but no time, the sheet says "time not
    written: ask your doctor when", instead of guessing a time,
    food timing, how long.
  - The STOP box: Propranolol, with the reason from the summary.
- **Hindi audio** (box above the sheet): press play. George reads the sheet in Hindi, numbers as words,
  about 2 minutes. It was made before the demo (one ElevenLabs call), so it plays without Wi-Fi. Open "What
  the audio says" and point at "एक सौ दशमलव चार": the audio never reads digits, and every spoken number was
  checked against the sheet. "Download" gives the file for the family's phone.
- **Switch to English**, then "Print / Save as PDF": an A4 page, plus a back page with the home advice.
- **Week page:** a 7-day tick timetable.
  - Two ticks a day for the twice-daily inhaler.
  - The taper day by day: 40, 40, 40, 30, 30, 30, 20 mg.
  - The SOS inhaler is listed apart, "only when needed", with its daily maximum.

## 2:45 to 4:00 · A summary it has never seen (tab 2)

Paste `docs/demo_new_summary.txt` and press "Build care plan". The first time this took 14 seconds in the
rehearsal (the page says it can take up to 30); after a rehearsal it is about 2 seconds.

- **Shorthand read correctly:**
  - `T Cefuroxime 500 1-0-1 x5d` becomes Cefuroxime 500 mg, twice a day, 5 days.
  - `T Pan 40 1-0-0 ac x5d` becomes Pantoprazole 40 mg, before food.
  - `T Shelcal 500 … x 6 mo` becomes 180 days.
  - `Stop: T Aspirin 75` goes in the STOP box.
- **Three items the clinician must tick:**
  - Headings not recognised: the line model placed the "Red flags" line; check it.
  - "Suture removal after 7 days at nearest PHC" has no date. It is shown to the patient as written; no date
    is invented.
  - "Post LSCS day 4" has no Hindi yet.
- **Correct the translator.** The box "Hindi made by the offline translator" shows each machine line next to
  its English.
  - The translator wrote "लाल झंडेः …" for "Red flags": literally red cloth flags.
  - Change the start to "खतरे के लक्षण: …" and keep the rest.
  - Type the name and PIN in that box and press "Save my corrections". The box now shows 4 lines, not 5.
  - In the "Hindi not known yet" box, type "सिज़ेरियन ऑपरेशन के बाद दिन 5" for "Post LSCS day 4", with the
    name and PIN, and press "Save the Hindi". It is refused: "Not saved: the Hindi must keep exactly the same
    numbers as the English". Change 5 to 4 and save again: accepted, and that item leaves the list.
- **What happens on Save:**
  - The approval is withdrawn: the Hindi changed, so the plan must be approved again.
  - The correction is saved with the machine line it replaced (and the PIN's random id), and used for every
    later summary.
- Tick the 2 items left and the final box, then approve. Open "Fridge sheet (Hindi)":
  - the danger box now starts "खतरे के लक्षण";
  - the suture line is under the visits.
  - The diagnosis is in the full Hindi plan on the review page; the fridge sheet shows actions only.

## 4:00 to 4:40 · Does it work? (terminal 2)

```
python FULL_CODE/scripts/pre_submit.py --quick
```
About 35 seconds. It shows (translator off, as for the judges):
- lint clean;
- the 300 test lines are identical to the committed submission;
- **dev PRIMARY 1.0000**, 0 hard penalties, 0 translations failing.

Say the rest from the full check (`pre_submit.py`, about 4 minutes, run before every commit):
- 703 tests;
- all 2,000 pack summaries with 0 crashes and 0 alarms;
- the official baseline scores 0.52 on dev.

## 4:40 to 5:00 · Responsibility

- Clinician-assisting, never replacing:
  - nothing is printed until a listed reviewer approves;
  - every doubt is a flag that must be ticked;
  - every sheet carries a danger-signs box and the emergency line.
- Medicines, doses and dates come from rules, never from a model. Every number is traceable to its source
  line.
- The only AI model is the offline Hindi translator, for sentences the phrase bank does not know:
  - its lines pass automatic checks;
  - each one is shown to the reviewer to correct.
- Nothing leaves the machine without a tick: the Hindi audio sends the plan's medical text (never the name)
  to ElevenLabs only after the reviewer agrees, and an offline voice is the fallback.

## Questions judges may ask (honest answers)

- **"Is this hard-coded to the pack?"**
  - The rules were written from the pack's five styles, and never from answer keys or summary ids.
  - New styles are tested with six stress summaries we wrote; all six are read correctly.
  - A line the rules do not know is flagged, never guessed.
- **"Is the Hindi checked by a native speaker?"**
  - No. It passes the official translation checks and our own checks.
  - Every machine line is shown to the reviewer, and the reviewer's corrections are kept.
- **"Is the PIN secure?"**
  - It is a demo safeguard: a salted hash, and a lockout after 5 wrong tries.
  - It is not hospital sign-in: there are no accounts and no HTTPS, and the files can be edited. A hospital
    would use its own login.
- **"What if a summary has no headings?"**
  - The line model places the lines and raises a flag.
  - Advice lines with no heading at all can land among the medicines. They raise alarms and the plan is
    locked; the clinician adds the heading under "Correct the source text and run again".
- **"Licence?"** The translator (NLLB-200) is CC-BY-NC: fine for this demo, but not for commercial use.

## If something goes wrong on stage

- **Translator slow or missing:** the plan still opens. The Hindi keeps those lines in English and flags
  them, so show that instead.
- **A plan is already approved from the rehearsal:** stop the app, run `demo_reset.py`, start the app again.
- **App will not start:** show `docs/SCORES.md` and the saved pages in `outputs/app_pages/`.
