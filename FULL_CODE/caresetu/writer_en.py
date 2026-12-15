"""English plain-language plan from templates."""

from __future__ import annotations

from .models import Plan


def write_en(plan: Plan) -> str:
    lines = ["MY CARE PLAN - Chandrapuri District Hospital", "", "YOUR MEDICINES (take exactly as written)"]
    lines += ["Please ask your doctor or nurse to explain your medicines."]
    lines += ["", "If anything here is unclear, ask your doctor or nurse before changing any medicine."]
    return "\n".join(lines)
