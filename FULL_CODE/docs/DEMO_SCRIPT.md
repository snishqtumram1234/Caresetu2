# DEMO SCRIPT — 5 minutes

Before the demo (repo root, venv active, pack unpacked):
```
cd FULL_CODE
python -m uvicorn app.main:app --port 8000
```
Open http://localhost:8000 in a browser. Use **H2S-9U1YB63F** (a dev summary: two inhalers, an SOS reliever
with a daily maximum, a prednisolone taper, a STOP line, a chest-clinic follow-up).

## 0:00 – 0:40 · The problem
- A discharge summary is written for doctors: `Inhaler Budesonide + Formoterol (6/200 mcg) 2 puffs twice daily…`,
  `Tablet Prednisolone (Wysolone) 40 mg once daily in the morning for 3 days, then 30 mg … then stop`.
- The patient goes home with it and must get every dose right, in their own language.
- CareSetu's rule: never add, drop or change a medical instruction. Faithfulness first, then plain words.

## 0:40 – 2:00 · Review screen (`/review/H2S-9U1YB63F`)
- Left: the source. Medicine lines are green, the STOP line is red.
- Right: each medicine with its source line underneath. Point at the taper: every step's dose is shown.
- The top box lists flags and alarms. This summary has none; show that the sheet stays locked until the
  clinician ticks "I have compared every medicine…".
- Optional: paste a broken summary on the home page to show a flag or alarm on the review screen.

## 2:00 – 3:15 · Fridge sheet (`/sheet/H2S-9U1YB63F?lang=hi`)
- Red box first: the danger signs, in Hindi, with a space for the hospital phone number.
- Medicine table: colour dot (match it to the packet), dose in Latin digits, morning / afternoon / night ticks
  only where the summary gives them, food timing, how long.
- STOP box: Propranolol 10 mg, with the reason from the summary (it can tighten the airways).
- Click **Listen**: the browser reads the Hindi plan aloud (hi-IN voice if installed).
- Switch to English. Click **Print / Save as PDF** to show the A4 page.

## 3:15 – 3:45 · Week timetable (`/week/H2S-9U1YB63F?lang=hi`)
- 7-day tick boxes: two a day for the twice-daily inhaler. The SOS reliever is listed separately ("only when needed").

## 3:45 – 4:40 · Does it work? (terminal, repo root)
```
python evaluate.py --submission dev_predictions.jsonl --truth data/dev_fact_key.jsonl
```
- Dev 200: PRIMARY 1.0000, 0 hard penalties, every Hindi text passes (baseline: 0.5198, 79 summaries penalised).
- `python FULL_CODE/scripts/check_all.py`: all 2,000 summaries, 0 crashes, 0 alarms.
- Honest note (SCORES.md): the rules fit this pack's five summary styles. Unknown lines are flagged, never
  dropped.

## 4:40 – 5:00 · Responsibility
- Clinician-assisting only, with an approval gate, flags and an escalation box on every sheet.
- Deterministic rules: no AI model, no data leaves the machine, every number traceable to its source line.
