"""Regular expressions compiled on first use.

A hook starts a new process for each tool call. Compiling every pattern of the lexicon at import costs more than
the whole latency budget, while one prompt reaches only the patterns its keywords gate in. ``compile`` returns a
pattern that compiles itself the first time it is used and then behaves as the compiled pattern does.

Most patterns cannot match most texts. ``prefilter.json`` (built by ``tools/build_prefilter.py``) lists, for each
pattern, literals one of which every match must contain; a text with none of them gets the no-match answer without
the pattern being compiled. A pattern missing from the table is always run, so a stale table costs time, never a
match.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections.abc import Callable, Iterator, Mapping
from importlib.resources import files
from typing import Any

TABLE = files(__name__.rpartition(".")[0]) / "prefilter.json"  # importlib.resources: works inside the zipapp too
REGISTRY: list[LazyPattern] = []  # every pattern made by ``compile``, for the table builder and the tests
_table: dict[str, tuple[bool, tuple[str, ...]]] | None = None
_NO_ENTRY = (False, ())
_ASKS_BEFORE_COMPILING = 64  # past this, compiling once is cheaper than judging each string in Python
_DIRECT = ("search", "match", "fullmatch", "finditer", "findall", "sub", "subn", "split")


def key(source: str, flags: int) -> str:
    return hashlib.sha256(f"{flags}\0{source}".encode()).hexdigest()[:20]


def _load() -> dict[str, tuple[bool, tuple[str, ...]]]:
    global _table
    if _table is None:
        try:
            data = json.loads(TABLE.read_text(encoding="utf-8"))
            _table = {k: (bool(v[0]), tuple(v[1])) for k, v in data["patterns"].items()}
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            _table = {}  # no table: every pattern runs
    return _table


_last_folded: tuple[str, str | None] = ("", "")


def _folded(string: str) -> str | None:
    """``string`` lower-cased, or None when it is not ASCII (case folding then reaches past ASCII). Remembers the
    last string, which every pattern of one assessment asks about in turn."""
    global _last_folded
    if _last_folded[0] is not string:
        _last_folded = (string, string.lower() if string.isascii() else None)
    return _last_folded[1]


class LazyPattern:
    # No __slots__: once compiled, the compiled pattern's own methods are set on the instance, so later calls go
    # straight to the regular expression engine without this wrapper.

    def __init__(self, source: str, flags: int = 0) -> None:
        self._source = source
        self._flags = flags
        self._compiled: re.Pattern[str] | None = None
        self._entry: tuple[bool, tuple[str, ...]] | None = None
        # One tuple, so a concurrent reader never pairs one text with another text's result.
        self._last: tuple[str | None, bool] = (None, True)
        self._asked = 0

    def could_match(self, string: str) -> bool:
        """False only when the table proves no match is possible in ``string``."""
        if self._entry is None:
            self._entry = _load().get(key(self._source, self._flags), _NO_ENTRY)
        ignorecase, literals = self._entry
        if not literals:
            return True
        seen, seen_result = self._last
        if string is seen:  # the engine searches one text from many positions; judge it once
            return seen_result
        self._asked += 1
        if self._asked > _ASKS_BEFORE_COMPILING and self._compiled is None:
            self.compiled  # noqa: B018 - compiles and binds the direct methods for every later call
        if ignorecase:
            folded = _folded(string)
            result = True if folded is None else any(literal in folded for literal in literals)
        else:
            result = any(literal in string for literal in literals)
        self._last = (string, result)
        return result

    @property
    def compiled(self) -> re.Pattern[str]:
        if self._compiled is None:
            compiled = re.compile(self._source, self._flags)
            self._compiled = compiled
            for name in _DIRECT:
                setattr(self, name, getattr(compiled, name))
        return self._compiled

    @property
    def pattern(self) -> str:
        return self._source

    @property
    def flags(self) -> int:
        return self.compiled.flags

    @property
    def groupindex(self) -> Mapping[str, int]:
        return self.compiled.groupindex

    def search(self, string: str, pos: int = 0, endpos: int = sys.maxsize) -> re.Match[str] | None:
        return self.compiled.search(string, pos, endpos) if self.could_match(string) else None

    def match(self, string: str, pos: int = 0, endpos: int = sys.maxsize) -> re.Match[str] | None:
        return self.compiled.match(string, pos, endpos) if self.could_match(string) else None

    def fullmatch(self, string: str, pos: int = 0, endpos: int = sys.maxsize) -> re.Match[str] | None:
        return self.compiled.fullmatch(string, pos, endpos) if self.could_match(string) else None

    def finditer(self, string: str, pos: int = 0, endpos: int = sys.maxsize) -> Iterator[re.Match[str]]:
        return self.compiled.finditer(string, pos, endpos) if self.could_match(string) else iter(())

    def findall(self, string: str, pos: int = 0, endpos: int = sys.maxsize) -> list[Any]:
        return self.compiled.findall(string, pos, endpos) if self.could_match(string) else []

    def sub(self, repl: str | Callable[[re.Match[str]], str], string: str, count: int = 0) -> str:
        return self.compiled.sub(repl, string, count) if self.could_match(string) else string

    def subn(self, repl: str | Callable[[re.Match[str]], str], string: str, count: int = 0) -> tuple[str, int]:
        return self.compiled.subn(repl, string, count) if self.could_match(string) else (string, 0)

    def split(self, string: str, maxsplit: int = 0) -> list[str | Any]:
        return self.compiled.split(string, maxsplit) if self.could_match(string) else [string]

    def __eq__(self, other: object) -> bool:
        return isinstance(other, LazyPattern) and (self._source, self._flags) == (other._source, other._flags)

    def __hash__(self) -> int:
        return hash((self._source, self._flags))

    def __repr__(self) -> str:
        return f"LazyPattern({self._source[:40]!r}{'...' if len(self._source) > 40 else ''})"


def compile(pattern: str, flags: int = 0) -> LazyPattern:
    made = LazyPattern(pattern, flags)
    REGISTRY.append(made)
    return made
