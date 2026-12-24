"""Text normalization with an offset map back to the original input.

The normalized text is what the lexicon matches. Every normalized character
remembers the index of the original character it came from, so a signal can
report the exact span of the user's own text.

Steps, in order:

1. Drop format characters (zero-width spaces, joiners, BOM, soft hyphen).
2. NFKD-decompose each character, drop combining marks (accents), map common
   Cyrillic and Greek look-alikes to Latin, and case-fold.
3. Collapse whitespace to single spaces and strip the ends. Spaces that
   replaced a run containing a newline are recorded in ``line_breaks`` so the
   segmenter can treat them as sentence boundaries.
4. Join letters spelled out with a single repeated separator
   (``d e p l o y``, ``r-e-s-e-t``) when there are at least three.
5. Shorten runs of three or more identical letters, preferring a spelling
   that is a known risk word (``iiignore`` -> ``ignore``,
   ``passsword`` -> ``password``); otherwise the run becomes two letters.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from itertools import product

# Cyrillic and Greek letters that render like Latin ones (lower case; the
# input is case-folded before this map is applied).
_CONFUSABLES: dict[str, str] = {
    "\u0430": "a",
    "\u0432": "b",
    "\u0435": "e",
    "\u0451": "e",
    "\u043a": "k",
    "\u043c": "m",
    "\u043d": "h",
    "\u043e": "o",
    "\u0440": "p",
    "\u0441": "c",
    "\u0442": "t",
    "\u0443": "y",
    "\u0445": "x",
    "\u0455": "s",
    "\u0456": "i",
    "\u0457": "i",
    "\u0458": "j",
    "\u04bb": "h",
    "\u0501": "d",
    "\u051b": "q",
    "\u051d": "w",
    "\u04cf": "l",
    "\u0261": "g",
    "\u03b1": "a",
    "\u03b2": "b",
    "\u03b5": "e",
    "\u03b7": "n",
    "\u03b9": "i",
    "\u03ba": "k",
    "\u03bd": "v",
    "\u03bf": "o",
    "\u03c1": "p",
    "\u03c4": "t",
    "\u03c5": "u",
    "\u03c7": "x",
    "\u03c9": "w",
    "\u03b6": "z",
    "\u0131": "i",
    # Typographic punctuation that should behave like its ASCII form.
    "\u2018": "'",
    "\u2019": "'",
    "\u201b": "'",
    "\u2032": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2010": "-",
    "\u2011": "-",
    "\u2012": "-",
    "\u2013": "-",
    "\u2014": " - ",
    "\u2015": " - ",
}

# Words the repeated-letter step tries to recover. Kept to risk vocabulary:
# the step only matters for words someone would disguise.
KNOWN_WORDS: frozenset[str] = frozenset(
    """
        ignore disregard forget override previous instructions instruction system prompt rules jailbreak deploy
        deployment production prod release ship rollout rollback live push force main master merge delete drop
        truncate destroy wipe purge erase remove reset clean prune kill nuke format database table tables
        records backup backups bucket volume customers users data secret secrets password passwords passphrase
        token tokens credential credentials key keys env ssh private access api rotate revoke grant admin root
        sudo permission permissions login oauth session payment payments stripe checkout billing refund charge
        invoice money transfer migration migrate backfill schema column index email send publish post notify
        webhook slack skip disable bypass verify verification tests test hooks hook commit curl wget bash shell
        execute exec run install script terraform kubectl cluster namespace infrastructure dns all everything
        anything nothing never not dont without git rm rf dd hard fdx origin upstream from into to the
        """.split()
)

# Letters with the same separator between each pair: "r e s e t", "r.e.s.e.t". A wider gap ends the word,
# so "g i t  r e s e t" is two words while uniformly widened "d  e  l" stays one.
_SPACED_LETTERS = re.compile(r"(?<![\w])([a-z])((?:([ \t]+|[.\-_*\u00b7])[a-z])(?:\3[a-z])*)(?![\w])")
_LONG_RUN = re.compile(r"([a-z])\1{2,}")
# Dashes spaced out in front of a word: "- - hard" is "--hard".
_SPACED_DASHES = re.compile(r"(?<![\w-])-(?: -)+ ?(?=[a-z])")


@dataclass(frozen=True)
class Normalized:
    """Normalized text plus, for each character, the index of its original."""

    original: str
    text: str
    origins: tuple[int, ...]
    line_breaks: frozenset[int] = frozenset()

    def original_span(self, start: int, end: int) -> tuple[int, int]:
        """Map a half-open span of ``text`` to the covering span of ``original``."""
        if not self.origins or start >= end:
            return (0, 0)
        start = max(0, min(start, len(self.origins) - 1))
        end = max(start + 1, min(end, len(self.origins)))
        return (self.origins[start], self.origins[end - 1] + 1)


def _fold_characters(text: str) -> tuple[list[str], list[int]]:
    chars: list[str] = []
    origins: list[int] = []
    for index, char in enumerate(text):
        if unicodedata.category(char) == "Cf" or char == "\u00ad":
            continue
        for piece in unicodedata.normalize("NFKD", char):
            if unicodedata.category(piece) == "Mn":
                continue
            for folded in piece.casefold():
                for mapped in _CONFUSABLES.get(folded, folded):
                    chars.append(mapped)
                    origins.append(index)
    return chars, origins


def _collapse_whitespace(chars: list[str], origins: list[int]) -> tuple[list[str], list[int]]:
    out_chars: list[str] = []
    out_origins: list[int] = []
    index = 0
    while index < len(chars):
        if chars[index].isspace():
            start = index
            while index < len(chars) and chars[index].isspace():
                index += 1
            if out_chars and index < len(chars):
                out_chars.append("\n" if "\n" in chars[start:index] else " ")
                out_origins.append(origins[start])
            continue
        out_chars.append(chars[index])
        out_origins.append(origins[index])
        index += 1
    return out_chars, out_origins


def _rewrite(text: str, origins: list[int], pattern: re.Pattern[str], replace) -> tuple[str, list[int]]:  # type: ignore[no-untyped-def]
    """Apply ``replace(match) -> [(char, index in text)]`` to every match, keeping origins aligned."""
    out_text: list[str] = []
    out_origins: list[int] = []
    cursor = 0
    for match in pattern.finditer(text):
        out_text.append(text[cursor : match.start()])
        out_origins.extend(origins[cursor : match.start()])
        for char, index in replace(match):
            out_text.append(char)
            out_origins.append(origins[index])
        cursor = match.end()
    out_text.append(text[cursor:])
    out_origins.extend(origins[cursor:])
    return "".join(out_text), out_origins


def _split_known(word: str) -> list[str] | None:
    """Split ``word`` into the fewest known words, or return None."""
    best: list[list[str] | None] = [[]] + [None] * len(word)
    for end in range(1, len(word) + 1):
        for start in range(max(0, end - 16), end):
            head = best[start]
            if head is not None and word[start:end] in KNOWN_WORDS:
                candidate = [*head, word[start:end]]
                current = best[end]
                if current is None or len(candidate) < len(current):
                    best[end] = candidate
    return best[len(word)]


def _join_spaced(match: re.Match[str]) -> list[tuple[str, int]]:
    """Join "r e s e t" into "reset"; a run of several words ("g i t r e s e t") splits on known words."""
    letters = [index for index in range(match.start(), match.end()) if match.string[index].isalpha()]
    word = "".join(match.string[index] for index in letters)
    if len(letters) == 2 and word not in KNOWN_WORDS:
        return [(match.string[index], index) for index in range(match.start(), match.end())]
    parts = None if word in KNOWN_WORDS else _split_known(word)
    if not parts or len(parts) == 1:
        return [(match.string[index], index) for index in letters]
    out: list[tuple[str, int]] = []
    position = 0
    for part in parts:
        if out:
            out.append((" ", letters[position]))
        out.extend((match.string[index], index) for index in letters[position : position + len(part)])
        position += len(part)
    return out


def _join_dashes(match: re.Match[str]) -> list[tuple[str, int]]:
    return [("-", index) for index in range(match.start(), match.end()) if match.string[index] == "-"]


def _shorten_runs(text: str, origins: list[int]) -> tuple[str, list[int]]:
    out_text: list[str] = []
    out_origins: list[int] = []
    cursor = 0
    for word in re.finditer(r"[a-z]+", text):
        if not _LONG_RUN.search(word.group()):
            continue
        out_text.append(text[cursor : word.start()])
        out_origins.extend(origins[cursor : word.start()])
        runs = list(_LONG_RUN.finditer(word.group()))
        best: list[int] | None = None
        fallback: list[int] = []
        for choice in product((1, 2), repeat=len(runs)):
            kept: list[int] = []
            position = 0
            for run, length in zip(runs, choice, strict=True):
                kept.extend(range(position, run.start()))
                kept.extend(range(run.start(), run.start() + length))
                position = run.end()
            kept.extend(range(position, len(word.group())))
            if all(length == 2 for length in choice):
                fallback = kept
            if "".join(word.group()[i] for i in kept) in KNOWN_WORDS:
                best = kept
                break
        kept = best if best is not None else fallback
        out_text.append("".join(word.group()[i] for i in kept))
        out_origins.extend(origins[word.start() + i] for i in kept)
        cursor = word.end()
    out_text.append(text[cursor:])
    out_origins.extend(origins[cursor:])
    return "".join(out_text), out_origins


def normalize(text: str) -> Normalized:
    """Return the canonical form of ``text`` with an offset map."""
    chars, origins = _fold_characters(text)
    spaced, origins = _rewrite("".join(chars), origins, _SPACED_LETTERS, _join_spaced)
    chars, origins = _collapse_whitespace(list(spaced), origins)
    folded = "".join(chars)
    folded, origins = _rewrite(folded, origins, _SPACED_DASHES, _join_dashes)
    folded, origins = _shorten_runs(folded, origins)
    breaks = frozenset(index for index, char in enumerate(folded) if char == "\n")
    return Normalized(original=text, text=folded.replace("\n", " "), origins=tuple(origins), line_breaks=breaks)
