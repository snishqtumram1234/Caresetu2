# DECISIONS

| Date | Chunk | Decision | Reason |
|---|---|---|---|
| 2026-12-16 | 00 | pytest `pythonpath = ["."]` in pyproject plus a `conftest.py` that adds `FULL_CODE/` to `sys.path` | Tests must run from the repo root (`python -m pytest -q FULL_CODE/tests`) without installing the package. |
| 2026-12-16 | 00 | Ruff rule set E, F, W, I, B, line length 110 | Catches real bugs and import order without style noise. |
| 2026-12-16 | 00 | Repo-local `core.autocrlf=false` (LF in the repo, no `.gitattributes`) | Keeps the submission byte-identical across Windows/Linux regeneration (Chunk 14) without adding a top-level file. |
| 2026-12-16 | 00 | `START_HERE.md` git-ignored, not committed | It is the user's own setup note; the submission's top level must hold only README, submission/, FULL_CODE/, .gitignore. |
| 2026-12-16 | 01 | Ignore the 16 `* (2).txt` duplicate summaries and `index (2).csv`; iterate by id | They are byte-identical copies shipped in the zip; globbing would double-count. |
| 2026-12-16 | 01 | `used_at_discharge` is "hospital-only" when the value starts with `no` | The CSV value is `no (hospital use only)`, not bare `no`. |
| 2026-12-16 | 02 | Holdout = sorted non-gold dev ids at index 2, 5, 8 … (the 3rd, 6th, 9th …), exactly 50 | CLAUDE.md §9 says "every 3rd"; 150 non-gold ids give exactly 50. |
| 2026-12-16 | 05 | The medicine of a line is the reference drug named first on it | Later names on the same line are instructions ('keep 4 h apart from calcium / iron', 'switched to Ticagrelor'); matches the key on 895/895 dev medicines. |
| 2026-12-16 | 05 | Name lookup priority: generic > brand > alias > combination component | 'Vitamin D3' alone is cholecalciferol (alias), not a component of the calcium + D3 combination. |
| 2026-12-16 | 05 | A ratio label right before a bracket ('Insulin 30/70 (Human Mixtard 30)') is part of the product name | Otherwise the dose would be read as starting at '30/70' and the brand would be missed. |
| 2026-12-16 | 06 | Insulin doses written in IU are stored as `units` | Same scorer unit family; the fact key writes `units` for insulin and keeps `IU` for vitamin D3. |
| 2026-12-16 | 06 | A bare number after a brand ('T. Pan 40') takes the unit of the matching reference strength (else the first reference strength's unit) | README: brand numbers hide the unit; Thyronorm 50 is mcg, Pan 40 is mg. |
| 2026-12-16 | 06 | Vymada strength label `24/26 mg` not inferred | Not written in the line and not scored; we never add a number the line does not hold. |
| 2026-12-16 | 08 | Daily maximum is kept out of `dose` and written in `how_to_take_plain` | evaluate.py treats any extra amount in dose as altered unless it matches the source max exactly; outside dose there is no risk. |
| 2026-12-16 | 08 | Structured warning_signs / diet / activity lists keep the source line wording | Faithfulness beats fluency; plain rewording goes into plain_text_en / Hindi (Chunks 09-10) where the copy-share limit applies. |
| 2026-12-16 | 09 | Plain-English rewording = phrase rules applied leftmost-longest, plus glossary meanings in brackets | Deterministic, auditable; the longest phrase wins so a word rule can never change the meaning of a longer phrase ('fever > 3 days' is a duration). |
| 2026-12-16 | 09 | A rewrite rule or glossary meaning is dropped if it adds a drug name or a number not in the source line | CLAUDE.md §2: every printed number must exist in its source line; no invented drug in the text. |
| 2026-12-16 | 09 | Glossary abbreviations with two meanings (DM, IP, GA, ER, LA, MS…) or a drug in their meaning (NSAIDs, Rif) are never auto-expanded | Context decides the meaning; a wrong expansion would change the instruction. |
| 2026-12-16 | 09 | Weekday + long date written next to the ISO follow-up date | Same date in words (a documented conversion, as in the gold plans); helps patients. |
| 2026-12-16 | 09 | ruff E501 ignored only for the phrase-table files plain_en.py / phrases_hi.py | One regex alternative per source wording; wrapping makes the tables harder to audit. No test or check weakened. |
| 2026-12-16 | 10 | Hindi advice = translation memory keyed on our own plain-English sentences (+ Hindi frame fallback, flagged) | Advice vocabulary is closed (148 plain sentences on 2,000 summaries); hand-checked Hindi beats word-by-word output. Unknown lines are kept, never dropped, and shown for review. |
| 2026-12-16 | 10 | Hindi frequency written as a count ('दिन में 2 बार' for BD) | Documented conversion of the frequency code, as in the gold Hindi plans; tests check every bank entry keeps exactly the numbers of its English sentence. |
| 2026-12-16 | 10 | Hospital name translated through a small place-name table, else kept in Latin | Only one fictional hospital in the pack; a table entry, not a rule tied to one summary. |
| 2026-12-16 | 11 | No holdout-specific fixes | Holdout scored 1.0 at first read; every failure bucket empty, so there was nothing to generalise from. |
| 2026-12-16 | 11 | make_submission.py validates its own output (ids, UTF-8, official format + translation checks) and exits 1 on any problem | The submission file is the one artefact that cannot be wrong. |
| 2026-12-16 | 12 | Approvals kept in memory per running process | CLAUDE.md forbids databases and logins; this is a demo / review tool on synthetic data. A real deployment would need an audited store. |
| 2026-12-16 | 12 | Fridge-sheet slot ticks only from a stated slot pattern or per-meal insulin doses; otherwise the frequency in words | Never invent a time of day the source did not give. |
| 2026-12-16 | 12 | Small inline script only for print and browser speech synthesis | No JS framework (CLAUDE.md §3); speech runs in the browser, no server TTS. |
| 2026-12-16 | 13 | Added scripts/get_pack.py (not listed in ROADMAP) | README must give a working way to put the pack in place; unzipping naively would overwrite our README.md with the pack's. Pure Python, as CLAUDE.md §7 asks. |
| 2026-12-16 | 14 | No .gitattributes; zip built from committed blobs (git show HEAD:path) | The top level must hold only README, submission, FULL_CODE, .gitignore; building from blobs keeps the exact LF bytes whatever the local autocrlf setting. |
| 2026-12-16 | 14 | Zip has no wrapping folder: README.md, .gitignore, submission/, FULL_CODE/ at the zip root | Matches the layout drawn in CLAUDE.md §1 (teamID_H2.zip ├── README.md …). |
| 2026-12-16 | post-14 | Bracket extra instructions written from a rule table (extras.py); unknown ones kept + flagged | CLAUDE.md §2: never drop an instruction. The scorer does not check them, so the 1.0 score hid the gap. |
| 2026-12-16 | post-14 | 'BBF' not mapped to a timing | Not in the pack glossary or any of the 2,000 summaries; guessing would invent meaning. It is flagged for the clinician instead. |
| 2026-12-16 | post-14 | New tag v2.1 instead of moving v2.0 | Tags are history; v2.0 stays as it was. |
| 2026-12-16 | post-14 | Sheet-only notes for taper steps, strength, pending tests (sheet_notes.py) | The scorer reads amounts in name/dose fields as the dose, so strengths stay out of the scored fields. |
| 2026-12-16 | post-14 | Strength shown only when written on the line; brand numbers shown as written ('Budamate 200') | A strength from the drug reference would be a number the summary did not state. |
| 2026-12-16 | post-14 | Pending test stated as a fact + review flag, no 'ask at your visit' | The summary gives no instruction about it; the clinician decides what to tell the patient. |
| 2026-12-16 | post-14 | Pending test is a remark, not a review flag (v2.3) | User decision: no tick needed for it; the sheet and review screen still show it as a fact. The rest of the approval gate is unchanged. |
| 2026-12-16 | post-14 | Explain every medical short form in the output (v2.4) | User request. In-line meaning from the glossary (re-worded only to drop digits and drug names); units and forms once in a short-words list so the medicine lines stay unchanged; the Hindi writer looks sentences up without the new English meanings and adds its own. TB not expanded (glossary meaning adds nothing). |
| 2026-12-17 | post-14 | 'Do not take X' at line start = stop; negated-after-name / hold / avoid = kept off the list + flag (not a stop) | A clear stop verb means the same as STOP. 'Hold', 'avoid' and 'completed, do not give' are not clearly permanent stops, so a human decides; the patient still sees 'do not take'. |
| 2026-12-17 | post-14 | Reduce-by taper rule expanded only when the arithmetic is exact; otherwise flag the whole medicine | Computed steps are start - k x step (documented conversion). Never show the first step's days as the whole course. |
| 2026-12-17 | ML-A | Allow a small trained model (numpy only, no new package, no LLM, no API, offline) | User decision. The model only FINDS medicine / stop lines in unfamiliar formats; the rules and drug_reference still read every value, and anything the model finds that the rules cannot read is flagged and locks the plan. Training labels come from the rule engine (dev 1.0, 0 alarms on 2,000); generalisation is measured by leaving one doctor style out. |
