# CareSetu 2.0 — discharge summary → faithful care plan (English + Hindi)

Zenith '26 · HC-02 · H2 "Discharge Summary to Care Plan".

CareSetu turns a plain-text hospital discharge summary into a care plan a patient can follow at home:
medicines (what, how much, when, how long), medicines to stop, warning signs, food, activity, wound care and
follow-up visits. It writes the plan in plain English and in Hindi, scores its readability, and prints a
one-page fridge sheet, a 7-day tick timetable, and can read the plan aloud.

**CareSetu assists the clinician; it never replaces them.** Every plan is locked until a named reviewer has
ticked every flagged item. The engine never guesses quietly: anything it is unsure of becomes a flag on the
review screen.

**Who it is for.** A 70-year-old patient who reads Hindi slowly, the Class 8 grandchild who sets out the
tablets, and the carer far away with a phone. `FULL_CODE/docs/WHO_READS_THIS.md` maps each of their needs to
a feature of the fridge sheet, with numbers measured on all 2,000 summaries and the gaps we have not closed.

**Faithfulness comes before fluency.** The engine is deterministic Python rules plus one small trained line
model (numpy only, 257 KB, in the repo): no large language model and no API call. Every medicine, dose,
duration and date in the output comes from the summary itself. The scored submission needs nothing to
download. An optional offline translator (below) helps only with English advice lines the Hindi phrase bank
does not know; it never touches medicines, doses, dates or diagnoses.

## For judges: quick start (no account, no password)

Everything below runs from the project root (the folder holding this README). Python 3.11 or newer.

1. Install (numpy, pandas, FastAPI and a few small packages; no GPU, no API key):
   ```
   python -m venv .venv
   .venv\Scripts\activate            (Windows)   or   source .venv/bin/activate   (macOS / Linux)
   python -m pip install -r FULL_CODE/requirements.txt
   ```
2. Put the official H2 pack in the project root, so that `evaluate.py` and `data/` sit next to this README.
   Either unzip your copy of `H2_Discharge_Summary_to_Care_Plan.zip` there, or download it with:
   ```
   python FULL_CODE/scripts/get_pack.py
   ```
3. Score the submitted file with the official scorer:
   ```
   python evaluate.py --submission submission/H2_predictions.jsonl --truth <test fact key>.jsonl
   ```
   Without the test key, score the dev split instead (should give PRIMARY 1.0000 with 0 hard penalties):
   ```
   python FULL_CODE/scripts/make_submission.py --split dev --out dev_predictions.jsonl
   python evaluate.py --submission dev_predictions.jsonl --truth data/dev_fact_key.jsonl
   ```
   To check that the code makes exactly the submitted file: `python FULL_CODE/scripts/make_submission.py`
   rewrites `submission/H2_predictions.jsonl`, and the file should be unchanged.
4. Open the web app (no sign-in, no approval PIN on your own computer):
   ```
   cd FULL_CODE
   python -m uvicorn app.main:app --port 8000
   ```
   Then open http://127.0.0.1:8000, paste or upload a summary (any file in `data/summaries/`, or the
   "Samples" page), approve it and open the fridge sheet. The optional family link (made on the sheet page)
   asks for a 4-digit family PIN: the day and month of discharge in the summary (DDMM, e.g. 10 June is 1006).

## Results (official `evaluate.py`)

| Subset | PRIMARY score | Hard penalties | Hindi texts failing the checks |
|---|---|---|---|
| Official baseline, dev 200 | 0.5198 | 79 summaries | 200 |
| **CareSetu, dev 200** (build 150 + holdout 50) | **1.0000** | **0** | **0** |
| CareSetu, holdout 50 (never tuned on) | 1.0000 | 0 | 0 |

Measured on 2026-12-18 (v2.25):
- All 2,000 summaries: 0 crashes, 0 no-drop accounting alarms, English copy share at most 0.25 (official limit 0.50),
  Flesch-Kincaid grade 6.7 on average and 8.4 at most (target: about Class 8).
- Every Hindi text passes the official translation check, and no Hindi text has a line left in English.
- 970 automated tests pass.

`FULL_CODE/docs/SCORES.md` explains what these numbers do and do not mean. A score of 1.0000 on dev means the
engine reads the pack's five doctor styles correctly. It does not prove the engine is right on every summary
written in some other way (see "Limitations").

## Repository layout

```
README.md                         this file
submission/H2_predictions.jsonl   the 300 test predictions (one JSON line per test id)
FULL_CODE/
  caresetu/      the engine (one function: caresetu.pipeline.process)
  scripts/       get_pack, make_submission, score_dev, check_all, get_mt_model, make_zip, ...
  app/           FastAPI web app: clinician review, fridge sheet, week timetable
  tests/         pytest (pattern snippets and hand-written stress summaries, not pack summaries)
  docs/          WHO_READS_THIS, STATUS, SCORES, DECISIONS, ASSUMPTIONS, RESPONSIBILITY, DEMO_SCRIPT, notes
  requirements.txt, requirements-lock.txt, requirements-mt.txt, requirements-audio.txt, pyproject.toml
```

Not in git and not in the zip (listed in `.gitignore`): `data/` (the official pack), `models/` (the optional
translator), `outputs/` (app approvals, logs, zips), `.env`, `.venv/`.

## Setup

Python 3.10 or newer (tested on 3.14, Windows 11, CPU only). Run every command from the repository root.

```
python -m venv .venv
```
Windows: `.venv\Scripts\activate` · Linux / macOS: `source .venv/bin/activate`
```
python -m pip install -r FULL_CODE/requirements.txt
```
For exactly the versions every check passed with, install the lockfile instead:
`python -m pip install -r FULL_CODE/requirements-lock.txt` (all 42 packages pinned, dependencies included).

### 1. Get the official pack (required)

The pack is not committed. Unzip it into the **repository root**, so that `data/`, `evaluate.py`, `baseline/`
and `sample_submission.jsonl` sit next to `FULL_CODE/`. Keep our `README.md`: the pack's README becomes
`PACK_README.md`. The script below does exactly that:

```
python FULL_CODE/scripts/get_pack.py
```
If you already have the zip, run `python FULL_CODE/scripts/get_pack.py --zip H2_Discharge_Summary_to_Care_Plan.zip`.

### 2. Get the offline translator (optional, only for the web app)

The submission and every score above **do not use it**: every sentence in the 2,000 pack summaries already
has Hindi in our phrase bank. It is for summaries pasted into the web app that contain advice sentences the
phrase bank does not know.

- Model: Meta's NLLB-200 distilled 1.3B, converted to CTranslate2 int8 (about 1.3 GB on disk, CPU).
- **Licence: CC-BY-NC 4.0, non-commercial use only.** Not on the Hugging Face hub behind a login: no account
  is needed.
- The download needs internet once (about 5.5 GB) and three extra packages for the conversion only:

```
python -m pip install -r FULL_CODE/requirements-mt.txt torch transformers huggingface_hub
python FULL_CODE/scripts/get_mt_model.py
```
The script downloads, converts into `models/nllb_ct2`, deletes the download, and translates one test line.
Afterwards the app runs offline with `ctranslate2` and `sentencepiece` only. To keep the model elsewhere, pass
`--out <folder>` and set the environment variable `CARESETU_MT_DIR` to that folder before starting the app.

Without the model, everything works the same, except that an advice line with no known Hindi is kept in English
inside the Hindi plan and flagged for the reviewer to translate.

### 3. Hindi audio (optional, only for the web app)

The approved Hindi sheet can be turned into an audio file for the family's phone. Two voices, either or both:
- **ElevenLabs (cloud; voice "George", chosen in our listening test).** Copy `FULL_CODE/.env.example` to `.env`
  in the repository root and put your key in it (or set `ELEVENLABS_API_KEY`). `.env` is in `.gitignore`.
- **Piper (offline; Hindi voice "pratham", about 64 MB, CC-BY-NC-SA).** Used when there is no key, and
  automatically when ElevenLabs cannot be reached:
  ```
  pip install -r FULL_CODE/requirements-audio.txt
  python FULL_CODE/scripts/get_voice_model.py
  ```
Without either, the audio box says how to set one up; nothing else changes.

## Run it

Regenerate the test submission (300 lines, validated against the official format and translation checks):
```
python FULL_CODE/scripts/make_submission.py
```

Score on dev with the official commands:
```
python FULL_CODE/scripts/make_submission.py --split dev --out dev_predictions.jsonl
python evaluate.py --submission dev_predictions.jsonl --truth data/dev_fact_key.jsonl
python -m json.tool score.json
```

Our own checks:
```
python -m pytest -q FULL_CODE/tests
python FULL_CODE/scripts/score_dev.py --subset all --no-record
python FULL_CODE/scripts/check_all.py
```
`score_dev.py` scores the build / holdout / all dev subsets. `check_all.py` runs all 2,000 summaries and reports
crashes, accounting alarms, copy share, foreign drug names and the Hindi checks (about 3 minutes).

Before every submission, run all the checks with one command (about 11 minutes; `--quick` skips the tests and
the 2,000-summary check and takes under a minute):
```
python FULL_CODE/scripts/pre_submit.py
```
It ends with **READY TO SUBMIT** (exit code 0) or **NOT READY** (exit code 1), listing every failed check:
- lint;
- tests;
- the committed test file has one valid line per test id;
- the code makes exactly the committed 300 lines again, with the optional translator switched off (as for
  the judges); any difference is listed by summary id and field;
- the official dev score is not below 1.0000, with 0 hard penalties;
- all 2,000 summaries: no crash, alarm or Hindi failure;
- no uncommitted changes, and the right folders at the top and in `.gitignore`.

Then build the team zip from the last commit (the same files a fresh `git clone` has):
```
python FULL_CODE/scripts/make_zip.py
```
It writes `outputs/ZE2K26052_H2.zip` (team ID ZE2K26052).

### Web app

```
cd FULL_CODE
python -m uvicorn app.main:app --port 8000
```
Open http://localhost:8000.

**No sign-in for a local run.** With no staff accounts (a fresh copy), the app opens in demo mode on
this computer: no sign-in page and no approval PIN. Staff sign-in starts as soon as an admin account exists
(or with `CARESETU_DEMO=0`, which opens `/setup` to make the first admin account).

**The flow (with staff accounts).** 1 **Sign in** (always the first page) → 2 **Upload** the summary (PDF, TXT, MD or JSON, or paste the
text) and choose the patient's language: Hindi (default) or Telugu; English is always included → 3 **Review and
approve** with your own PIN → 4 the **fridge sheet**, week timetable and voice in that language and in English only
(no third language is made, so no ElevenLabs credits are spent on it).

**Staff accounts (made by the admin).** Each doctor or nurse has a username and password to sign in, and their
own approval PIN (4 to 8 digits).
- **First start, on this computer:** with `CARESETU_DEMO=0` and no accounts, the login page opens `/setup`
  to make the first admin account. That page answers only on this computer and only until the first account exists.
- **The admin page** (`/admin`, the "Accounts" button top right): add or remove doctors, nurses and admins.
  Adding or removing needs the admin's own PIN. The last admin cannot be removed.
- **Stored as hashes only** in `outputs/accounts.json` (not in git): username, role, and salted PBKDF2-SHA256
  hashes of the password and the PIN. Approvals and logs record a random account id (`U-3f9a1c`), never a
  password or PIN.
- **Sign-in** ends when the browser closes, after 30 minutes with no click, or with "Sign out" (top right).
  5 wrong passwords or PINs from one browser lock entry for 5 minutes; 30 from all browsers together lock it
  for everyone (guessing). An approval, a Hindi correction, a source edit and a family link need the signed-in
  person's own PIN: another person's PIN is refused.
- **On Render** (whose free disk is wiped on every restart): the admin page shows a `CARESETU_ACCOUNTS` value
  (hashes only) to paste into the service's environment settings; it is loaded at every start. For the very
  first admin there, run `python FULL_CODE/scripts/add_account.py --add` and then `--export` on your computer.
- **Demo mode** (the default with no accounts): this computer only, no sign-in or PIN. Requests from other
  computers, or through a proxy or tunnel, still get no staff pages.

**Uploads.** PDFs are read with PyMuPDF: every page's text in reading order, and ruled tables as rows.
- **Checked:** 400 pack summaries turned into PDFs give exactly the same care plan as their text. On 100 PDFs
  whose long lines wrap (like a document saved from Word), the facts were the same in 97. In the other 3 the
  plan was flagged for review; no fact changed without a flag.
- **Refused, never guessed:** a scanned or photographed page, a page holding a large picture (a scanned table
  could hide a medicine), a password-protected PDF, and files over 5 MB. There is no OCR: it can misread a dose.
- **JSON:** one summary, as `{"text": "..."}`.

**Family link, QR and voice: one button.** On the approved sheet, the card "Family link, QR code and voice"
makes the link, prints its QR code and makes the voice in the patient's language and English (ElevenLabs, voice
George; Telugu with the eleven_v3 model) in the same press, after the reviewer PIN and the consent tick. Each voice file is made once per plan; pressing again
costs nothing. If ElevenLabs refuses (credits used up, key refused), the link still works and the card says
why, with the credits left and needed. The family link plays only the ElevenLabs voice, never the phone's own
voice or the offline one.
- **Family PIN = the day and month of discharge** (4 digits, DDMM: 10 June is 1006), taken from the summary's
  own discharge date. It is always on and is asked only when a phone opens the link (5 wrong = 5 minutes
  locked). All 2,000 pack summaries have a discharge date; a summary without one gets no family link.
- Limit: the printed sheet shows the discharge date, so the PIN guards the link (a forwarded link, a photo of
  the QR code) more than a lost paper sheet.

**Demo.** `FULL_CODE/docs/DEMO_SCRIPT.md` is a 5-minute script, rehearsed in the app. Before each run, stop
the app and run `python FULL_CODE/scripts/demo_reset.py`. It moves saved approvals and reviewer Hindi to
`outputs/demo_backup/` (nothing is deleted), so every plan starts locked again.

1. **Upload a summary** and choose the patient's language: Hindi or Telugu. English is always included.
2. **Review.** The source and the plan are shown side by side. Every flag says what the engine was unsure of and
   why. If the offline translator made any Hindi line, a box lists each one next to its English, in an edit
   box: a wrong line is corrected there. A Hindi line still in English can be translated by the reviewer once.
   Both kinds are checked (Hindi script; every number as in the English), and a correction is used instead of
   the machine Hindi from then on. It is saved (with the PIN's random id, never a name) in
   `outputs/hindi_memory.json` (Hindi script only; every number must match the English) and reused for later
   summaries. The reviewer can also correct the source text and run the engine again; this is logged and the
   new plan is reviewed again.
3. **Approve.** Tick every flagged item and the final check box, and type your own approval PIN. The fridge
   sheet then opens in the patient's language.
   Approvals are kept in `outputs/approvals.json`, tied to a fingerprint of the summary text. Every approval,
   edit, Hindi correction and refused PIN is appended to `outputs/approvals_log.jsonl`; a PIN is never
   written there. A change to the Hindi withdraws the approval: the plan must be approved again.
4. **Print.** The fridge sheet unlocks in English and the patient's language (Hindi or Telugu): warning signs, medicines, stops, visits, and the
   hospital's emergency phone number when the summary gives one. "Print / Save as PDF" prints page 1 (the
   sheet) and a back page with the home advice; "Print the 1-page sheet only" leaves the back page out.
   "Listen" reads the plan aloud with the browser's own voice; if the computer has no Hindi voice, the page
   says so instead of reading Hindi with an English voice. **Hindi audio for the family:** on the approved Hindi
   sheet, the reviewer makes an audio file (name and PIN; for ElevenLabs also a consent tick), plays it, and
   downloads it to send to the family's phone.
   - It speaks the sheet itself, in its order, with **every number as Hindi words** ("100.4" becomes
     "एक सौ दशमलव चार"); a voice reading digits can change them. Each spoken number is parsed back and must
     equal the sheet's, or no audio is made.
   - The patient's name, age, hospital and ids are never in it. "What the audio says" shows the exact text.
   - The file is tied to that exact text: a changed plan needs new audio, and an unapproved plan has none. The week page is a 7-day tick timetable that stops
   at the end of each course and shows each taper dose by day.

**Translator speed.** The app loads the translator in the background when it starts; the home page shows
"Offline translator: loading…", "ready" or "not installed".
- A summary with about 12 advice sentences the phrase bank does not know takes about 20–25 seconds on a laptop
  CPU. That is the translating and its checks, not the loading: more CPU threads did not make it faster.
- Every checked result is saved in `outputs/mt_cache.json` (only by the web app), so a sentence is never
  translated twice, even after a restart. The same summary pasted again: 23.2 s the first time, 2.1 s after a
  restart.
- The saved results are thrown away automatically when the translator's checks, its glossary or the model
  change.
- For a demo, paste each summary you will show once beforehand.

## How it works

```
summary.txt ─► normalize ─► sections ─► find_meds ─► fields ─► advice / follow-ups
                               │              │                       │
                       line model (only if    └──► no-drop accounting ◄┘
                       a heading is unknown)               │
                    care_plan (scorer-safe strings) ─► writer_en ─► writer_hi ─► readability
                                                          │
                                   self-check (official scorer rules) ─► one JSON line
```

- **sections**: recognises the five summary styles of the pack by their headings, and headings written in
  other words ("Medicines to continue at home", "When to rush back to hospital", "Next visits", "Food:").
- **find_meds**: reads medicines only from the discharge-medication section. Hospital-only drugs are never
  take-home medicines. STOP lines go only to the stop list. "Continue previous medicines for X" is repeated
  as written and never expanded into drug names. "Do not take / hold / withhold X" is never a medicine to take.
- **fields**: dose (mg, mcg, IU, units, ml, puffs, drops, half tablets, brand numbers such as `Pan 40`),
  frequency and slot pattern, timing (including clock times), duration (`x 5/7` → 5 days), tapers, split
  insulin, SOS with its reason and daily maximum. A wording it cannot read for certain (for example "to
  continue" with no end) is flagged, not guessed.
- **accounting**: every line of the medication section must be used exactly once, and every reference drug
  mentioned anywhere gets a label. Anything left over raises an alarm and locks the plan.
- **writer_en / writer_hi**: plain-language templates. Advice lines are reworded by phrase rules plus the
  official glossary. Hindi keeps drug names, doses and digits in Latin script and dates as YYYY-MM-DD. For
  each Hindi line, the engine tries in order:
  1. the phrase bank (every sentence of the 2,000 pack summaries);
  2. Hindi a reviewer typed earlier;
  3. the offline translator, if installed.
  A line none of them can give stays in English inside a Hindi frame, and is flagged.
- **offline translator** (`caresetu/mt_hi.py`, `mt_glossary.py`): only advice and warning lines, never
  diagnoses or medicines. Each machine line must pass a gate, or it is not used:
  - the same numbers;
  - Hindi script, with no half-English words;
  - "not" kept and none added;
  - fixed Hindi for about 100 medical words (so "pus", "calf", "jaundice" cannot drift);
  - a back-translation to English that keeps at least 80% of the content words.
  Every machine line is shown to the reviewer next to its English.
- **selfcheck**: runs the official scorer's own format, copy-share and translation checks on every line.
- **line model** (`caresetu/linemodel.py`, `linefill.py`): for summaries whose headings the rules still do
  not know (renamed, missing, Markdown). A multinomial logistic regression labels every line (medicine,
  stop, warning sign, follow-up, diet, ...). It only *finds* lines; the rules then read every value from them.
  It never runs when all headings are known (every pack summary, so the scored output is the rules' alone),
  and every plan it helped build is flagged for the reviewer. Trained on the rule engine's labels for the
  2,000 summaries plus 6,000 generated rewrites of them in other formats (`scripts/ml_build_data.py`,
  `scripts/ml_train.py`).
  - **Training data and the test set.** The final model was trained on the *text* of all 2,000 summaries,
    including the 300 test ones. Its labels come from our own rules, never from the answer key
    (`dev_fact_key.jsonl` is read only by the scoring scripts). It does not affect any score: it is used on **0 of the 2,000** pack
    summaries, because they all have known headings (measured on 2026-12-18). The honest measure of the
    model is leave-one-style-out: each of the 5 doctor styles is tested by a model that never saw it
    (`python FULL_CODE/scripts/ml_train.py --loso`).
  - Features are cached as JSON, and the model is a NumPy `.npz` file loaded with pickle turned off, so
    loading either one cannot run code.

## Robustness to other formats

Measured, not assumed (logs in `FULL_CODE/docs/STATUS.md`):

- **Generated rewrites of the 200 dev summaries** (600 rewrites, measured in v2.6). The rewrites rename, drop or lower-case headings, turn
  tables into lists, write codes as words, and change bullets, case, spacing and section order.
  - Medicines found: 33% with the rules alone, 99.9% with the line model.
  - Dose, frequency and duration identical to the original plan for 99.9% of medicines.
  - 0 invented medicines and 0 silent errors (a wrong plan with no flag).
- **Six hand-written summaries in formats unlike the pack** (`FULL_CODE/tests/fixtures/stress/`,
  `scripts/ml_stress.py`, and `tests/test_stress_formats.py` runs all six on every test run):
  - all 6 are read fully correctly: every medicine, dose, frequency, duration, stop and follow-up date;
  - every one is still locked until a reviewer approves it, like every plan;
  - the last two to be fixed (v2.14) were several medicines in one sentence, and a terse
    'F/u Obs OPD 12.06.2026' line whose date was missed.
- **Two more hand-written summaries** (a cardiac case and a knee replacement, not in the pack). Each one found
  general bugs; they were fixed with tests (v2.7, v2.10 in STATUS.md). The knee summary still leaves 2 review
  items on purpose: "to continue" with no end date, and 2 advice lines the translator gets wrong. Both stay in
  English and are flagged.

## Limitations

These are honest limits of a hackathon tool built on synthetic data:

- **Fitted to the pack.** The rules are fitted to the five summary styles of this synthetic pack. Other
  layouts are found by the line model. Several medicines in one sentence are split only when each one
  follows a ',' or ';' with its own amount. A line the rules still cannot read (medicines joined by 'and', an
  unknown table column) is flagged for the reviewer, not read.
- **Hindi for new sentences.** The phrase bank covers every sentence in the 2,000 pack summaries. For new
  sentences, the offline translator can still pass a line that is subtly wrong; that is why every machine
  line is shown to the reviewer.
- **Hindi review.** The Hindi has been checked by automatic tests and the official translation checks, not
  by a native-speaking clinician. A printable checking sheet for a Hindi reader is ready
  (`python FULL_CODE/scripts/hindi_check_sheet.py`); it has not been filled in yet.
- **Sign-in is a demo-grade safeguard.** Accounts have hashed passwords and PINs, signed session cookies and
  lockouts. But on this computer the forms go over plain HTTP (Render serves HTTPS), and anyone who can change
  the files in `outputs/` can change the accounts or the log. A hospital would need its own staff login (single
  sign-on), HTTPS everywhere and a tamper-proof audit store.
- **Translator licence.** It is non-commercial (CC-BY-NC 4.0). A real deployment would need a model with a
  commercial licence.
- **Hindi audio.** ElevenLabs is a cloud service: the plan's medical text (never the name or ids) leaves the
  computer, only after the reviewer's consent tick. A hospital would need a data agreement with it, or the
  offline voice. Its pronunciation of drug names and numbers has been listened to on test lines only, not
  checked by a native speaker on every plan. The offline file is a WAV (about 8 MB for 3 minutes).
- **Pasted text.** The web app refuses an empty paste or one over 50,000 characters (the pack's longest
  summary is 5,341). It runs on one computer for one reviewer at a time; it is not built for public access.
- **Not medical advice.** Every plan must be checked by the treating clinician (see
  `FULL_CODE/docs/RESPONSIBILITY.md`).

More: `FULL_CODE/docs/WHO_READS_THIS.md`, `ASSUMPTIONS.md`, `RESPONSIBILITY.md`, `DEMO_SCRIPT.md`, `DECISIONS.md`, `STATUS.md`.

## AI usage

**Inside the product.** No large language model reads a summary or writes a plan. Every medicine, dose,
frequency, duration and date is read by the rules in `FULL_CODE/caresetu/`.

| Model or API | Used for | Where it runs | Needed for the scored submission? |
|---|---|---|---|
| Our line model (logistic regression, NumPy) | Finding medicine and other lines when headings are unknown; never reads values | On the computer | No (used on 0 pack summaries) |
| Meta NLLB-200 distilled 1.3B | Hindi for English advice lines the phrase bank does not know; checked line by line | On the computer, optional | No |
| ElevenLabs text-to-speech, eleven_multilingual_v2, voice George | Hindi audio of an approved plan | Cloud, optional, after a consent tick | No |
| Piper, voice hi_IN-pratham-medium | Hindi audio without the cloud | On the computer, optional | No |

**To build it.** The code, tests and documents were written with an AI coding assistant, **Claude Code
(Anthropic, Claude models)**, under the team's direction. The rules it was given and the work plan are in
`FULL_CODE/docs/build/` (CLAUDE.md, ROADMAP.md).

## Originality

- The team declares that all application code in this repository was written for this hackathon: no code
  from past projects or other hackathons, and none copied from another team.
- No templates or starter code were used. The official `evaluate.py` is not copied: `selfcheck.py` imports
  it read-only to run its checks. The glossary and drug reference come only from the official pack.
- The git history is kept as it was written; no commit has been rewritten.

## Deploy

On Render with Docker: see `FULL_CODE/docs/DEPLOY.md` (PIN sign-in, reviewer PINs from a secret, QR on
the Render address).

## Licences

| Package or asset | Licence | Used for |
|---|---|---|
| numpy | BSD-3-Clause (bundled parts: 0BSD, MIT, Zlib, CC0-1.0) | line model, maths |
| textstat | MIT | readability grade |
| FastAPI | MIT | web app |
| Starlette, uvicorn | BSD-3-Clause | web app server |
| Jinja2 | BSD-3-Clause | web page templates |
| python-multipart | Apache-2.0 | web forms and file uploads |
| PyMuPDF 1.28.2 | AGPL-3.0 (or Artifex commercial licence) | reading uploaded PDFs |
| pydantic | MIT | FastAPI request checks |
| httpx | BSD-3-Clause | tests of the web app |
| pytest, ruff | MIT | tests and lint |
| ctranslate2 (optional) | MIT | running the translator |
| sentencepiece (optional) | Apache-2.0 | translator tokens |
| torch, transformers, huggingface_hub (optional, one-time conversion) | BSD-style / Apache-2.0 | converting the translator |
| NLLB-200 distilled 1.3B (optional model) | CC-BY-NC 4.0, non-commercial | Hindi translation |
| piper-tts (optional) | GPL-3.0-or-later; installed separately, not bundled | offline Hindi audio |
| hi_IN-pratham-medium voice (optional) | CC-BY-NC-SA 4.0 | offline Hindi audio |
| ElevenLabs API (optional) | ElevenLabs terms of service | cloud Hindi audio |
| segno 1.6.6 | BSD-3-Clause | QR code of the family link on the fridge sheet |
| Noto Sans Devanagari font | SIL Open Font Licence 1.1 (licence file bundled) | Hindi on screen and in print |

Versions are pinned in `FULL_CODE/requirements-lock.txt`. Licences were read from each installed package's
own metadata on 2026-12-18.
