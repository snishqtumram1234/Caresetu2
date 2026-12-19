# STATUS — read this first

## v2.30 (2026-12-19): English always, plus one patient language (Hindi or Telugu)

- Upload page: the patient's language is Hindi (default) or Telugu. English is no longer a choice: it is always
  included (shown as a fixed, ticked "English, always included" box).
- After approval, the fridge sheet, week page, offline copy, family link and voice exist only in English and the
  chosen language. The third language is linked nowhere (review page, sheet, week, family page), and asking for it
  in the address shows the patient's language instead. The voice is made in those two languages only, so no
  ElevenLabs credits go to the third (tested: a Telugu plan makes Telugu + English, a Hindi plan Hindi + English).
- A pack id opened from /samples (no language chosen) is Hindi + English, as before.
- Tests: 971 passed (new: English always given and Hindi the default; only the plan's two languages are offered).
  In this session's sandbox the readability library needs NLTK_DATA pointed at the app's private AppData copy of
  nltk_data; this is the test machine, not the code.

## v2.29 (2026-12-19): new flow: sign in -> upload + language -> approve with your PIN -> sheet

- **Page 1, sign in (always first):** username and password. Accounts (doctor, nurse, admin) are made by the
  admin on `/admin`; each has its own approval PIN. Passwords and PINs are stored as salted PBKDF2 hashes in
  outputs/accounts.json; logs and approvals keep a random account id. First start on this computer:
  `/setup` makes the admin (never from another computer). On Render: `CARESETU_ACCOUNTS` (hashes only), shown
  on the admin page and made by `scripts/add_account.py --export`. The PIN-only list (reviewers.py,
  add_reviewer.py, `CARESETU_REVIEWERS`) is removed.
- **Page 2, upload:** PDF (PyMuPDF 1.28.2: text in reading order, ruled tables as "| a | b |" rows), TXT, MD or
  JSON, or pasted text; the patient's language: English (default), Hindi or Telugu (changed in v2.30). A scanned page, a large
  picture, a password-protected PDF or a file over 5 MB is refused with a reason; no OCR.
  - 400 pack summaries as PDFs: the same care plan as their text in all 400.
  - 100 PDFs with wrapped lines (A4, like a Word document): the same facts in 97. In the other 3 the plan was
    flagged for review; no fact changed without a flag. A sentence split by a wrap stays in English and is
    flagged (seen in the browser check).
- **Page 3, review and approve:** an approval, Hindi correction, edit or family link needs the signed-in
  person's own PIN; another person's PIN is refused. After approval the sheet opens in the chosen language.
- **Page 4:** the sheet and week page open in the chosen language. The voice is made in that language and in
  English (English only when English was chosen).
- **Telugu:** the user reports that a Telugu reader checked the wording, so Telugu is on by default
  (`CARESETU_TELUGU=0` hides it) and the draft banner is gone. Lines the Telugu bank has no wording for still
  stay in English and are counted on the sheet. The signed checking sheets are not in the repository.
- Known gap: the review page flags lines the Hindi sheet keeps in English, but not the Telugu ones; for a
  Telugu patient those are shown only on the sheet (a banner with the count).
- Tests: test_reviewers.py became test_accounts.py (every PIN-sign-in test rewritten for accounts, plus
  setup, admin page, Render secret, lockouts); new test_upload.py. Browser-checked on a throwaway local
  server: setup -> admin adds a doctor -> sign out -> doctor signs in -> PDF upload in Telugu -> wrong PIN
  refused -> own PIN approves -> Telugu sheet. DEMO_SCRIPT.md still describes the old screens (rewritten last).

## Telugu draft, step 2 (2026-12-19): writer, speech and screens, switched off

- Off unless the server is started with `CARESETU_TELUGU=1`. Off (the default, and on Render): no Telugu link,
  `?lang=te` shows the Hindi sheet, the family-link button makes Hindi and English only. Nothing changes.
- `caresetu/writer_te.py` builds the Telugu plan from the same `res.plan` as Hindi, at view time. The engine,
  `pipeline.process`, the Hindi text and the submission do not import it. Drug names stay in Latin script,
  every number stays a digit, and a sentence the bank does not know stays in English after the "ask your
  doctor" line and is counted on the sheet (the demo summary has 5 such free-form lines). No machine translation.
- `caresetu/speech_te.py`: numbers as Telugu words (ఐదు వందలు, నూట ఎనభై, వంద పాయింట్ నాలుగు, అర, ...).
  Same checks as Hindi: the spoken numbers must equal the sheet's numbers, or no audio is made.
- On (`CARESETU_TELUGU=1`): a తెలుగు button on the sheet, week and family pages; a "Telugu draft: not yet
  checked" banner on every Telugu sheet; the family-link button also makes Telugu audio with ElevenLabs
  `eleven_v3` (Telugu is not in `eleven_multilingual_v2`), the same George voice. Hindi and English keep v2.
- All 2,000 pack summaries: 0 crashes, 0 Telugu speech checks refused (one fix: "30/70." at a sentence end
  is now read as a fraction), 0 Telugu sheets with an English line, numbers equal to the Hindi plan's.
- 19 new tests (`tests/test_telugu.py`: switch off changes nothing, Telugu pages and voice when on, v3 for
  Telugu only, number words, a changed number refused). 947 tests pass. Checked in the browser on a
  throwaway local server (sheet, medicine table, week page).
- Still needed before switching it on for families: a Telugu reader signs sheets 1 and 2; ElevenLabs credits
  (none spent); optionally the Noto Sans Telugu font (the system Telugu font is used now).

## Telugu draft (2026-12-18): phrase bank and checking sheet 2, not used yet

- `caresetu/phrases_te.py`: a Telugu bank with every key of the Hindi bank (148 advice sentences, 54 medicine
  purposes, 18 stop reasons, 19 "when needed" reasons, 15 places, 29 visit purposes, 12 tests, 62 diagnosis
  rules with the same patterns, 43 screen words, 30 short words, months, days, sentence templates, Telugu
  number words for the audio). Nothing in the app, the engine or the submission imports it.
- Not checked by a Telugu reader. The first Telugu sheet (72 lines, blank, unsigned) is used as written,
  except line 46 ("unevenly" was "క్రమం తప్పకుండా" = regularly: fixed) and lines 8, 13, 37 (plainer words).
- `scripts/telugu_check_sheet.py` makes sheet 2 (486 lines not on sheet 1, incl. 74 real diagnosis lines;
  all 4,039 diagnosis lines of the pack match a rule, none keeps an English word). 55 new tests
  (same keys as Hindi, numbers kept, no drug added, the line-46 fix). 928 tests pass.
- Still to do before a Telugu sheet or audio: a native reader signs sheets 1 and 2; a Telugu writer and
  speech module; the Noto Sans Telugu font; ElevenLabs eleven_v3 for Telugu (and credits).

## v2.28 (2026-12-18): the PIN is asked at the start; lock button

- The sign-in cookie is now a browser-session cookie (closing the browser ends it) and ends after 30 minutes
  with no click (each staff page view moves it forward); it was 12 hours and survived a closed browser.
- "🔒 Lock · PIN page" at the top right of every staff page signs out and opens the PIN page.
- 873 tests pass (3 new: session cookie and idle sign-out, the lock button, no button in demo mode).

## v2.27 (2026-12-18): one card for family link, QR and voice; family PIN = discharge day and month

- The sheet's separate audio card is gone. The card "Family link, QR code and voice" makes the link, prints the
  QR and makes the voice (Hindi + English, ElevenLabs) in one press: reviewer PIN + consent tick. Each file is
  made once per plan; pressing again sends nothing. If ElevenLabs refuses, the link still works and the card
  says why in words. The family link never uses the offline voice or the phone's own voice.
- Family PIN = the discharge day and month (DDMM), from the summary's own discharge date; always on; asked only
  when a phone opens the link (5 wrong = 5 min lock; pressing the button again keeps the same PIN, so phones
  already open stay open). It replaces the optional code and the v2.26 year-of-birth audio PIN
  (`app/birthyear.py` removed; `app/familypin.py`). Links made earlier without a PIN no longer open.
- Measured: 2,000 of 2,000 pack summaries have a discharge date; the 3 sample rewrites give 1405, 1006, 1804.
  The free-form demo note has no discharge date the engine reads, so it gets no family link (said on screen).
- Limit: the printed sheet shows the discharge date, so the PIN guards a forwarded link or a photo of the QR
  more than a lost paper sheet.
- ElevenLabs on 2026-12-18: 1,247 credits left of 10,000; the 3 samples need 13,860 (Hindi + English). No
  voice was made; nothing was charged (the request is refused before any audio is made).

## v2.26 (2026-12-18): PIN only; year-of-birth audio PIN; Hindi + English ElevenLabs; column lines

- **PIN only, no names.** Staff sign in with a reviewer PIN (`/login`); approve, save Hindi, edit and family
  link need the PIN again. `outputs/reviewers.json` holds a random id and a PBKDF2 hash per PIN, nothing else.
  Lock: 5 wrong PINs per browser, or 30 from all browsers, for 5 minutes. The Render staff password is gone
  (`CARESETU_REVIEWERS` = "2580; 7391"; older "Name=PIN" values still work, names ignored). Names already
  saved in approvals and family links were replaced by `R-before-pin-only`; the append-only audit log
  `outputs/approvals_log.jsonl` was not rewritten (older lines still hold the names typed then).
- **Audio PIN = the patient's year of birth** (`app/birthyear.py`): admission year (else discharge year)
  minus age; both possible years are accepted because the birthday is not in the summary. Measured: all
  2,000 pack summaries have an age and a date (2,000 of 2,000 have an audio PIN). The 3 sample rewrites:
  1976/1977, 1971/1972, 1966/1967. The free-form demo note (`docs/demo_new_summary.txt`) has no age the
  engine reads, so its audio is refused with a message, never guessed.
- **Hindi + English audio** (ElevenLabs, voice George): `caresetu/speech_en.py` builds the English speech
  from the approved English sheet (no name, age, hospital or ids; 0 of 2,000 summaries fail its check).
  The offline Piper voice makes Hindi only. **The family link plays only the ElevenLabs file**, after the
  family types the year of birth; the phone's own voice is not used there.
- **Column lines**: dark 2 px lines around Morning / Afternoon / Night on the fridge sheet, light lines
  between other columns; stronger lines between days on the week timetable.
- Checks: `pre_submit.py`: lint PASS; 873 tests pass; 300 test lines identical; dev PRIMARY 1.0000;
  all 2,000: crashes 0, alarms 0, Hindi failing 0. The scored engine was not changed.

## v2.24 (2026-12-18): engine on 6,000 rewritten summaries

The engine was run on the 6,000 generated format rewrites of the pack (`outputs/ml/lines.jsonl`); the 600
rewrites of the 200 dev summaries were scored with the official `evaluate.py` against the original's answer key.

| | before | after |
|---|---|---|
| crashes | 0 | 0 |
| dev rewrites below 1 (of 600) | 11 (PRIMARY 0.9757 / 0.9875 / 0.9959) | **0** (1.0000 x 3) |
| rewrites with a real fact change (of 6,000) | 466 | 310 |
| medicine dropped / added | 103 / 170 | **0** / 37 |
| medicine-level change with no alarm | 40 | **0** |
| nothing shown to the reviewer | 44 (strength missing on a stopped drug) | 48 (same kind) |

Every rule fires on 0 of the 2,000 pack summaries (measured), so the scored output did not change: pre_submit
all 300 test lines identical, dev PRIMARY 1.0000, all 2,000 alarms 0, 856 tests pass. Still open: a stopped
drug can lose its strength ('Stop Aspirin 75 mg' -> 'Stop Aspirin') in some rewrites; tapers written in some
rewritten forms keep only the first step (14 rewrites, each with an alarm).

## v2.23 (2026-12-18): new frontend, one-page sheet, family link + QR, offline copy

- **Frontend** rebuilt to the design PDF: stepper, id filter, paste counter, review progress meter, PIN show/hide,
  source-line jump, Hindi number hint, phone layout. Field names and server checks unchanged.
- **One-page fridge sheet** (user's request): advice moved onto page 1; long sheets print smaller (down to 82 %,
  about 9.4 pt), never cut. Measured with Edge print-to-PDF / the sheet's own fit script: 400 sheets, 0 need 2
  pages; 94 of 100 random at full size. The old ">= 11 pt" promise now holds only for sheets that fit at full size.
- **Family link + QR** (`app/share.py`, `/f/<token>`), optional 4-digit code, noindex, preview robots blocked,
  staff pages local-only, offline HTML with audio (`/sheet/<id>/offline`). New dependency: segno 1.6.6 (BSD).
- **Not yet verified on a real phone.** The app must run with `--host 0.0.0.0` and the phone must be on the same
  Wi-Fi / hotspot; Windows Firewall must allow Python on that network.
- Proof: 837 tests pass (11 new in `test_share.py`), ruff clean, dev score 1.0000, all 2,000 summaries clean.

## FINAL SUMMARY (2026-12-16) — all 15 chunks (00–14) done, nothing BLOCKED
**What you must do:**
1. Upload `outputs/ZE2K26052_H2.zip` (team ID ZE2K26052; `make_zip.py` writes this name). The zip holds exactly
   `README.md`, `.gitignore`, `submission/H2_predictions.jsonl` (300 lines = data/test_ids.csv), `FULL_CODE/`
   (77 files, the committed bytes of tag v2.0).
2. Push to GitHub yourself (no remote was added; nothing was pushed). Tags: chunk-00 … chunk-14, v2.0.
3. Optional: add a LICENSE file at the top level (allowed by the rules; none added).

**Fridge-sheet audit fixes (2026-12-16, tag v2.2).** A read-only audit of all 2,000 summaries
(outputs/audit/) found three gaps; all fixed in `caresetu/sheet_notes.py` (EN + HI, numbers only from the source):
- Taper step days on the sheet ("How to step down: 40 mg for 5 days → 30 mg for 3 days → … → then stop"): 87 tapers
  (12 table tapers now also read "then stop" from their last row).
- Product strength exactly as written ("Strength on the pack: 6/200 mcg", "0.5%", "Iron 60 mg + Folic acid 500 mcg",
  "Budamate 200"): 546 medicines. Never taken from the drug reference; not shown if the line does not write it.
- Tests not ready at discharge ("HPE: awaited", 200 summaries): stated as a fact in a "Test results not ready yet"
  box on the sheet and as a "Remarks" note on the review screen (v2.3: a remark, not an item to tick, at the
  user's request). No instruction is added.
- Checks: dev 200 still 1.0000, 0 penalties; 2,000 summaries 0 crashes / alarms, Hindi all pass; 458 tests.
  Submission: byte-identical to v2.1 (the remark is not written into the submission).
- Not fixed (judged minor): diagnosis not on the sheet; "ER" dropped from 70 generic names; "(POD n)" dropped.

**Post-v2.0 fix (2026-12-16, tag v2.1) — two gaps found by reading a test fridge sheet by eye:**
- Bracket instructions after a medicine were parsed but never written: 1,281 of them in the 2,000 summaries
  (e.g. "under the tongue …, may repeat every 5 min, max 3", "dose as per INR", "keep 4 h apart from calcium /
  iron", "both eyes", "via spacer"). New `caresetu/extras.py`: 17 pattern rules, English + Hindi, numbers only
  from the source; unknown ones are kept in plain English and flagged (`extra_instruction_unknown`).
  Sublingual (SL) medicines now say "under the tongue" (170 medicines). Written in the plan text, the
  `how_to_take_plain` field, the Hindi text and the fridge sheet.
- The fridge sheet now has Food / Activity / Wound care / Other advice boxes (every source line).
- Checks: dev 200 still 1.0000, 0 penalties; 2,000 summaries 0 crashes / alarms / flags / Hindi fall-backs;
  441 tests. 99 of 300 test lines changed, wording only (no scored field changed). Zip rebuilt from v2.1.
- Not measured: whether a long sheet (9+ medicines and all advice) still prints on one A4 page.

**Scores (official evaluate.py):** dev 200 = **1.0000** (build 150 = 1.0000, holdout 50 = 1.0000), 0 hard
penalties, 0 Hindi translation failures. Official baseline on dev = 0.5198. The hidden-test score is unknown;
the holdout was never tuned on, but all dev summaries share the five pack templates (see SCORES.md caveats).
**All 2,000 summaries:** 0 crashes, 0 accounting alarms, 0 Hindi fall-back lines, EN copy share max 0.27,
FK grade mean 6.6. **Tests:** 419 passed; ruff clean.

**Fresh-clone check (Chunk 14):** `git clone` → new venv → `pip install -r FULL_CODE/requirements.txt` →
`python FULL_CODE/scripts/get_pack.py` (downloaded from the official URL) → `make_submission.py` gave a file
byte-identical to the committed one; the official dev commands gave 1.0000; 419 tests passed. Note: with
`core.autocrlf=true` (your global git setting) a Windows checkout turns LF into CRLF, so git may show the
submission as "modified" after regeneration although the content (and the committed blob) is identical.
The zip is built from the committed blobs, so it always has the exact LF bytes.

**Demo:** follow `FULL_CODE/docs/DEMO_SCRIPT.md` (H2S-9U1YB63F: review → approve → Hindi fridge sheet → Listen →
week page → official score). Start: `cd FULL_CODE` then `python -m uvicorn app.main:app --port 8000`.

**Known limits:** rules are fitted to this pack's 5 summary styles and closed advice vocabulary; Hindi is a
phrase bank (unknown lines stay English in a Hindi frame and are flagged); web-app approvals live in memory
(no DB / login by design); `CLAUDE.md`, `ROADMAP.md`, `.claude/settings.json` now live in
`FULL_CODE/docs/build/` (your local `.claude/launch.json` for the browser preview stays git-ignored).

## Chunk 14 — Final packaging check (2026-12-16) — DONE
- git mv of CLAUDE.md, ROADMAP.md, .claude/ into FULL_CODE/docs/build/. Structure check: tracked top level =
  .gitignore, FULL_CODE, README.md, submission; submission 300 unique ids = test_ids.csv.
- Fresh clone + byte-identical regeneration + zip as in the summary above. Tag v2.0.

Newest entry first. Read this first.

## Chunk 13 — Docs for judges (2026-12-16) — DONE
- `README.md` (repo root): what it is, results table, layout, setup, getting the pack, every command, web app,
  architecture, limitations. `docs/ASSUMPTIONS.md` (framing, why rules, what we infer / never infer),
  `docs/RESPONSIBILITY.md` (approval gate, flags and alarms table, escalation, limits), `docs/DEMO_SCRIPT.md`
  (5-minute demo on H2S-9U1YB63F; quotes checked against the source), `docs/SCORES.md` final.
- New `scripts/get_pack.py`: downloads / unpacks the official zip into the repo root with Python only; writes
  the pack README as PACK_README.md (never over our README); refuses unsafe paths (tested).
- Every README command run as written: get_pack (with the local zip), make_submission (valid, file unchanged),
  official dev commands (1.0000), pytest, score_dev, check_all, uvicorn from FULL_CODE (page 200 OK).
  Fresh venv + download are run in Chunk 14's fresh-clone test.
- App fixes found while writing the demo: stop box now shows the reason; review list shows each flag once
  (medicine flags were listed twice) and alarms with their line text. New test: the gate stays locked until
  every flag and alarm is ticked.
- Tests: 419 passed; ruff clean. Next: Chunk 14 — final packaging check.

## Chunk 12 — Web app: clinician review + fridge sheet (2026-12-16) — DONE
- FastAPI + Jinja2 + one CSS file (`FULL_CODE/app/`), same `pipeline.process()` as the submission; no database,
  no login (approvals and pasted texts live in memory). Start: `cd FULL_CODE` then `python -m uvicorn app.main:app`.
- `/` open by id (dev / test / unlabelled) or paste a summary. `/review/<id>`: source left (medicine lines green,
  stop lines red), plan right (each medicine with its source line and flags), flags + accounting alarms on top;
  the clinician ticks every flagged item and a final "I have compared…" box before the sheet unlocks.
  `/sheet/<id>?lang=hi|en`: A4 print sheet (print CSS, ≥ 14 pt): red warning box first, colour dot per medicine,
  slot ticks only when the source gives slots, food timing, how long, stop box, visits, phone placeholder,
  approval stamp, "Listen" button (browser speech synthesis, hi-IN voice if present). `/week/<id>`: 7-day tick
  table (slot rows, or as many boxes a day as doses; weekly = one box; SOS medicines listed apart).
  Locked pages show "NOT YET APPROVED" and no medicine content.
- Checked in the browser pane on H2S-9U1YB63F (inhalers, prednisolone taper, SOS with daily max, stop line):
  review highlights 4 medicine lines + 1 stop line; Hindi sheet and week page render correctly. Fixed after
  looking: age unit on the sheet; twice-a-day medicines without slots now get 2 boxes a day on the week page.
- Saved pages: `outputs/app_pages/H2S-9U1YB63F_{review,sheet_locked,sheet_hi,sheet_en,week_hi,week_en}.html`
  and the same for H2S-00WCDYNM (`python FULL_CODE/scripts/save_app_pages.py <id>`).
- Tests: 416 passed (6 app tests: every route 200, medicines shown, approval gate, SOS apart, 404); ruff clean;
  build-150 still 1.0000.
- Next: Chunk 13 — docs for judges.

## Chunk 11 — Full scoring and hardening (2026-12-16) — DONE (fix rounds used: 0 of 8)
- **T-build met** (build-150 PRIMARY 1.0000, 0 penalties), **T-hold met** (holdout-50 1.0000, 0 penalties),
  **T-all met** (2,000 summaries: 0 crashes, 0 accounting alarms). Official command line on dev-200
  (`evaluate.py --submission dev_predictions.jsonl --truth data/dev_fact_key.jsonl`): 1.0000.
- `failure_report.py`: ranked buckets (dropped, invented, dose, freq, duration, follow-up, stop, text-EN,
  text-HI) with one example each → all buckets empty on build, holdout and all-dev.
- `submission/H2_predictions.jsonl` regenerated for the 300 test ids: 300 lines, 300 unique ids = test_ids.csv,
  UTF-8, official format validator + translation check pass on every line; two runs byte-identical.
  `make_submission.py` now validates and exits non-zero on any problem.
- Robustness tests: empty / garbage / truncated table / CRLF / unknown drug / impossible date / 20k-char inputs
  → never raises, always a valid line; unknown drug never invented; output deterministic.
- SCORES.md has the final table plus an honest note on what 1.0 does and does not mean.
- Tests: 410 passed; ruff clean. Note: check_all.py now takes ~2–3 min (translation checks on 2,000).
- Next: Chunk 12 — web app (clinician review + fridge sheet).

## Chunk 10 — Hindi plan (2026-12-16) — DONE (fix rounds used: 1 of 5)
- `phrases_hi.py` (style of the 50 gold Hindi plans): headings, frequency / timing / duration / dose-form words,
  Hindi purpose for all 81 reference drugs, stop reasons, places, visit purposes, tests, an advice translation
  memory keyed on our own plain-English sentences (148 distinct in 2,000 summaries), and diagnosis term rules
  (leftmost-longest, with number / date groups; covers all 74 diagnosis patterns).
- `writer_hi.py`: same content and order as English; drug names, doses, numbers in Latin with Western digits;
  dates YYYY-MM-DD (+ Hindi weekday). A sentence the bank does not know is kept in English inside a Hindi frame
  and flagged `hindi_fallback` for review (never dropped). Today: 0 such lines on 2,000.
- Scores: build-150 PRIMARY **1.0000**, holdout-50 PRIMARY **1.0000** (structured 1.0, EN and Hindi coverage
  1.0, 0 translations failing, 0 penalties).
- All 2,000 Hindi texts pass the official translation check: min native share 0.881 (≥ 0.50), max Latin-word
  share 0.015 (≤ 0.35), max top-word 0.049 (≤ 0.15), length ratio 0.93–1.04 (0.4–3.0), ≥ 19 function words (≥ 3);
  Hindi copy share max 0.033. Every diagnosis line fully translated.
- Bug found by the new tests: one purpose key had capital 'INR' → acenocoumarol purpose missing in Hindi; fixed.
- Tests: 399 passed; ruff clean. Next: Chunk 11 — full scoring, hardening, final submission file.

## Chunk 09 — English plain-language plan + readability (2026-12-16) — DONE (fix rounds used: 2 of 5)
- `writer_en.py`: gold-style layout (title, name/age, discharge date, why in hospital, medicines one block
  each: `N. Name dose` line, how-to line, daily max on its own line, purpose from drug_reference; continue-previous
  note; stop list; warning signs; food; activity; wound care; other advice; visits with ISO date + weekday words;
  emergency and "show this to your doctor" lines).
- `plain_en.py`: plain-English rewording by phrase rules (leftmost-longest match, so a whole phrase always beats
  a single-word rule) + glossary expansion in brackets. A rule is skipped if it would add a drug name or a
  number the line does not hold. All 227 distinct advice lines in the 2,000 summaries reviewed by eye after the
  rules (3 meaning errors found and fixed: 'fever > 3 days', 'mg/dl' split, 'yellow discolouration').
- `selfcheck.py`: copy share, foreign-drug check, format check; `check_all.py` now reports them for all 2,000.
- Scores: build-150 PRIMARY **0.9000** (structured 1.0, English text coverage 1.0, Hindi still a placeholder → 0);
  holdout-50 PRIMARY 0.9000, English coverage 1.0, 0 penalties.
- All 2,000: copy share EN mean 0.137, max 0.272 (limit 0.50, target ≤ 0.30); 0 foreign drug names; FK grade
  mean 6.62, max 8.52; 0 format errors; 0 crashes; 0 alarms. Tests: 231 passed; ruff clean.
- Next: Chunk 10 — Hindi plan.

## Chunk 08 — Structured care_plan (2026-12-16) — DONE (fix rounds used: 0 of 6)
- `care_plan.py`: names `Generic (Brand)` (no amount in the name), dose strings for every shape (plain mg,
  ½ tablet of strength (amount), split insulin per meal, taper `40 mg, then 30 mg…`, puffs, drops, ointment = no
  number), frequency code + 0/1 slot pattern, one duration (days / weeks / months as written, till next review,
  lifelong, none for SOS), timing words, a plain `how_to_take_plain` sentence (daily max only there), stop
  entries `Generic (Brand) strength`, follow-ups with ISO dates, extra keys (wound_care, other_advice,
  continue_previous, flags).
- Scores (text part still 0: writers are placeholders until Chunks 09/10): build-150 PRIMARY 0.8000,
  structured **1.0000**, 0 hard penalties; holdout-50 PRIMARY 0.8000, structured 1.0000, 0 penalties.
- check_all 2,000: 0 crashes, 0 alarms. Tests: 214 passed (each dose shape checked with evaluate.py's own
  dose_ok / freq_class / dur_parse); ruff clean.
- Next: Chunk 09 — English plain-language text + readability.

## Chunk 07 — Dates, follow-ups, advice (2026-12-16) — DONE (fix rounds used: 2 of 4)
- `dates.py` (all day-first formats → ISO, with tests), `advice.py`: warning signs / diet / activity / wound
  care / other advice kept line by line as written; follow-ups only from the follow-up section, in 4 line
  shapes (purpose - OPD on date; OPD on date - purpose [with tests]; purpose in OPD on date. Please bring: …;
  test done on date at lab) with date, with whom, purpose, tests to bring.
- build-150 and holdout-50: follow-up dates, with whom, purpose, tests **all exact**; all five advice lists
  exact. All 2,000: every follow-up line has exactly one date; 0 crashes, 0 alarms.
- Tests: 197 passed; ruff clean.
- Next: Chunk 08 — the structured care_plan (scorer-safe strings).

## Chunk 06 — Read the fields (2026-12-16) — DONE (fix rounds used: 2 of 8)
- `fields.py`: dose (mg/mcg/IU/units/ml, brand numbers via reference units, half tablets, puffs/drops/tablets,
  split insulin as `12-0-6 U` or per meal), frequency code + slot pattern (codes, slots, narrative, SOS, weekly,
  time-of-day words), timing (fact-key vocabulary), duration (x N/7 /52 /12, days/weeks/months/years, lifelong,
  till review; none for SOS), tapers (one line or table 'then' rows), SOS indication, daily max, extra
  instructions, route. Review flags when a field cannot be read.
- build-150: dose_value, dose_unit, dose_quantity, slot_doses, frequency_code, slot_pattern, timing,
  duration_type, duration_days, is_sos, taper all **697/697 (100%)**; strength 693/697 (the 4 misses are the
  Vymada `24/26 mg` label the key derives from the brand, not written in the line; strength is not scored).
  holdout-50: every field 198/198.
- SOS indication / timing as written: 895/895 dev. All 2,000: 0 review flags, 0 crashes, 0 alarms.
- Tests: 163 passed; ruff clean.
- Next: Chunk 07 — dates, follow-ups and advice.

## Chunk 05 — Find medicines + accounting (2026-12-16) — DONE (fix rounds used: 1 of 6)
- `find_meds.py`: classifies every med-section / STOP-block line (medicine · stop · continue_previous ·
  taper_step · nonmed); medicine = first reference drug named on the line; name/brand as written;
  hospital-only drugs never become medicines (flag + alarm). `accounting.py`: leftover-line and drug-label
  checks. `scripts/compare_fields.py`.
- Reference fix: aliases now win over combination components (`Vitamin D3` → cholecalciferol, not the
  calcium + D3 combination).
- build-150: medicine lists **150/150** exact, stop lists 150/150, continue-previous 150/150.
  holdout-50: 50/50, 50/50, 50/50. Brand + name as written match the key for 895/895 dev medicines.
- check_all on 2,000: 0 crashes, **0 alarms**.
- Tests: 95 passed; ruff clean. Open issues: none.
- Next: Chunk 06 — read the fields (dose, frequency, timing, duration, taper, insulin, SOS).

## Chunk 04 — Normalize + sections (2026-12-16) — DONE
- `normalize.py` (line endings, spaces, dashes, quotes, bullets; keeps ½ / slots / indentation), `sections.py`
  (heading table for the 5 styles, inline headings, advice sub-headings, footer, header fields: name, age, sex,
  DOA, DOD, department), `dates.py` (day-first dates → ISO; used for DOA/DOD now, extended in Chunk 07),
  `scripts/check_all.py`.
- check_all on 2,000: 0 crashes; medications / advice / warning signs / follow-up / diagnosis / course sections
  found in **2,000/2,000**; header fields found in 2,000/2,000; DOA/DOD = fact key in 200/200 dev.
- Tests: 69 passed; ruff clean. Open issues: none.
- Next: Chunk 05 — find medicines + accounting.

## Chunk 03 — Core skeleton (2026-12-16) — DONE
- `config.py`, `models.py`, `reference.py` (brand/alias/generic/component index, whole-word finder), never-raise
  `pipeline.process()`, placeholder `care_plan`/writers, `readability.fk_grade`, `selfcheck.format_errors`
  (imports the official validator read-only), `scripts/make_submission.py`, `scripts/score_dev.py`.
- Test (300) and dev (200) files are format-valid (evaluate.py exit 0). Score 0.0 as expected (no medicines yet).
- Tests: 8 passed; ruff clean. Open issues: none.
- Next: Chunk 04 — normalize + sections.

## Chunk 02 — Data and scorer study (2026-12-16) — DONE
- `docs/SCORER_NOTES.md` (every scoring rule + importable helpers), `docs/DATA_NOTES.md` (5 templates, dates,
  durations, prefixes, fact-key stats, gold plan structure), `scripts/inventory.py` → `outputs/inventory.json`,
  `docs/dev_split.json` (build 150 / holdout 50), CLAUDE.md §11 filled.
- Key finding: 5 fixed templates; med section found in 2,000/2,000 by heading.
- Tests: 1 passed; ruff clean. Open issues: none.
- Next: Chunk 03 — core skeleton writing valid lines.

## Chunk 01 — Official pack + baseline (2026-12-16) — DONE
- Pack downloaded to `outputs/pack.zip` (5.0 MB), extracted to the repo root; README renamed `PACK_README.md`;
  no pack `.gitignore`. `git status` clean (all pack files ignored).
- Baseline dev PRIMARY **0.5198** (expected ≈ 0.52). Gold 50: every scored line 1.0 (official overall 0.25 = 150 missing).
- Data quirk: 16 duplicate `* (2).txt` summaries in the zip — iterate by id. See DATA_NOTES.md.
- Tests: 1 passed; ruff clean. Open issues: none.
- Next: Chunk 02 — study the data and the scorer.

## Chunk 00 — Bootstrap the repo (2026-12-16) — DONE
- Done: skeleton per CLAUDE.md §5 (`FULL_CODE/caresetu` modules with docstrings only, `scripts/`,
  `app/`, `tests/`, `docs/`), `.gitignore`, `requirements.txt`, `pyproject.toml`, smoke test,
  `.venv` created, `git init`, first local commit (no remote).
- Python: **3.14.0** (system and `.venv`). Installed: pandas 3.1.2, numpy 2.5.5, textstat 0.7.13,
  fastapi 0.168.1, uvicorn 0.57.0, Jinja2 3.1.6, python-multipart 0.0.34, pytest 9.2.0,
  ruff 0.17.7, httpx 0.29.0.
- Tests: 1 passed. Ruff: clean.
- Scores: none yet.
- Open issues: none.
- Next: Chunk 01 — get the official pack and run the baseline.

## v2.4 (2026-12-16): medical short forms explained in the output

- Read-only count over all 2,000 outputs (EN + HI plan text and fridge sheet): 58 glossary short forms appear;
  42 already had a plain meaning everywhere. The rest are now explained:
  - in the line, from the official glossary: OPD, OBG, Dept., s/p, wks, HbA1c, PPBS, NSAID(s), and TKR (a
    bracketed date after a term no longer blocks its meaning). Meanings that held a number in digits or a drug
    name are re-worded from the same glossary row (numbers in words, no drug name): `plain_en.EXTRA_GLOSS`.
  - units and medicine forms (mg, mcg, ml, IU, mg/dl, XL, ...): once, in a "SHORT WORDS USED ABOVE" list at the
    end of the plan (every test plan has one) and in a box on the fridge sheet; Hindi meanings in
    `phrases_hi.SHORT_WORDS`. Hindi visit lines explain OPD and HbA1c (`phrases_hi.GLOSS_HI`).
  - TB is left as it is: the glossary meaning is only "TB infection".
- No old explanation or line was lost (checked line by line on the submission). Dev 1.0000, 0 penalties;
  check_all 0 crashes / 0 alarms, Hindi 0 fails; 468 tests. Submission: plain_text_en, translation and readability
  changed on the 300 test lines; the scored medicine / follow-up fields did not.

## v2.5 (2026-12-17): safety fixes from the audit (phase 1, items 1-3)

- "Do not take / Don't take / Discontinue / Stop taking / No more X" at the start of a line is a stop, the same
  as "STOP X" (list lines and table rows).
- "Hold / withhold / omit / avoid X", and a drug negated after its name ("X - completed, do not give",
  "X (stopped)", "X: stop"): kept off the medicine list, shown as "Do not take X", and always a review flag
  (`negated_medicine`) plus an accounting alarm (`negated_medicine_line`), so the sheet stays locked.
- Safety net: any other negation word left in a medicine line ("hold if vomiting", "stop if dizzy") keeps the
  medicine but adds a `meaning_check` flag and a `negation_in_medicine_line` alarm. Harmless pack wordings are
  listed in `find_meds._HARMLESS_RE` ("not more than", "then stop", "avoid alcohol", "to complete" ...).
- Tapers: "then reduce by N mg every N days / every week until stopped" is worked out into every step when the
  arithmetic is exact (start - k x step). Any other dose-reduction wording (or a rule that does not divide
  exactly) flags the whole medicine (`taper_unclear`), drops the first step's days from the duration, and tells
  the patient to follow the written plan and ask the doctor.
- Tests: tests/test_safety.py (34). All 502 tests pass. Dev 1.0000, 0 penalties; the 300 test predictions are
  byte-identical to v2.4; check_all on 2,000: 0 crashes, 0 alarms, Hindi 0 fails.

## v2.25 (2026-12-18): participant-guide gaps: lockfile, paste limit, no pickle, README declarations

- `requirements-lock.txt`: the 37 packages of `requirements.txt` and their dependencies, pinned to the versions
  every check passed with. `pip install --dry-run -r` it in our venv: 37 already satisfied, nothing to install;
  `pip check`: no broken requirements.
- Web app: `/paste` and `/review/<id>/edit` refuse an empty text (400) or one over 50,000 characters (413; the
  pack's longest summary is 5,341). Nothing is stored when refused. Tests: 2 in `test_app.py`.
- `scripts/ml_train.py` caches features as JSON, not pickle. Checked: the JSON cache round-trips identically,
  and 200 random records equal freshly computed features. The model itself is an `.npz` loaded with
  `allow_pickle` off (NumPy's default). The old `outputs/ml/feats.pkl` is no longer read.
- README: new "AI usage", "Originality" and "Licences" sections (licences read from each installed package's
  metadata); a note that the final line model was trained on the text of all 2,000 summaries (rule labels,
  never the answer key) and is used on 0 of them (measured over all 2,000 with a check that does catch the
  flag on a summary with no headings); numbers brought up to date.
- Not done: the originality declaration is the team's to confirm; the reviewer list (`add_reviewer.py`) is
  still empty, so the app is in demo mode until a reviewer is added.

## v2.24 (2026-12-17): Hindi checking sheet for a Hindi reader

- New `scripts/hindi_check_sheet.py` writes `outputs/hindi_check/hindi_check_sheet.html` (A4 landscape, 7
  pages, bundled Hindi font) and `hindi_check.csv` (UTF-8 with BOM, opens in Excel). Part A: the 32 fixed
  words of every fridge sheet (headings, packet line, 'ask your doctor', time-of-day labels, advice box titles)
  and the audio's first and last sentence. Part B: the 40 Hindi lines shown most often, numbers and medicine
  names as blanks, each as a real example with its English and the number of sheets showing it. Over 2,000
  sheets: 49,630 changing lines (English and Hindi paired, 0 misaligned), 1,803 different; the 40 cover
  30,083 (60.6%). Each row: right / wrong / hard to understand, and a correction box.
- The audio's first and last sentence moved to `speech_hi.INTRO` / `OUTRO` (same words; tested).
- Not done: nobody has filled it in. Corrections will go into the phrase bank by hand, with the checker's name
  here. Tests: `test_hindi_check_sheet.py` (5).

## v2.23 (2026-12-17): technical fixes: advice under the medicines heading; dose number with no unit

- An advice line under the medicines heading ('Drink plenty of water', 'Avoid alcohol and smoking') used to raise
  an `unknown_medicine` alarm and be left off the patient's plan. Now it is moved, as written, to the advice
  list and flagged `advice_in_medicine_list`. Only when the line has 3+ words and no drug name, no word within
  80% of a drug-list name (difflib), no medicine word (tablet, syrup, insulin, antibiotic, mg …), no dose, no
  frequency and no time slot. Kept as an alarm (tested): 'Tab Metfromin 500 mg BD', 'Metfromin twice a day',
  'Continue Metfromin as before please', 'Walk daily for 20 minutes', 'Stop all antibiotics after course',
  and 'Keep the wound clean and dry' ('clean' is close to 'clexane': the guard is strict on purpose). A line in
  a stop block is never moved.
- A bare-number dose ('T Pan 45') keeps its number and the drug list's unit as before, and is now flagged
  `unit_not_written` when the number is not a typical strength of the drug. Pack count first: 597 bare-number
  doses, 0 of them outside the known strengths, so 0 new flags on the pack.
- Proof: all 2,000 summaries before/after (submission line, flags, alarms, advice lists, rendered sheet Hindi +
  English): 0 changed. Tests: `test_advice_and_unit.py` (31).

## v2.22 (2026-12-17): who reads this sheet (framing page); page 1 back to 11 pt or more

- New `docs/WHO_READS_THIS.md`: the readers (patient, Class 8 grandchild, carer far away, reviewer), each need
  mapped to a sheet feature, measured numbers, the trade-offs and the honest gaps. Linked from README and
  ASSUMPTIONS. Numbers come from the new `scripts/reader_numbers.py` (all 2,000 summaries, about 2 minutes):
  English FK grade mean 6.66, max 8.44, 35 above Class 8; 8,921 medicine rows: 3,985 ticked from a pattern,
  1,277 from a stated time, 2,474 with no time written; danger box and visits on 2,000 sheets; 0 of 6,304 visit
  lines show an ISO date; 0 sheets with a repeated dot colour; speech refused on 0 plans, median 1,937.5
  characters; **0 of 2,000 summaries give a hospital phone number** (a blank line is printed).
- Found while writing it: v2.19 and v2.21 broke the ">= 11 pt" promise of page 1 (DECISIONS): the packet line
  printed at about 10.9 pt, "ask your doctor" at 9.8 pt and the time words beside a tick at 9.2 pt. Now 11 pt
  in print, with tighter line spacing and 1 px less cell padding so that page 1 still fits.
- Proof: Edge `--headless --print-to-pdf`, page count from the PDF, sheets approved as "Live test" and the
  approval files restored byte for byte: the 8 heaviest sheets (H2S-09980YDH, 48MGKNPE, 3741C97L, M4KGOROO,
  PHX2816Z, O4CIBYGH, KOHM863K, FB8ZJN3M) and the pasted demo summary, Hindi and English, front = 1 page. At
  11 pt without the spacing change, 48MGKNPE (English) and O4CIBYGH (Hindi) spilled to 2 pages.
- Display only: the engine, the submission and the sheet text are unchanged.

## v2.21 (2026-12-17): a stated time puts the tick in its column

- The user saw "रात को सोते समय, दिन में 1 बार" written across all three time columns. Ticks were only drawn
  from a slot pattern such as "1-0-1". Now a once-a-day medicine whose summary states the time gets its tick in
  that column: HS and OD after dinner / at 10 PM -> night; OD before / after breakfast -> morning; OD after
  lunch -> afternoon; OD with the evening meal -> evening (only when the sheet has an evening column). The
  words stay beside the tick, in the food column. Not ticked (no time written, nothing guessed): OD with no
  time, "empty stomach", twice or more a day without times.
- Pack: 1,277 rows now ticked (night 652, morning 512, afternoon 113); 7 evening rows keep the words (no
  evening column on their sheets).
- Proof: all 4,000 sheets vs commit 2a7f9db: drug names, numbers and dates identical. The 8 heaviest sheets
  and the demo sheet, Hindi and English, print front = 1 page, with back = 2. (Words placed inside the narrow
  tick cell pushed 2 Hindi sheets to 2 pages, so they sit in the food column instead.)
- Tests: `test_sheet_readability.py` (+10).

## v2.20 (2026-12-17): readability score on screen; softer Hindi font

- **Readability score on screen.** The brief asks for "a readability score" (PACK_README, the task list). It
  was already in every submission line (Flesch-Kincaid grade; test mean 6.66, max 8.06), but in the app it was
  only inside a closed box as "readability FK". Now a bar on the review page and above the fridge sheet says
  "Readability score: 6.6 (Flesch-Kincaid grade) · readable by about Class 7 · target: Class 8 or below ✔ ·
  measured on the English plan". Red with "above target" when over 8 (5 of 300 test plans). Never printed on
  the patient's sheet (tested).
- **Hindi font.** The app named no Hindi font, so Windows used Nirmala UI; the "how often" column was also in
  italic, and Devanagari has no italic (the browser slants it). The user compared fonts side by side and chose
  Noto Sans Devanagari, medium. Bundled: `app/static/fonts/NotoSansDevanagari.woff2` (120,056 bytes,
  Devanagari letters only, from Google Fonts) + its OFL licence. English drug names stay in Segoe UI. No
  italics.
- Proof: heaviest sheet H2S-09980YDH printed with Edge headless: Hindi front 1 page, with back 2; the font is
  embedded in the PDF. English sheet unchanged (1 / 2 pages). Tests: readability bar (review + sheet, not in
  the printed part), reading_level, font served offline with no Google link, no italic.

## v2.19 (2026-12-17): fridge sheet easier to read (display only)

For any reader: a caretaker, a 70-year-old, an 8th-class student.
- **Time not written.** A regular medicine (once to four times a day) whose line names no time of day now
  shows "(time not written: ask your doctor when)" / "(समय नहीं लिखा: कब लें, डॉक्टर से पूछें)". Nothing is
  guessed. Pack: 2,474 of 8,921 medicine rows, on 1,067 of 2,000 sheets.
- **Readable dates.** Visit and discharge dates on the sheet read "20 फ़रवरी 2026 (शुक्रवार)" instead of
  "2026-02-20 (शुक्रवार, 20 फ़रवरी 2026)". If the two forms ever disagree, the line is shown as written
  (tested). The care-plan text files (the scored output) are unchanged.
- **Numbered dots,** 12 colours: each medicine's dot carries its row number, on the sheet and the week page.
- **Packet line:** "match the English name on the strip or box with the name below". Drug names stay in
  English.
- **Sun and moon pictures** over the morning / afternoon / evening / night columns.
- The Hindi audio says the packet line and the "ask your doctor" note too.
- Proof:
  - Every sheet (2,000 summaries x Hindi and English = 4,000), rendered before (commit c5487a8) and after.
    Drug names, numbers (76,334) and dates (10,048, ISO and written alike) are identical on all 4,000.
  - Speech: 2,000 plans, 0 refused, 60,724 numbers checked.
  - Heaviest sheet (H2S-09980YDH, 11 medicines), printed with Edge headless: front = 1 page, with back = 2
    (as before).
- Tests: `test_sheet_readability.py` (12). One existing test now looks for the visit date as
  "10 April 2026" instead of "2026-04-10"; it still requires the date on the front page.

## v2.18 (2026-12-17): Hindi audio for the family (ElevenLabs George; offline Piper)

- Listening test (outputs/listening_test/, not in git): the same 3 made-up lines in 6 voices. The user chose
  ElevenLabs "George". Found there: Meta MMS-TTS silently changed numbers read as digits ("100.4" -> "1004",
  "19 जून 2026" -> "1 जून 202") and dropped "Cefuroxime 500 mg". So the audio never reads digits.
- `caresetu/speech_hi.py`:
  - builds the speech from the approved Hindi sheet, in the sheet's order, without name, age, hospital or
    ids;
  - every number becomes Hindi words: decimals digit by digit, ranges, BP fractions, ½, temperatures, units;
    a visit date is said once. The 0-99 words were checked against the Hindustani numerals table
    (Wikipedia).
  - `build()` parses every spoken number back and compares with the sheet, checks every drug name and every
    code (HbA1c, D3) is spoken as written, and refuses on any error.
- All 2,000 pack plans: 0 refused, 60,724 numbers spoken and checked; median 1,804 characters (max 2,958).
- A bug the new tests caught before commit: codes were swapped for a numbered placeholder, whose number was
  then turned into words, so "D3" would have been spoken as "एक". The 2,000-plan check had missed it (the
  garbled token was not read as a number). Fixed (placeholders with no digits), and the check now also
  verifies codes and refuses on any internal error; both faults are now tests.
- `app/audio.py` + routes `POST /sheet/{sid}/audio`, `GET /audio/{sid}`:
  - only for approved plans; reviewer name and PIN; ElevenLabs only with the consent tick;
  - automatic fallback to offline Piper when ElevenLabs fails;
  - files in `outputs/audio/<fingerprint>` (text + engine + voice), never sent twice;
  - logged as `audio_made` (engine, sent_to_elevenlabs, characters), never the key or the text.
- Settings: environment first, then the repository's `.env` (`FULL_CODE/.env.example` documents it; `.env` is
  git-ignored). `requirements-audio.txt` + `scripts/get_voice_model.py` for the offline voice.
- Tests: `test_speech_hi.py` (43, including all 200 dev plans), `test_audio.py` (10, with a fake ElevenLabs;
  conftest stops every test from calling the real one or reading the real `.env`).
- Live in the app:
  - George, ElevenLabs: H2S-9U1YB63F in 9.7 s, a 2 min 17 s MP3, 1,758 characters sent.
  - Offline: H2S-09980YDH in 13.9 s, a 3 min 12 s WAV.
  - An unapproved plan's audio was refused (403), and the key was not in the log.
  - The George file for H2S-9U1YB63F is kept for the demo; the approval files were restored.

## v2.17 (2026-12-17): new demo script, rehearsed in the app

- `docs/DEMO_SCRIPT.md` rewritten. The old one (2026-12-16) said "no AI model", which became false with the
  offline translator, and had no PIN, no Hindi correction and no pre-submission check. The new one covers:
  - a pack summary (H2S-9U1YB63F: taper, STOP, SOS maximum), with a wrong PIN, then the right one;
  - a made-up summary in a style the pack never uses (`docs/demo_new_summary.txt`): shorthand, 3 flags, and a
    real machine-Hindi slip ('लाल झंडे' for 'Red flags') corrected live;
  - the quick pre-submission check (35 s);
  - prepared answers to likely questions, and what to do if something fails.
- `scripts/demo_reset.py` (+2 tests): moves `approvals.json` and `hindi_memory.json` to
  `outputs/demo_backup/<time>/` so a rehearsal does not spoil the real demo. Keeps the reviewer list, the log
  and the translator cache.
- Rehearsed step by step in the running app with a temporary reviewer. Every step behaved as the script says;
  the script was corrected where it did not:
  - there are two Hindi Save buttons;
  - the fridge sheet shows no diagnosis;
  - the week page shows the taper day by day;
  - the first paste took 14 s.
  The wrong PIN, and a Hindi line with a wrong number, were both refused. Afterwards the test reviewer, the
  rehearsal's approvals and Hindi were removed, and the app's files restored byte for byte.
- Found while preparing it, NOT fixed: advice lines with no heading at all (e.g. 'Do not lift heavy weights
  for 6 weeks' straight after the medicines) land in the medicine section. They raise alarms and lock the plan
  (safe), but they are not on the patient's sheet until the reviewer adds a heading with "Correct the source
  text and run again". The demo summary gives them an "Advice:" heading.

## v2.16 (2026-12-17): three silent cases now shown and flagged (A, B, C)

Found by probing with lines the pack never uses. Before this, each was silent:
- A: a follow-up line with no date that could be read ('Review after 2 weeks in Cardiology OPD', 'Bring all
  reports', 'on 19/03', 'next Monday', '31/02/2026') vanished from the English, the Hindi and the sheet, with no
  flag. Now it is kept as written (`Plan.follow_up_notes`), shown under the visits in English, Hindi and on the
  fridge sheet, and flagged `follow_up_no_date`. The scored `follow_ups` field still holds dated visits only:
  no date is invented.
- B: the same medicine listed twice was shown twice with no flag (a possible double dose). Now flagged
  `same_medicine_twice`; both lines are kept, the reviewer decides.
- C: a follow-up dated before the discharge date was accepted. Now flagged `follow_up_before_discharge`; the
  date is kept as written.
- In the pack: 0 of 3,152 follow-up lines have no date, 0 summaries list a medicine twice, 0 have a visit
  before discharge. All 2,000 outputs (submission line, accounting, plan) are identical to before; checked by
  hashing every summary before and after, with the new field asserted empty in all 2,000.
- Tests: `tests/test_review_flags.py` (10). Full suite 703 passed.

## v2.15 (2026-12-17): reviewers correct machine Hindi; reviewer list with PINs

- Item 5: the review page's "Hindi made by the offline translator" box now holds each line in an edit box,
  filled with the machine Hindi. A changed line goes through the same checks as typed Hindi (Devanagari
  script; every number as in the English), is saved in `outputs/hindi_memory.json` with the reviewer's name and
  the machine line it replaced (`replaces_machine`), and is used before any machine Hindi from then on. A line
  left as it was is not saved. The approval is withdrawn, so the plan is approved again. Logged as
  `hindi_correction`.
- Item 6: `app/reviewers.py` and `scripts/add_reviewer.py`. Reviewers are kept in `outputs/reviewers.json`
  (git-ignored), each PIN (4-8 digits) as a salted PBKDF2-SHA256 hash, 200,000 iterations, compared in constant
  time. Approve, save Hindi and edit source need a listed name and its PIN; the approval is saved under the
  name as listed. 5 wrong PINs in a row lock the name for 5 minutes. A refused attempt is logged
  (`reviewer_refused`, with the reason), never the PIN. No list = demo mode, said on the review page.
- Tests: `tests/test_reviewers.py` (16). `tests/conftest.py` gives every test an empty temporary reviewer list,
  so the tests never depend on a real list.
- Tried in the running app with a temporary test reviewer: a wrong PIN was refused with a message and nothing
  saved; the right PIN approved (saved under the listed name, typed in lower case). A real awkward machine line
  ('क्रॉस लेगिंग या फर्श पर न बैठें' for 'Do not sit cross-legged') was corrected to 'पालथी मारकर या फर्श पर न बैठें':
  saved with the name and the replaced line, the translator box went from 12 to 11 lines, and the approval was
  withdrawn. The log held no PIN. The test reviewer, the test correction and the app's approval files were then
  restored to what they were before.
- RESPONSIBILITY.md and README updated (the PIN is a demo safeguard, not hospital sign-in).

## v2.14 (2026-12-17): the two stress summaries that were still read wrong

Of the six hand-written summaries in formats unlike the pack (`tests/fixtures/stress/`), 4 were read correctly
and 2 were flagged with a wrong or missing value. Both are now read correctly (6/6; still locked for review).
- #5 'F/u Obs OPD 12.06.2026' (no follow-up heading): the line model called it a heading (p 0.46), so the date
  was missed and the line became an 'unknown medicine' alarm. Now a line that starts with a visit word (F/u,
  Review, Next visit ...) and holds a date, with no drug name, is a follow-up whatever the model says
  (`linefill.py`, like the existing STOP rule). 'F/u <clinic>' and 'Review <clinic>' with no 'in' now give
  the clinic as who and 'Follow-up' / 'Review' as why (`advice.py`).
- #3 'Plan: Tab. Thyronorm 50 mcg OD ... lifelong, Tab. Ferrous sulphate 200 mg OD ... x 3 months.': the
  whole line was one medicine (iron missing; Thyronorm given 3 months instead of lifelong). A line is now split
  into one medicine per part when every take-home drug has its own amount and each one after the first follows
  a ',' or ';' (`find_meds.split_medicines`). 'and', a combination tablet, or 'keep apart from iron 100 mg' are
  never split; they keep the old alarm. A split line adds a review flag (`several_medicines_split`).
- Found while fixing #3 (a faithfulness bug): 'Tab. Ferrous sulphate' was shown to the patient as 'Ferrous
  Sulphate + Folic Acid', the drug reference's only entry; the folic acid was never written. A combination
  whose written name plainly names one part only (no '+', '-', '/', '&', 'and', 'with') is now shown as that
  part (medicines and stops). A first, looser version would have shown 'Tab. Iron + Folic acid (IFA)' as
  'Folic Acid' (dropping the iron, 'iron' is not spelled as in the reference) in 530 pack texts: caught by the
  2,000-summary comparison before any commit, and made strict. Tests hold those pack wordings.
- The stress expectation for #3 named the iron tablet 'ferrous sulphate', an ID the drug reference does not
  have; it now uses the reference's ID 'ferrous sulphate + folic acid'. The expected values did not change, and a
  new test checks that no text says 'folic'.
- One older test (`test_formats.py`) required the 'several medicines on one line' alarm for the exact line
  that is now split. It was replaced by a stricter one: the line must give both medicines with their own
  durations and a review flag, and a new test keeps the alarm for medicines joined by 'and' (not split).
- New `tests/test_stress_formats.py` (23 tests) runs all six stress summaries on every test run (before, only
  `scripts/ml_stress.py` did).
- Proof: on the 2,000 pack summaries, 0 plans, 0 output lines, 0 accounting results and 0 section splits
  changed (snapshots of the old and new code). The two hand-written audit summaries: output identical.

## v2.13 (2026-12-17): translator warm-up, saved translations, and a "translating" message

- Measured first (summary 2, 12 machine lines): first paste 25.2 s without a warm-up, 21.6 s after one. Loading
  the model is only about 3-5 s; the rest is translating (4 candidates per line, hint retries,
  back-translation). intra_threads 4 / 8 / 12 / 16 gave 21.9 / 20.3 / 20.6 / 23.6 s with identical Hindi, so
  more threads were not used.
- The web app loads the translator in a background thread at start-up (FastAPI lifespan) and shows its state
  on the home page.
- Checked results (and refusals) are saved in `outputs/mt_cache.json`, keyed by a hash of `mt_hi.py`,
  `mt_glossary.py` and the model size, so a gate, glossary or model change discards them. Only the web app sets
  this file; command-line runs and tests never read or write it. A lock makes the warm-up and requests take
  turns.
- The paste form says that new sentences can take up to 30 seconds, and disables the button while it works.
- Proof in the running app: first paste of summary 2 23.2 s; after a restart, the same paste 2.1 s with the
  same 12 machine lines; the 12 saved lines are identical to the translator's output before this change.
  New `tests/test_mt_cache.py` (6 tests, translator faked).

## v2.12 (2026-12-17): one pre-submission check command

- `scripts/pre_submit.py` runs lint, tests, the committed test file, a fresh run of the 300 test lines compared
  field by field with the committed file (translator switched off, as for the judges), the official dev score
  (must stay >= 1.0000 with 0 penalties), check_all on 2,000, and git / zip layout. It ends with READY TO SUBMIT
  (exit 0) or NOT READY (exit 1).
- Proof it passes: all 7 checks passed at commit 8b47e77 (647 tests; 300 lines identical; dev 1.0000; 2,000
  summaries with 0 crashes, alarms or Hindi failures), 10.7 min.
- Proof it fails: a planted fault (metformin dose always '1000 mg') gave NOT READY with 3 failures: 47 test lines
  with changed care_plan listed by id, dev 0.8612 with 34 penalised summaries, and the uncommitted file. The
  fault was removed and the tree checked clean.

## v2.11 (2026-12-17): README brought up to date; model download proven

- README: how to get the optional translator (NLLB-200 1.3B, CC-BY-NC 4.0, no account needed), that the
  submission never uses it, the review / approve / print steps, measured numbers of today, honest limitations
  (approval has no login, Hindi not checked by a native-speaking clinician, translator can pass a subtly wrong
  line, non-commercial licence), and tools used.
- `scripts/get_mt_model.py` was run end to end in a new, empty Python 3.14 install: the README's pip line, then
  the script (15 min with downloads). Result: a 1.3 GB model whose model.bin is byte-identical to the one the
  app uses. It found a bug: printing the Hindi check line crashed on a Windows console (cp1252). Fixed; the
  check then printed 'Keep the wound clean and dry' -> 'घाव को साफ और सूखा रखें'. New `--out` option.
- New `scripts/make_zip.py`: builds the team zip from the last commit only, and stops if anything other than
  README.md, submission/, FULL_CODE/, .gitignore or LICENSE is at the top, or the predictions are missing.
- The stress line in the README was corrected: 4 of 6 hand-written summaries are read fully correctly, 2 have a
  missing or wrong value that is flagged and locked, 0 silent (`scripts/ml_stress.py`, re-run today).
- Proof: 647 tests pass; dev PRIMARY 1.0000, all penalties 0; check_all 2,000: 0 crashes, 0 alarms, copy max
  0.249, FK mean 6.66, Hindi failed 0, no Hindi text with English lines. No engine code changed.

## v2.10 (2026-12-17): fixes from a second hand-written summary (orthopaedics, no 'Advice' heading)

Found with audit/my_test_summary_2.txt (a knee replacement; not in the pack). Each fix is general, with tests in
`tests/test_summary2_fixes.py`; no answer-key values or summary IDs in the code.
- Sections: 'Wound care:', 'Exercise:', 'Diet:' at column 0 with no 'Advice' heading above them now start the
  advice section (before, these lines fell into the stop block and the line model had to guess). 'Operation
  notes' is a known heading.
- Follow-ups: '<OPD> from <date>, daily for 2 weeks' and '<OPD> on <date> with <report>' no longer swap who and
  why; '- bring X-ray films' at the end of a purpose becomes a thing to bring.
- Stops: 'Tab. X - stopped, <reason>' keeps the reason, not the word 'stopped'. The reason in brackets is now the
  bracket that closes the line, nested brackets kept: the pack's 'Insulin Regular (Human) (not required post
  delivery)' used to give the reason 'Human) (not required post delivery' (17 pack summaries, text only; stop
  reasons are not scored).
- Medicines: 'only if vomiting' is SOS with its reason; 'once in the morning', 'early morning', 'every morning',
  'once at night' are once a day; a clock time ('at 8 pm') is kept as the timing in both languages (it was
  dropped). 'maximum 2 tablets in a day' is read as a daily limit in both languages.
- 'to continue' with no end is NOT read as lifelong: the pack never writes it alone, so it stays flagged.
- Hindi that used to stay in English without being reported is now translated or reported: stop reasons ('switched
  to / replaced by X' has a fixed Hindi; 21 pack texts), the SOS reason (it was silently dropped from the Hindi;
  new phrases for wheeze, vomiting, nausea, cough...), the daily limit, and follow-up purposes.
- The fridge sheet now uses the checked machine Hindi too (since v2.8 it showed those lines in English).
- Header: the hospital's name is read from the first lines when the footer does not name it; a phone number in
  the emergency line ('call 108', 'contact 0253-2224455') is printed on both texts and on the fridge sheet.
- Diagnosis rules: osteoarthritis of the left/right knee (with severity), 'Status post total knee replacement'.
- Offline translator: tries its 4 best translations (the first that passes every check is used; back-translation
  only for those that pass the quick checks), and a second try with the Hindi word as a hint for words it is known
  to get wrong (pus -> मवाद, calf -> पिंडली...). A glossary word whose fixed Hindi is in the line counts as kept
  even if the back-translation picks another English word. 'जब तक ... नहीं' (Hindi for 'until') is not a negation.
  New checks: 'either' must not become 'both' (दोनों), dal / paneer / eggs / protein have fixed Hindi.
- One gate test changed: "Use a walker or crutches" -> "एक वॉकर या बैसाखी का उपयोग करें" was listed as bad
  Hindi; it is correct (बैसाखी = crutches; only the back-translation said 'chicken'). It moved to a new list of
  right Hindi that must pass, and the 'meaning' check got a real case ('raised' dropped) plus two new bad cases.
- Proof: 647 tests pass; ruff clean; dev PRIMARY 1.0000, all penalties 0; 0 pack summaries split differently;
  38 pack texts changed, all of them the stop-reason fixes above (17 plans: the reason only); 3 of the 300 test
  lines changed (text only, every care_plan identical); check_all 0 crashes, 0 alarms, Hindi texts with English
  lines 0. On summary 2: 2 review items left (2 lines the translator gets wrong, kept in English and reported;
  Telma's 'to continue'), from 7 flags plus the line-model notice.

## v2.9 (2026-12-17): headings written in other words are read by the rules

- `caresetu/sections.py`: a heading may now be written in other words, with or without a ':' after it:
  'Medicines to continue at home', 'Stop these medicines', 'When to rush back to hospital', 'Next visits',
  'Home care tips', and advice sub-headings 'Food:' and 'Exercise:'. The whole line must be the heading: at
  column 0, at most 7 words, no digits, no full stop, and it must start with the heading words. So a sentence
  such as 'Continue previous medications as before.' or 'Stop smoking' is never a heading (tests).
- Such summaries no longer need the line model, so no "headings were not recognised" flag appears. The line
  model and its flag stay for headings that are still unknown.
- Proof: 0 of the 2,000 pack summaries split differently; dev PRIMARY 1.0000; the 300 test predictions are
  byte-identical; check_all 0 crashes, 0 alarms. On audit/my_test_summary.txt the plan is the same as before
  (9 medicines, 2 stops, 4 warning signs, 3 visits, all advice), with 0 review items instead of 1.
- `linedata.UNKNOWN_NAMES` (heading names used to make training variants) held names the rules now know; they
  were replaced by names the rules still do not know. The saved line model was trained on the old list and was
  not retrained.

## v2.8 (2026-12-17): offline machine translation for lines with no known Hindi

- `caresetu/mt_hi.py`: Meta's NLLB-200 distilled 1.3B (CTranslate2 int8, CPU, offline; CC-BY-NC 4.0) translates
  only advice and warning lines that the phrase bank and reviewer memory do not know. Diagnoses never go through
  it: they use the rules, or a reviewer. Every machine line must pass a gate, or it stays in English and is
  flagged. The gate checks: same numbers; Hindi script, with no half-English words; "not" kept and none added;
  fixed Hindi for about 100 medical words (`mt_glossary.py`); and the back-translation to English keeping 80%
  or more of the content words.
- Measured on 156 English lines whose Hindi we know: 52 pass the gate. A 600M model passed 51, but more of
  its passes were wrong or stilted. Before the glossary, wrong lines that passed included "breathe out" ->
  "breathe in", "jaundice" -> "gallbladder", "pus" -> "stool" and "calf" -> a young cow; each is now refused,
  and `tests/test_mt_hi.py` holds cases like them.
- The review page lists every machine-made line next to its English, for the reviewer to read.
- The model is not in git or the zip (1.3 GB): `python FULL_CODE/scripts/get_mt_model.py` downloads and
  converts it into `models/nllb_ct2`. Without it, everything works as in v2.7.
- New diagnosis rules: "(on treatment)", heart failure with an EF figure, and "COPD with acute exacerbation".
- On the hand-written test summary, all 10 lines that were in English now get Hindi (8 machine, 2 by rules),
  and 1 review item is left (the line-model notice).
- Checks: 596 tests pass with the model installed; dev 1.0000; the 300 test lines are identical (the pack has
  no unknown lines, so the translator never runs on it); check_all: 0 crashes, Hindi failed 0
  (`audit/logs/mt_final_checks.txt`).

## v2.7 (2026-12-17): fixes from a hand-written test summary in a new format

- Lines under "Advice" before any sub-heading, and sub-headings like "Diet:" with no indent, were silently
  dropped. They are now kept (0 of the 2,000 pack summaries have such lines, so the scored output is unchanged).
- A stop's reason after a dash or colon ("STOP Tab. Brufen 400 mg - painkiller ...") is kept.
- "<OPD> on <date> for <purpose>" puts the clinic and the purpose in the right fields.
- All Hindi lines kept in English make one review item, not one each. In the review screen the reviewer can
  type the Hindi once: it is saved with their name in `outputs/hindi_memory.json` (Hindi script only, and every
  number must match the English) and used for later summaries with the same sentence. The command-line run
  never reads it.
- "No medication heading" is no longer a second alarm when the line model found the medicines (its flag says so).
- An offline machine-translation model (Argos en-hi) was tried and rejected: it turned "Weigh yourself every
  morning" into "welcome yourself every morning". It is not installed.
- Checks: 581 tests pass; dev 1.0000; 300 test lines identical; check_all 0 crashes, 0 alarms
  (`audit/logs/hindi_memory_final_checks.txt`).

## v2.6 (2026-12-17): ML line model (phases A-B) and hackathon gaps (phase C)

- Line model (numpy logistic regression, `caresetu/linemodel.py`, 257 KB file, no person-name words): finds medicine / stop /
  warning / follow-up / advice lines when a heading is unknown; the rules still read every value; such plans
  are flagged `model_found_lines`. It never runs on the pack (all 2,000 have the four known headings).
- Leave-one-style-out (train on 4 doctor styles, test on the 5th, originals + generated rewrites): medicine
  lines P 1.000 R 1.000; stop lines P 1.000 R 0.999. The styles share phrase banks: not proof for any format.
- Generated rewrites of the 200 dev summaries (600): medicines found 33% (rules alone, before) -> 99.9%;
  exact dose/unit/frequency/duration 99.9%; 0 invented; stops 144/144; 0 silent errors.
- Six hand-written summaries in unfamiliar formats (tests/fixtures/stress): 4 fully correct, 2 locked for
  review (two medicines in one sentence; 'F/u Obs OPD <date>' read as a heading), 0 silent.
- Rules: case-insensitive units / codes / 'x N/7'; durations in words; 'for life'; date followed by a full
  stop; more bullet forms; table columns by header name; alarms for an unknown table column and for two
  medicines on one line.
- Fridge sheet: page 1 = warnings, medicines, stops, pending tests, visits, all >= 11 pt; advice and word
  meanings on a back page; 'Print the 1-page sheet only'. Timetable stops at the end of a course and shows
  taper doses per day. Hindi 'Listen' says so on the page when no Hindi voice exists. Approval needs the
  reviewer's name, survives a restart, is logged; the reviewer can correct the source text and run again.
- Packaging: audit/ git-ignored; pandas removed from requirements (numpy is now used).
- Checks: 570 tests pass; ruff clean; dev 1.0000 with 0 penalties; the 300 test predictions are byte-identical
  to v2.5; check_all on 2,000: 0 crashes, 0 alarms, Hindi 0 fails.
