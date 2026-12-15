"""normalize(): cleanup that keeps fractions, slots, bullets and units."""

from caresetu.normalize import normalize


def test_dashes_spaces_line_endings() -> None:
    raw = "Tab. X 500 mg 1–0–1\r\n\tafter food  \r\n"
    assert normalize(raw) == "Tab. X 500 mg 1-0-1\n after food"


def test_keeps_half_bullets_and_indent() -> None:
    raw = "  • Tab. Aldactone 25 mg ½-0-0\n    - x 5/7"
    assert normalize(raw) == raw


def test_other_bullet_glyphs_become_bullet_and_fraction_slash() -> None:
    assert normalize("  ● Tab. A 1⁄2 tab") == "  • Tab. A 1/2 tab"


def test_empty() -> None:
    assert normalize("") == ""
