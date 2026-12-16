"""advice.py: follow-up line shapes and advice lists (pattern snippets)."""

import pytest

from caresetu.advice import advice_lists, parse_follow_up
from caresetu.sections import split_sections


@pytest.mark.parametrize(
    "line,expect",
    [
        (
            "  • PNC visit at 6 weeks - Obstetrics & Gynaecology OPD on 07/07/2026;"
            " bring reports: Hb, Urine routine",
            ("2026-07-07", "Obstetrics & Gynaecology OPD", "PNC visit at 6 weeks", ["Hb", "Urine routine"]),
        ),
        (
            "  * Wound check - Surgery OPD on 13.05.2026 (POD 8)",
            ("2026-05-13", "Surgery OPD", "Wound check", []),
        ),
        (
            "- Surgery OPD on 01-May-26 - Suture removal (POD 10)",
            ("2026-05-01", "Surgery OPD", "Suture removal", []),
        ),
        (
            "- General Surgery OPD on 05-May-26 - Review with HPE report",
            ("2026-05-05", "General Surgery OPD", "Review with HPE report", []),
        ),
        (
            "- Cardiology OPD on 11/09/2026 (Fri) - Review with reports with ECG, S. Creatinine",
            ("2026-09-11", "Cardiology OPD", "Review with reports", ["ECG", "S. Creatinine"]),
        ),
        (
            "- OBG OPD on 19-Jun-26 - PNC visit at 6 weeks with Hb",
            ("2026-06-19", "OBG OPD", "PNC visit at 6 weeks", ["Hb"]),
        ),
        (
            "- OBG OPD on 11-Jul-26 - BP review with home BP chart",
            ("2026-07-11", "OBG OPD", "BP review with home BP chart", []),
        ),
        (
            "  - Review with reports in Chest OPD on 08 Sep 2026 (Tue). Please bring: CBC.",
            ("2026-09-08", "Chest OPD", "Review with reports", ["CBC"]),
        ),
        (
            "  - Get Lipid profile (fasting) done on 4th September 2026 (Hospital laboratory)",
            ("2026-09-04", "Hospital laboratory", "Lipid profile (fasting)", []),
        ),
        (
            "  - Fasting lipid profile on 28th July 2026 (Tue) at Hospital laboratory",
            ("2026-07-28", "Hospital laboratory", "Fasting lipid profile", []),
        ),
    ],
)
def test_follow_up_shapes(line: str, expect: tuple) -> None:
    (fu,) = parse_follow_up(line)
    assert (fu.date, fu.with_whom, fu.purpose, fu.tests_to_bring) == expect


def test_follow_up_without_date_gives_nothing() -> None:
    assert parse_follow_up("- Review in OPD after reports") == []


def test_advice_lists_keep_every_line_as_written() -> None:
    text = (
        "Adv:\n  Diet:\n  - Low salt diet\n  - Oral fluids 2-3 L/day\n  Activity:\n  - Walk daily\n"
        "  Wound:\n  - Keep wound dry\n  Others:\n  - Stop smoking\n"
        "Review SOS if:\n- Fever > 100.4 F (38 C)\n"
    )
    lists = advice_lists(split_sections(text))
    assert lists == {
        "warning_signs": ["Fever > 100.4 F (38 C)"],
        "diet": ["Low salt diet", "Oral fluids 2-3 L/day"],
        "activity": ["Walk daily"],
        "wound_care": ["Keep wound dry"],
        "other_advice": ["Stop smoking"],
    }
