# Who reads this sheet

The brief describes the reader: "Many families cannot read it, and many do not read English", "the patient
may have low literacy", and "aim for roughly a Class 8 reading level". So we designed for the people below,
not for the doctor who wrote the summary. The people are made up, to make the needs concrete.

## The readers

| Reader | What they can do | What they need from the sheet |
|---|---|---|
| **Kamla, 70, the patient** | Reads Hindi slowly, no English; weak eyes; takes 4 medicines (the pack's median), up to 11 | Big clear text; know at a glance when to rush to hospital; which tablet, when |
| **Rohit, 14, her grandson (Class 8)** | Reads Hindi and school English; sets out her tablets each day | Plain words; match each strip to a line; tick the week off |
| **Her daughter, the carer, working in another town** | Has a phone, not the paper | Hear the plan in Hindi, play it to Kamla on a call |
| **The discharging nurse or doctor** | Has 2 minutes per patient | See what the engine was unsure of; approve before anything prints |

## Each need, and what answers it

| Need | What the sheet does | Measured (all 2,000 pack summaries) |
|---|---|---|
| Know when to go to hospital | Red box **first** on page 1: "इनमें से कुछ भी हो तो तुरंत अस्पताल जाएँ" | Red box on 2,000 of 2,000 sheets |
| Read it in Hindi | Whole sheet in Hindi (English copy too); Hindi font bundled (Noto Sans Devanagari, medium weight, no italic) | Every Hindi text passes the official translation check (README) |
| Plain words | Short sentences; abbreviations explained in brackets; "Short words used on this sheet" on the back | English plan: Flesch-Kincaid grade 6.66 on average, 8.44 at most; 35 of 2,000 above Class 8 · 8.6 words per sentence (Hindi: 9.6) |
| See the score | Readability bar on the review page and above the sheet (not printed): "readable by about Class N · target: Class 8 or below" | Same number as the submission's `readability.score` |
| Find the right tablet | Name exactly as on the strip (English letters), line "match the name printed on its strip or box"; each row has a numbered colour dot | 0 sheets with a repeated dot colour (12 colours); number inside every dot, so colour-blindness and black-and-white printing still work |
| Know when to take it | Sun / noon sun / moon pictures over the tick columns; ✔ in the column when the summary states the time | 3,985 rows ticked from a pattern like 1-0-1; 1,277 more from a stated time (HS, after breakfast, after lunch) |
| Never be told a time the doctor did not give | No tick, and "(time not written: ask your doctor when)" | 2,474 of 8,921 medicine rows (28%) have no time in the summary |
| Medicines only when needed | No tick; the words "only when needed", the reason and the daily limit as written ("for fever … not more than 3 doses in a day") | 1,104 rows |
| Medicines to stop | Separate dashed box "✖ STOP these medicines" | 458 sheets |
| Next visit | Date written as "13 March 2026 (Friday)", not "2026-03-13" | Visits box on 2,000 sheets; 0 of 6,304 visit lines (Hindi + English) show an ISO date |
| One page on the fridge | Page 1 = danger signs, medicines, stops, pending tests, visits; advice on the back; every printed text 11 pt or more | The 8 heaviest sheets (up to 11 medicines) and the demo sheet, Hindi and English: page 1 prints on 1 A4 page |
| Tick off the days | "My week" page: 7 days × each dose, "—" once a course is over | Never adds days the summary does not give |
| Hear it | Hindi audio from the approved sheet only; every number spoken as a word and checked against the sheet; no name or hospital in it | 0 of 2,000 plans refused by the number check; 1,937 characters median (one plan of 1,758 characters = 2 min 17 s with ElevenLabs George) |
| A human has checked it | Nothing prints, and no audio is made, until a named reviewer ticks every flagged item | See RESPONSIBILITY.md |

Run it yourself: `python FULL_CODE/scripts/reader_numbers.py` (all 2,000 summaries, about 2 minutes). Page
counts: print each sheet to PDF with Edge (`--headless --print-to-pdf`) and count pages; the ids and the
command are in STATUS.md (v2.22).

## What we chose, and what it costs the reader

- **Drug names stay in English letters.** The strip in Kamla's hand is printed in English, so the sheet must
  match it letter for letter, and a name written in Hindi letters can be read back wrongly. Cost: Kamla alone
  cannot read the names; she relies on the dot number and Rohit.
- **No guessed times.** A guessed "morning" is easy to read and can be wrong. Cost: 28% of rows send the
  family back to the doctor with a question.
- **One page.** The safety content must never be cut to fit. Cost: the print size is 11–12 pt, smaller than
  large print. On screen it is 18 px.

## Honest gaps

- **No real patient, family member or Hindi speaker has tested the sheet or the audio.** The Hindi checking
  sheet (`python FULL_CODE/scripts/hindi_check_sheet.py`: 72 lines, 61% of what families see) is ready and
  is how we close this; until it comes back filled in, every claim above is about the text, not about people.
- **No reading-level formula for Hindi.** Flesch-Kincaid is an English formula; we score the English plan and
  report Hindi words per sentence only as a rough sign. The Hindi copies the reference plans' style.
- **35 of 2,000 English plans are above Class 8** (at most 8.44). The review page shows them in red; we do not
  shorten medical sentences to win the score.
- **No summary in the pack gives a hospital phone number** (0 of 2,000), so every sheet prints a blank
  "Hospital phone: ____" line for the nurse to fill in by hand.
- **The best voice needs the internet.** George (ElevenLabs) gets the plan's medical text, without name or
  ids, only after the reviewer's consent tick. The offline voice works anywhere but sounds plainer.
- **Not every sheet was printed.** We printed the 9 sheets most likely to overflow; the other sheets are
  shorter, but were not each printed.
