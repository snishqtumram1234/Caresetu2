# ASSUMPTIONS — how CareSetu frames the problem

Who the plan is written for, and how each of their needs maps to a feature: `WHO_READS_THIS.md`.

## The problem

A discharge summary is written for doctors. A patient going home needs to know five things: which medicines
to take (how much, when, for how long), which to stop, when to come back, what danger signs mean "come now",
and what to eat and do. Getting any of these wrong is worse than writing them clumsily. So the first goal is
**faithfulness**: never add, drop or change a medical instruction. Plain words and Hindi come second.

## Why rules, not an AI model

- **Every number must be traceable.** A rule copies the dose, duration and date from a known line, and the
  review screen shows that line. A generative model can produce a fluent but wrong dose, and nothing shows
  where it came from.
- **Deterministic.** The same summary always gives the same plan (tested byte for byte), so a reviewed plan
  stays reviewed.
- **The inputs are structured.** The pack uses five summary styles with a closed vocabulary (DATA_NOTES.md),
  which rules handle completely.
- **Runs anywhere.** The engine needs no GPU, no network and no model download, and no data leaves the
  machine. Optional extras in the web app only: the offline translator (a download), and Hindi audio, which
  sends the plan's medical text (no name or ids) to ElevenLabs only after the reviewer's consent tick.

The price: a new hospital format needs new rules. We make that failure visible: unknown lines raise
accounting alarms or Hindi fall-back flags. It is never silent.

## What we infer (documented conversions only)

| From the summary | We write | Why it is safe |
|---|---|---|
| `x 5/7`, `x 2/52`, `x 3/12` | 5 days, 2 weeks, 3 months | standard notation (glossary), same quantity |
| `T. Pan 40` | Pantoprazole 40 mg | the unit comes from the reference strength list of that brand; a number that is not one of its strengths (`T. Pan 45`) is flagged for review |
| `BD`, `1-0-1` | "twice a day", "दिन में 2 बार" | frequency code → count (glossary) |
| `½ tab of 25 mg` | ½ tablet of 25 mg (12.5 mg) | arithmetic on the written numbers |
| `12-0-6 U` (insulin) | 12 units before breakfast, 6 units before dinner | slot pattern → meals (glossary) |
| `05/06/2026` | 2026-06-05 (Friday, 5 June 2026) | the same date, day-first as in every summary |
| Abbreviations (LSCS, HbA1c…) | the glossary's plain meaning in brackets | official glossary; skipped when ambiguous |

## What we never infer

- A medicine that is not in the discharge-medication section (hospital course, history and investigations
  never produce take-home medicines). Hospital-only drugs (`used_at_discharge = no`) are never take-home.
- The names of "previous medicines" when the summary only says "continue previous medications for X".
- A time of day the summary did not give. The fridge sheet ticks a column only for a written slot pattern
  (1-0-1) or a stated time (HS, after breakfast, after lunch); otherwise it says "time not written: ask your
  doctor when".
- A tablet count other than 1 for a mg prescription ("2 tablets" could double the dose).
- A follow-up date outside the follow-up section, or a stop instruction that is not a STOP line.
- A warning sign, diet or activity line that is not in the summary. Each source line maps to one plan line.
- A number in a reworded sentence that the source line does not hold. Rewrite rules that would add one are
  switched off automatically.

## Assumptions about the data

- Summaries are UTF-8 plain text from the official pack. Dates are day-first (Indian style).
- The drug reference (81 drugs) and glossary (257 rows) are complete for this pack. A drug outside the
  reference is not invented as a medicine: its line raises an accounting alarm for review.
- The pack is synthetic. No real patient data is used anywhere.
