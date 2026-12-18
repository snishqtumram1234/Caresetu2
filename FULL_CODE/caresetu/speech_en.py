"""The words the English audio speaks: the approved English fridge sheet, in the sheet's order.

Same rules as the Hindi audio (speech_hi): only the approved sheet's own lines are spoken (danger signs,
medicines, stops, pending tests, visits, advice). Never spoken: the patient's name, age, hospital, ids.
Numbers stay as digits: the English voice (ElevenLabs) reads them correctly, and the sheet shows the same
digits. build() refuses (problems) if a medicine is missing from the speech or a private detail is in it.
"""

from __future__ import annotations

from .speech_hi import INTRO_EN, OUTRO_EN


def _end(s: str) -> str:
    s = s.strip().rstrip(".;: ")
    return s + "." if s else ""


def sheet_lines(ctx: dict) -> list[str]:
    """The approved English sheet (views.sheet_model(res, 'en')) as lines to speak."""
    ui = ctx["ui"]
    lines = [INTRO_EN]
    if ctx["warnings"]:
        lines.append(_end(ui["warning"].capitalize()))
        lines += [_end(w) for w in ctx["warnings"]]
    rows = ctx["rows"]
    if rows:
        lines.append(_end(f"{ui['medicines']}: {len(rows)} in all"))
        if ui.get("packet"):
            lines.append(_end(ui["packet"]))
        labels = ctx["slot_header"]
        for i, r in enumerate(rows, 1):
            parts = [f"{ui['medicine']} {i}: {r.name}"]
            if r.dose:
                parts.append(r.dose)
            if r.slots:
                labs = list(labels) + [""] * (len(r.slots) - len(labels))  # never drop an amount
                parts.append(
                    ", ".join(
                        f"{lab}: {amt}" if lab else amt
                        for lab, amt in zip(labs, r.slots, strict=False)
                        if amt
                    )
                )
            if r.when:
                parts.append(r.when)
            if getattr(r, "time_missing", False) and ui.get("ask_time"):
                parts.append(ui["ask_time"].strip("()"))
            if r.food:
                parts.append(r.food)
            if r.how_long:
                parts.append(r.how_long)
            parts += r.notes
            lines.append(" ".join(_end(p) for p in parts if p and _end(p)))
    if ctx["continue_previous"]:
        lines.append(_end(ctx["continue_previous"]))
    for key, items in (("stop", ctx["stops"]), ("pending", ctx["pending"]), ("visits", ctx["visits"])):
        if items:
            lines.append(_end(ui[key].capitalize() if ui[key].isupper() else ui[key]))
            lines += [_end(x) for x in items]
    for title, items in ctx["advice"]:
        lines.append(_end(title))
        lines += [_end(x) for x in items]
    lines.append(OUTRO_EN)
    return [ln for ln in lines if ln]


def build(ctx: dict) -> tuple[str, list[str]]:
    """-> (speech text, problems). The speech is used only if problems is empty."""
    text = "\n".join(sheet_lines(ctx))
    problems = [f"medicine not spoken: {r.name}" for r in ctx["rows"] if r.name not in text]
    for private in (ctx.get("patient"), ctx.get("hospital")):
        if private and private != "the hospital" and private in text:
            problems.append("the speech would contain the patient's name or hospital")
    return text, problems
