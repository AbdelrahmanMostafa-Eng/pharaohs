"""Necessary literals of a regular expression, for skipping patterns that cannot match.

``necessary(source, flags)`` returns a set of strings such that every match of the pattern contains at least one of
them, or None when no such set is known. A text that contains none of them cannot match, so the pattern need not
be compiled for it. The analysis runs at build time (``tools/build_prefilter.py``); the engine only reads its
result. Anything the analysis does not understand yields None, which keeps the pattern in play.
"""

from __future__ import annotations

import re
from typing import Any

Literals = frozenset[str] | None
_MAX_CLASS = 12  # a character class larger than this is not worth a set


def _better(a: Literals, b: Literals) -> Literals:
    if a is None:
        return b
    if b is None:
        return a
    key_a = (min(map(len, a)), -len(a))
    key_b = (min(map(len, b)), -len(b))
    return a if key_a >= key_b else b


def _sequence(items: Any) -> Literals:
    from re import _constants as c  # type: ignore[attr-defined]

    best: Literals = None
    run: list[str] = []

    def flush() -> None:
        nonlocal best, run
        if run:
            best = _better(best, frozenset({"".join(run)}))
            run = []

    for op, av in items:
        if op is c.LITERAL:
            run.append(chr(av))
            continue
        if op is c.AT:  # zero width: does not break a run of adjacent literals
            continue
        flush()
        best = _better(best, _node(op, av))
    flush()
    return best


def _node(op: Any, av: Any) -> Literals:
    from re import _constants as c  # type: ignore[attr-defined]

    if op is c.IN:
        chars: set[str] = set()
        for kind, value in av:
            if kind is c.LITERAL:
                chars.add(chr(value))
            elif kind is c.RANGE and value[1] - value[0] < _MAX_CLASS:
                chars.update(chr(code) for code in range(value[0], value[1] + 1))
            else:  # NEGATE, CATEGORY, large ranges
                return None
        return frozenset(chars) if 0 < len(chars) <= _MAX_CLASS else None
    if op is c.SUBPATTERN:
        _group, add, remove, pattern = av
        if (add | remove) & re.IGNORECASE:
            return None
        return _sequence(pattern)
    if op is c.BRANCH:
        union: set[str] = set()
        for branch in av[1]:
            found = _sequence(branch)
            if found is None:
                return None
            union |= found
        return frozenset(union)
    if op in (c.MAX_REPEAT, c.MIN_REPEAT, getattr(c, "POSSESSIVE_REPEAT", None)):
        low, _high, pattern = av
        return _sequence(pattern) if low >= 1 else None
    if op is getattr(c, "ATOMIC_GROUP", None):
        return _sequence(av)
    if op is c.ASSERT:  # a positive lookaround still needs its text to be in the string
        return _sequence(av[1])
    return None  # ANY, NOT_LITERAL, ASSERT_NOT, CATEGORY, GROUPREF, GROUPREF_EXISTS, ...


def necessary(source: str, flags: int = 0) -> Literals:
    """Strings at least one of which every match contains (lower-cased when the pattern ignores case), or None."""
    from re import _parser  # type: ignore[attr-defined]

    try:
        parsed = _parser.parse(source, flags)
    except re.error:
        return None
    ignorecase = bool((flags | parsed.state.flags) & re.IGNORECASE)
    found = _sequence(list(parsed))
    if found is None or not found or any(not item for item in found):
        return None
    if ignorecase:
        # Case folding can match an ASCII letter with a non-ASCII one (K and the Kelvin sign), so only ASCII
        # literals are kept, and the engine applies them to ASCII text only.
        if not all(item.isascii() for item in found):
            return None
        return frozenset(item.lower() for item in found)
    return found
