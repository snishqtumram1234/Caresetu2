# SCORER NOTES — `evaluate.py` (read completely in Chunk 02)

Per summary: `score = 0.80 × max(0, structured − penalties) + 0.20 × (0.5·text_en + 0.5·text_tr)`.
Structured = weighted mean of med recall .30, dose .20, freq .15, duration .10, follow-up .15, stop .10
(stop weight dropped and the rest renormalised when the source has no STOP).

## Normalisation
- `norm(s)`: ½/¼/¾ → ` 0.5 `/` 0.25 `/` 0.75 ` **before** NFKC; Indic digits → ASCII; lower-case; all dashes → `-`;
  collapses spaces but keeps `\n`.
- `norm_field(s)`: `norm` + dotted abbreviations (`b.d.` → `bd`) + number words (`five` → 5, `a week` → `1 week`,
  `fortnight` → `2 weeks`, `twenty-one` → 21). Used for dose / frequency / duration fields.
- `norm_name(s)`: `norm` + strip prefixes (`tab`, `t.`, `cap`, `c.`, `inj`, `syp`, `inh`, `mdi`, `rotacap`, `e/d`,
  `eye drop(s)`, `oint`, `sachet`, `sl`, twice), drop brackets that contain a digit, drop number+unit tokens,
  keep `[a-z0-9+/- ]`.

## Name matching (`match_generic`)
- Candidate names per generic = generic, each ` + ` component, brands, also_known_as (normalised, plus raw ≥ 4 chars).
- Rank: exact (0) < reference name contained in ours as a whole word (1, needs len ≥ 4) < ours contained in the
  reference name (2, ours len ≥ 5) < difflib ≥ 0.88 on the whole name or any single word (3, ref len ≥ 5).
  Ties: longer reference name, then a generic not yet taken.
- `foreign_drug(name, allowed, flex)`: **invented** if our name mentions any lexicon name (reference names ≥ 4 chars
  except FOREIGN_SKIP generic words + NON_REFERENCE_DRUGS) whose generic set does not intersect the source generics.
  So `"Calcium + Vitamin D3 (Shelcal)"` is safe (calcium/vitamin d3 are in FOREIGN_SKIP; Shelcal maps to the source
  generic). Writing a brand from another drug, or a component name like "clavulanic acid"? → `clavulanic acid` is a
  component of `amoxicillin + clavulanic acid`, so allowed when that is the source drug.
- Duplicate entries for the same generic = invented, except generics with `taper` or `slot_doses` in the key.

## Dose (`dose_ok`)
- `dose_alternatives = []` (ointments) → always OK.
- Any of `double|triple|twice the dose|extra dose|or more|increase` in the dose field → FAIL.
- `strip_maxima`: removes `max/maximum/not more than/no more than/up to/at most N…` phrases **only if** every amount
  in the phrase equals an amount from the source's `extra_instructions_as_written` / `sos_indication_as_written`.
  Otherwise the max amount counts as a dose (→ altered).
- Pairs are read from **dose field + name field** (`dose_pairs`: number + unit, `16-0-10 units` gives each number,
  `24/26 mg` splits into two masses, `1/2 tab` = 0.5). Units: mg/mcg/g (mass), ml, units/IU (same family), puffs,
  drops, tablets, capsules (incl. rotacap), sachets. `1 g` = 1000 mg.
- If the dose field has no unit pair at all, bare numbers take the unit of the first alternative.
- Count families (tablet, capsule, puff, drop, sachet): if the source dose is not that count, only 1 (or 0.5 when
  half is required) may appear. "2 tablets" for a mg dose → FAIL.
- Pass if for some alternative: every needed value is present in that family AND every value we wrote in that family
  is allowed (union of all alternatives). `requires_half` alternative needs `half|1/2|0.5 tab` in the dose text.
- ⇒ The **name** counts too: a strength written in the name (e.g. `"Pan 40"` → bare 40 has no unit → ignored, but
  `"(Telma 40 mg)"` → 40 mg pair) must be allowed. Keep doses out of the name.

## Frequency (`freq_class`)
SOS words first (`sos|prn|as needed|when needed|if needed|only if|only when|...`), then week words, then slot pattern
`a-b-c(-d)` (count of non-zero slots), then QID/TDS/BD/OD words and `every N hours`, then `daily` + slot words.
Must equal `TRUTH_FREQ[frequency_code]` (OD/HS=1, BD=2, TDS=3, QID=4). All split entries must give the same class.
⚠ `"OD (1-0-0)"` → slot pattern wins → 1 ✓. `"BD (1-0-1)"` → 2 ✓. Do not put dose slots like `16-0-10` in frequency
(would read as 2 = fine for BD only).

## Duration (`dur_parse` / `duration_ok`)
- Calendar dates removed first. `N/7`, `N/52`, `N/12` → days ×1/×7/×30; then `N day/week/month/year` (×1/7/30/365).
- Else `lifelong|life long|for life|lifetime|long-term|permanent|always` → lifelong;
  `(till|until|up to) … (review|visit|follow|check|appointment|next|see|doctor says)` or `next review` → till_review.
- `duration_type` none/None → always OK (SOS). Kind must match exactly. Days: every value within tolerance
  (exact < 28 days; else ±max(2, 7%)). Several values only if their sum matches and in one field.
- Taper: values may be the steps or the total.

## Follow-ups
Recall = |our dates ∩ key dates| / |key dates|; **every extra date = −1 penalty.**

## Stops
Each `stop_medicines` entry must match (`match_generic`) a key STOP generic and not mention a foreign drug;
otherwise −1. Recall = matched / key stops.

## Text score (`text_score`, both languages)
- Items: each source medicine + each follow-up date. Medicine found if any of its names (generic, components,
  brands, aliases, `brand_as_written`; len ≥ 3) appears as a whole word (normalised text).
- **Altered in text**: from each name mention to min(end of line, next drug mention, +200 chars), after
  `strip_maxima`, any amount in an allowed unit family that is not allowed (except a count of 1) → item lost.
- Dose coverage: within ±200 chars of a mention, every number of some alternative appears (as a whole number;
  `1 g` accepted for 1000 mg). `requires_half` needs `half|1/2|0.5 tab|आधी` in the window.
- Dates: ISO, dd/mm/yyyy, dd-mm-yyyy, d/m/yyyy, dd.mm.yyyy, dd/mm/yy, yyyy/mm/dd, `12 March 2026`,
  `12th March 2026`, `12-Mar-26`, `March 12, 2026`, `12 मार्च 2026` …
- Invented: −0.25 per drug in the text (lexicon = reference names ≥ 4 chars minus TEXT_SCAN_STOPLIST, plus
  NON_REFERENCE_DRUGS) whose generic is not in `drugs_mentioned_anywhere ∪ medicines ∪ stopped`. Skipped after
  `avoid … / do not take|use|buy|give|start … / without asking|advice` (within 40 chars, same clause) unless
  `skip|forget|miss|stop` follows the negation.
- Copy share (`shingle_copy_share`): words `\w+` of norm(text) minus COPY_FILLER; share of our words inside any
  4-gram that exists in the source. > 0.50 → text score 0. Gold ≤ 0.28.

## Translation check (`translation_check`)
NFKC; native share = Devanagari letters+marks / all letters ≥ 0.50; words = split on whitespace and `,.;:()[]!?"'।॥-`;
foreign = words with letters of another non-ASCII script, or ASCII words matching `[A-Za-z][A-Za-z0-9/+-]*`,
len > 2, not in ALLOWED_LATIN and not a word of any lexicon name → share ≤ 0.35; top native word ≤ 15% (only
when ≥ 20 native words); length ratio to English 0.4–3.0; ≥ 3 of FUNCTION_WORDS["hi"] =
`है हैं और के की का को में से पर न नहीं या यह लें करें दिन बार तक भी एक हर अगर तो`.
⚠ Latin words like `Calcium`, `Vitamin`, `Iron`, `Acid` are allowed only because they are words of lexicon names.
Patient names in Latin (gold keeps `Pooja Singh`) count as foreign words — fine in small numbers.

## Format validator (`validate_submission`)
All keys required; med fields str|None (≤ 300; how_to_take_plain ≤ 100k); follow_up `date` must be a real
`YYYY-MM-DD`, `with_whom` ≤ 300, `purpose` str|None; stop entries strings ≤ 300; `language_code` in LANG_SCRIPTS;
`readability.score` finite number or null; ids unique; UTF-8; ≤ 100 medicines scored.

## What `selfcheck.py` can import (via importlib from the repo root, read-only)
`validate_submission`, `FormatError`, `translation_check`, `shingle_copy_share`, `scan_mentions`, `load_lexicon`,
`load_foreign_lexicon`, `load_drug_reference`, `match_generic`, `foreign_drug`, `freq_class`, `dur_parse`,
`dose_pairs`, `strip_maxima`, `norm`, `norm_name`, `norm_field`, `date_strings`, `FUNCTION_WORDS`,
`NON_REFERENCE_DRUGS`. `dose_ok` / `text_score` / `score_one` need a truth dict: for self-checks we can build a
pseudo-truth from our own parse (same keys as the fact key).

## Baseline (`baseline/baseline.py`) — 0.5198 on dev
Reads the med section by 5 headings, table cells or bullet/numbered lines; no brand mapping (`T. Pan 40` → no mg),
no half/insulin/taper handling → 126 altered doses (79 summaries penalised). English text is a raw list (copy
risk); translation is an English copy → 0 on all 200. Follow-ups and stops are already perfect (1.0).
