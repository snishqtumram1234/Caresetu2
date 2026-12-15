"""Unicode and whitespace cleanup that keeps fractions, slots and numbers intact."""

from __future__ import annotations

import re

_DASHES = re.compile("[‐‑‒–—―−]")
_SPACES = re.compile("[  -   　\t]")
_ZERO_WIDTH = re.compile("[​‌‍﻿]")
_QUOTES = {"‘": "'", "’": "'", "“": '"', "”": '"'}
_FRACTION_SLASH = "⁄"
_BULLETS = re.compile("^(\\s*)[●▪◦‣⁃·](?=\\s)", re.M)


def normalize(text: str) -> str:
    """Clean a summary for parsing.

    - CRLF / CR -> LF; tabs, NBSP and other spaces -> ' '; zero-width characters removed;
    - en/em dashes and minus -> '-' (so '1–0–1' reads as a slot pattern);
    - curly quotes -> straight; fraction slash -> '/'; other bullet glyphs -> '•';
    - trailing spaces removed. Leading indentation, '½', '¼', '¾', '•', digits and units are kept as they are.
    """
    if not text:
        return ""
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    t = _ZERO_WIDTH.sub("", t)
    t = _SPACES.sub(" ", t)
    t = _DASHES.sub("-", t)
    for a, b in _QUOTES.items():
        t = t.replace(a, b)
    t = t.replace(_FRACTION_SLASH, "/")
    t = _BULLETS.sub(lambda m: m.group(1) + "•", t)
    return "\n".join(line.rstrip() for line in t.split("\n")).strip("\n")
