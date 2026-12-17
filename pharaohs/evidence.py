"""Structured evidence records for trustworthy agent work.

The ledger is deliberately dependency-free and serializes to stable JSON so it
can be checked into review artifacts or consumed by automation.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

Outcome = Literal["pass", "fail", "not-run", "unknown"]
VALID_OUTCOMES = {"pass", "fail", "not-run", "unknown"}


# Unicode's Default_Ignorable_Code_Point ranges (DerivedCoreProperties.txt) outside the categories that are
# dropped whole below, plus glyphs that render blank. None of them is visible in a name.
_INVISIBLE_RANGES = (
    (0x034F, 0x034F),  # combining grapheme joiner
    (0x115F, 0x1160),  # Hangul choseong and jungseong fillers
    (0x17B4, 0x17B5),  # Khmer inherent vowels
    (0x180B, 0x180F),  # Mongolian free variation selectors
    (0x2800, 0x2800),  # braille pattern blank
    (0x3164, 0x3164),  # Hangul filler
    (0xFE00, 0xFE0F),  # variation selectors
    (0xFFA0, 0xFFA0),  # halfwidth Hangul filler
    (0x1D159, 0x1D159),  # musical symbol null notehead
    (0xE0000, 0xE0FFF),  # tags and variation selectors supplement
)
# Control, format, unassigned, private-use and surrogate code points: none of them is a visible, agreed character.
# (Control characters that are whitespace, such as a tab, still separate words.)
_INVISIBLE_CATEGORIES = frozenset({"Cc", "Cf", "Cn", "Co", "Cs"})
# Characters outside the dash category that look like "-": minus sign, hyphen bullet, modifier letter minus sign,
# heavy minus sign.
_DASHES = frozenset({"\u2212", "\u2043", "\u02d7", "\u2796"})
_MARKS = frozenset({"Mn", "Me", "Mc"})


# Whitespace that a name can show: a space, a tab or a line break. Other whitespace controls and the line and
# paragraph separators render as nothing in most places, so they are invisible.
_SHOWN_SPACE = frozenset(" \t\n\r")


def _invisible(char: str) -> bool:
    if char in _SHOWN_SPACE or (char.isspace() and unicodedata.category(char) == "Zs"):
        return False
    if char.isspace() and unicodedata.category(char) in {"Cc", "Zl", "Zp"}:
        return True
    if unicodedata.category(char) in _INVISIBLE_CATEGORIES:
        return True
    point = ord(char)
    return any(low <= point <= high for low, high in _INVISIBLE_RANGES)


def identity(name: str | None) -> str:
    """A person or agent name, normalized for comparison. Empty means no identity.

    Invisible characters are dropped first, so they cannot block composition ("jose" + zero-width joiner + an
    accent is "josé"). Then NFKC folds look-alike forms, case is folded (and NFKC applied again, as case folding
    can undo it), every dash becomes "-", every decimal digit becomes its ASCII digit, a combining mark at the
    start or left on an ASCII character is dropped (an overlay cannot make "agent-1" a second name) and runs of
    whitespace become one space. Control characters are invisible, except whitespace ones, which separate words
    like a space. A name with no letter or digit left is no name.

    Look-alike letters from other scripts (Cyrillic U+0430 for Latin "a") still make a different name: names are
    labels, not authenticated identities (see docs/governance/governance.md).
    """
    visible = "".join(char for char in (name or "") if not _invisible(char))
    folded = unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", visible).casefold())
    kept: list[str] = []
    for char in folded:
        category = unicodedata.category(char)
        if category == "Pd" or char in _DASHES:
            kept.append("-")
        elif category == "Nd":
            kept.append(str(unicodedata.decimal(char)))  # a digit has one value in every script
        elif category in _MARKS and (not kept or kept[-1].isascii()):
            continue  # a mark with nothing to sit on, or on an ASCII character, changes no name
        else:
            kept.append(char)
    normalized = " ".join("".join(kept).split())
    if not any(unicodedata.category(char)[0] in "LN" for char in normalized):
        return ""
    return normalized


# Latin letters that look like another Latin letter: script mixing is not needed to fake a name with them. Letters
# with a stroke or a bar have no decomposition, and small capitals are not folded by case folding.
_LATIN_LOOKALIKES = str.maketrans(
    {
        "\u0261": "g",
        "\u0251": "a",
        "\u0131": "i",
        "\u0269": "i",
        "\u0283": "s",
        "\u0237": "j",
        "\u0275": "o",
        "\u0142": "l",
        "\u00f8": "o",
        "\u0111": "d",
        "\u0127": "h",
        "\u0167": "t",
        "\u0180": "b",
        "\u0268": "i",
        "\u01b6": "z",
        "\u024d": "r",
        "\u0249": "j",
        "\u0247": "e",
        "\u00f0": "d",
        "\u0185": "b",
        "\u1d00": "a",
        "\u0299": "b",
        "\u1d04": "c",
        "\u1d05": "d",
        "\u1d07": "e",
        "\ua730": "f",
        "\u0262": "g",
        "\u029c": "h",
        "\u026a": "i",
        "\u1d0a": "j",
        "\u1d0b": "k",
        "\u029f": "l",
        "\u1d0d": "m",
        "\u0274": "n",
        "\u1d0f": "o",
        "\u1d18": "p",
        "\u0280": "r",
        "\ua731": "s",
        "\u1d1b": "t",
        "\u1d1c": "u",
        "\u1d20": "v",
        "\u1d21": "w",
        "\u028f": "y",
        "\u1d22": "z",
    }
)
_DIGIT_RUN = re.compile(r"[0-9]+")


def _generic_mark(char: str) -> bool:
    """A mark from the blocks shared by every script (accents, tonos, diaeresis), not a script's own vowel sign."""
    point = ord(char)
    return (
        0x0300 <= point <= 0x036F
        or 0x1AB0 <= point <= 0x1AFF
        or 0x1DC0 <= point <= 0x1DFF
        or 0x20D0 <= point <= 0x20FF
        or 0xFE20 <= point <= 0xFE2F
    )


def same_person(first: str | None, second: str | None) -> bool:
    """Whether two names may be one person, for the checks that need two different people.

    Fails closed: names are compared after ``identity`` with separators and punctuation removed, so "agent-1",
    "agent 1", "agent_1" and "agent.1" are one person. Accents and other marks shared by every script are dropped
    ("agént-1" is "agent-1", Greek "Αλίκη" is "ΑΛΙΚΗ", Russian "Пётр" is "Петр"), Latin letters with a stroke and
    small capitals fold to the plain letter, and leading zeros of a number do not count ("agent-01" is "agent-1").
    A script's own vowel signs are kept, as they tell names apart (Hindi "कमल" and "कमला" are two names). Distinct
    names that differ only by an accent ("Peña" and "Pena") are treated as one person. Two blank names are no person.
    """
    a, b = (_comparable(name) for name in (first, second))
    return bool(a) and a == b


def _comparable(name: str | None) -> str:
    numbered = _DIGIT_RUN.sub(lambda run: run.group().lstrip("0") or "0", identity(name))
    kept: list[str] = []
    for char in unicodedata.normalize("NFD", numbered.translate(_LATIN_LOOKALIKES)):
        group = unicodedata.category(char)[0]
        if group == "M":
            if kept and not kept[-1].isascii() and not _generic_mark(char):
                kept.append(char)  # a script's own vowel sign is part of the name
        elif group in "LN":
            kept.append(char)
    return unicodedata.normalize("NFC", "".join(kept)).translate(_LATIN_LOOKALIKES)


@dataclass(frozen=True)
class EvidenceItem:
    """One observable claim or verification action."""

    kind: str
    description: str
    outcome: Outcome = "unknown"
    command: str | None = None
    artifact: str | None = None
    notes: str | None = None


_ITEM_FIELDS = frozenset({"kind", "description", "outcome", "command", "artifact", "notes"})
_LEDGER_FIELDS = frozenset(
    {
        "change_summary",
        "rationale",
        "approved_by",
        "items",
        "uncertainties",
        "independently_verified",
        "verifier",
        "created_at",
    }
)


def _check_fields(payload: dict[str, Any], allowed: frozenset[str], *, required: set[str], what: str) -> None:
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValueError(f"unknown {what} field: {', '.join(unknown)}")
    missing = sorted(required - set(payload))
    if missing:
        raise ValueError(f"missing {what} field: {', '.join(missing)}")


def _item_from_dict(payload: dict[str, Any]) -> EvidenceItem:
    _check_fields(payload, _ITEM_FIELDS, required={"kind", "description"}, what="evidence item")
    for name in ("kind", "description"):
        if not isinstance(payload[name], str) or not payload[name].strip():
            raise ValueError(f"evidence item {name} must be a non-empty string")
    for name in ("command", "artifact", "notes"):
        if payload.get(name) is not None and not isinstance(payload[name], str):
            raise ValueError(f"evidence item {name} must be a string or null")
    outcome = payload.get("outcome", "unknown")
    if not isinstance(outcome, str) or outcome not in VALID_OUTCOMES:
        raise ValueError(f"evidence outcome must be one of {sorted(VALID_OUTCOMES)}")
    return EvidenceItem(**payload)


@dataclass
class EvidenceLedger:
    """A reviewable record of what changed and how completion was verified."""

    change_summary: str
    rationale: str
    approved_by: str | None = None
    items: list[EvidenceItem] = field(default_factory=list)
    uncertainties: list[str] = field(default_factory=list)
    independently_verified: bool = False
    verifier: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def add(
        self,
        kind: str,
        description: str,
        *,
        outcome: Outcome = "unknown",
        command: str | None = None,
        artifact: str | None = None,
        notes: str | None = None,
    ) -> EvidenceItem:
        """Append one observable evidence item and return it."""
        item = EvidenceItem(
            kind=kind.strip(),
            description=description.strip(),
            outcome=outcome,
            command=command.strip() if command else None,
            artifact=artifact.strip() if artifact else None,
            notes=notes.strip() if notes else None,
        )
        if not item.kind or not item.description:
            raise ValueError("evidence kind and description must be non-empty")
        if item.outcome not in VALID_OUTCOMES:
            raise ValueError(f"evidence outcome must be one of {sorted(VALID_OUTCOMES)}")
        self.items.append(item)
        return item

    def add_uncertainty(self, statement: str) -> None:
        """Record an unresolved limitation instead of silently inferring success."""
        statement = statement.strip()
        if not statement:
            raise ValueError("uncertainty must be non-empty")
        self.uncertainties.append(statement)

    def validate(self, *, require_approval: bool = False) -> list[str]:
        """Return actionable completeness findings without hiding uncertainty."""
        findings: list[str] = []
        if not self.change_summary.strip():
            findings.append("change_summary is required")
        if not self.rationale.strip():
            findings.append("rationale is required")
        if not self.items:
            findings.append("at least one evidence item is required")
        if not any(item.kind in {"test", "verification", "build", "security", "runtime"} for item in self.items):
            findings.append("at least one test or verification item is required")
        non_passing = [item for item in self.items if item.outcome != "pass"]
        if non_passing:
            findings.append("all evidence items must pass before work can be verified or released")
        if any(item.outcome == "fail" for item in self.items) and not self.uncertainties:
            findings.append("failed evidence requires an uncertainty or remediation note")
        if require_approval and not identity(self.approved_by):
            findings.append("explicit approval is required for this risk level")
        if self.independently_verified and not identity(self.verifier):
            findings.append("verifier is required when independently_verified is true")
        return findings

    @property
    def passed(self) -> bool:
        """Whether the ledger is complete and contains no failed checks."""
        return not self.validate() and not any(item.outcome == "fail" for item in self.items)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["items"] = [asdict(item) for item in self.items]
        return payload

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True) + "\n"

    def save(self, path: str | Path) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(self.to_json(), encoding="utf-8", newline="\n")
        return output

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> EvidenceLedger:
        """Build a ledger from parsed JSON, rejecting wrong types instead of coercing them.

        A loose loader would let ``"independently_verified": "false"`` count as true, so every field is
        checked against its declared type and unknown or missing fields are errors.
        """
        _check_fields(payload, _LEDGER_FIELDS, required={"change_summary", "rationale"}, what="evidence ledger")
        raw_items = payload.get("items", [])
        if not isinstance(raw_items, list) or not all(isinstance(item, dict) for item in raw_items):
            raise ValueError("evidence items must be a list of objects")
        items = [_item_from_dict(item) for item in raw_items]
        for name in ("change_summary", "rationale", "created_at"):
            if name in payload and not isinstance(payload[name], str):
                raise ValueError(f"{name} must be a string")
        for name in ("approved_by", "verifier"):
            if payload.get(name) is not None and not isinstance(payload[name], str):
                raise ValueError(f"{name} must be a string or null")
        if not isinstance(payload.get("independently_verified", False), bool):
            raise ValueError("independently_verified must be a boolean")
        uncertainties = payload.get("uncertainties", [])
        if not isinstance(uncertainties, list) or not all(isinstance(entry, str) for entry in uncertainties):
            raise ValueError("uncertainties must be a list of strings")
        values = {key: value for key, value in payload.items() if key != "items"}
        return cls(items=items, **values)

    @classmethod
    def load(cls, path: str | Path) -> EvidenceLedger:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("evidence ledger must contain a JSON object")
        return cls.from_dict(payload)
