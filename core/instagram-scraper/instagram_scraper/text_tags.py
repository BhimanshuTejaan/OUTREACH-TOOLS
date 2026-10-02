"""Deterministic Unicode-aware caption tags; no network or AI required."""
from __future__ import annotations

import re
import unicodedata


def _word(ch: str) -> bool:
    return ch == "_" or unicodedata.category(ch)[:1] in ("L", "N", "M")


def _extract(caption: str | None, marker: str, allow_dot: bool) -> list[str]:
    source = caption or ""
    found: dict[str, None] = {}
    for match in re.finditer(re.escape(marker), source):
        start = match.start()
        if start and (_word(source[start - 1]) or source[start - 1] == marker):
            continue
        position = start + 1
        while position < len(source):
            ch = source[position]
            if _word(ch) or (allow_dot and ch == "." and position + 1 < len(source)
                             and _word(source[position + 1]) and position > start + 1):
                position += 1
            else:
                break
        if position > start + 1:
            found[source[start + 1:position]] = None
    return list(found)


def hashtags(caption: str | None) -> list[str]:
    return _extract(caption, "#", False)


def mentions(caption: str | None) -> list[str]:
    return _extract(caption, "@", True)
