"""The evidence ledger: an append-only, hash-chained JSON Lines record of risk judgments and work steps.

This module is the reference implementation of ``hieroglyphics/ledger/SPEC.md`` (format ``pharaohs.ledger/v1``).
``verify`` must agree with the browser verifier (``hieroglyphics/ledger/verify.js``) on every test vector: same
validity, same error code, same line. The ledger is tamper-evident, not tamper-proof: anyone who can write the file
can rebuild the whole chain, which only an anchor recorded elsewhere (``seal``) exposes.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .jcs import CanonicalizationError, canonicalize, loads_strict
from .scan import redact_text

FORMAT = "pharaohs.ledger/v1"
ANCHOR_FORMAT = "pharaohs.ledger-anchor/v1"
GENESIS = "0" * 64
MAX_SAFE = 2**53 - 1

ACTIONS = ("assess", "plan", "authorize", "execute", "verify", "approve", "release", "note")
RISKS = ("low", "medium", "high", "critical")
ACTOR_KINDS = ("human", "agent", "tool")
DECISIONS = {
    "assess": ("allow", "ask", "deny"),
    "note": ("record",),
    "plan": ("record",),
    "execute": ("record",),
    "verify": ("record",),
    "authorize": ("allow", "deny"),
    "approve": ("allow", "deny"),
    "release": ("allow", "deny"),
}
# A step needs the state before it; an "allow" or "record" decision moves the task to the step's state.
REQUIRES = {
    "plan": None,
    "authorize": "planned",
    "execute": "authorized",
    "verify": "executed",
    "approve": "verified",
    "release": "approved",
}
BECOMES = {
    "plan": "planned",
    "authorize": "authorized",
    "execute": "executed",
    "verify": "verified",
    "approve": "approved",
    "release": "released",
}
HUMAN_ONLY = frozenset({"authorize", "approve", "release"})
FIELDS = (
    "format",
    "seq",
    "time",
    "task",
    "actor",
    "action",
    "risk",
    "decision",
    "declaration_ids",
    "evidence",
    "tree",
    "prev_hash",
    "hash",
)
EVIDENCE_FIELDS = frozenset({"command", "exit", "files", "note"})
CODES = ("parse", "schema", "seq", "link", "hash", "transition", "actor", "anchor")

_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?Z")  # ASCII digits only
_ANCHOR = re.compile(r"([0-9]+):([0-9a-f]{64})")
MAX_DEPTH = 64  # arrays and objects nested deeper than this are a parse problem (SPEC section 2)
BOM = "\ufeff"
_HEX64 = re.compile(r"[0-9a-f]{64}")
_TREE = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_DECLARATION = re.compile(r"D[0-9]{2}")


class LedgerError(ValueError):
    """An entry could not be appended."""


@dataclass(frozen=True)
class Problem:
    code: str
    line: int | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "line": self.line, "message": self.message}


@dataclass
class Verification:
    entries: list[dict[str, Any]] = field(default_factory=list)
    error: Problem | None = None

    @property
    def valid(self) -> bool:
        return self.error is None

    @property
    def head(self) -> dict[str, Any] | None:
        if not self.entries:
            return None
        return {"seq": self.entries[-1]["seq"], "hash": self.entries[-1]["hash"]}

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "count": len(self.entries),
            "head": self.head,
            "error": self.error.to_dict() if self.error else None,
        }


def entry_hash(entry: dict[str, Any]) -> str:
    """SHA-256 over the RFC 8785 form of the entry without its ``hash`` member, as lowercase hex."""
    body = {key: value for key, value in entry.items() if key != "hash"}
    return hashlib.sha256(canonicalize(body)).hexdigest()


# ---------------------------------------------------------------------------------------------------- entry checks


def _is_int(value: Any) -> bool:
    """An integer as a JSON number: ``1`` and ``1.0`` are one value, as in JavaScript."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return -MAX_SAFE <= value <= MAX_SAFE
    return isinstance(value, float) and value.is_integer() and -MAX_SAFE <= value <= MAX_SAFE


def _text(value: Any) -> bool:
    return isinstance(value, str) and value != ""


def _exact_keys(value: Any, keys: frozenset[str] | tuple[str, ...]) -> bool:
    return isinstance(value, dict) and set(value) == set(keys)


def _has_lone_surrogate(value: Any) -> bool:
    if isinstance(value, str):
        return any(0xD800 <= ord(char) <= 0xDFFF for char in value)
    if isinstance(value, list):
        return any(_has_lone_surrogate(item) for item in value)
    if isinstance(value, dict):
        return any(_has_lone_surrogate(key) or _has_lone_surrogate(item) for key, item in value.items())
    return False


def _evidence_problem(items: Any) -> str | None:
    if not isinstance(items, list):
        return "evidence must be an array"
    for index, item in enumerate(items):
        where = f"evidence[{index}]"
        if not isinstance(item, dict) or not item or not set(item) <= EVIDENCE_FIELDS:
            return f"{where} must be a non-empty object with only command, exit, files and note"
        if "command" in item and not _text(item["command"]):
            return f"{where}.command must be a non-empty string"
        if "exit" in item and not _is_int(item["exit"]):
            return f"{where}.exit must be an integer"
        if "note" in item and not isinstance(item["note"], str):
            return f"{where}.note must be a string"
        if "files" in item:
            files = item["files"]
            if not isinstance(files, list):
                return f"{where}.files must be an array"
            for touched in files:
                if not (
                    _exact_keys(touched, ("path", "sha256"))
                    and _text(touched["path"])
                    and isinstance(touched["sha256"], str)
                    and _HEX64.fullmatch(touched["sha256"])
                ):
                    return f"{where}.files entries must be {{path, sha256}} with a hex SHA-256"
    return None


def schema_problem(entry: Any) -> str | None:
    """The first way ``entry`` breaks the v1 entry format, or None. Mirrors ``entryProblem`` in verify.js."""
    if not isinstance(entry, dict):
        return "an entry must be a JSON object"
    missing = [key for key in FIELDS if key not in entry]
    if missing:
        return f"missing field {missing[0]}"
    extra = sorted(set(entry) - set(FIELDS))
    if extra:
        return f"unknown field {extra[0]}"
    checks: tuple[tuple[bool, str], ...] = (
        (entry["format"] == FORMAT, f"format must be {FORMAT}"),
        (_is_int(entry["seq"]) and entry["seq"] >= 0, "seq must be a non-negative integer"),
        (isinstance(entry["time"], str) and _TIME.fullmatch(entry["time"]) is not None, "time must be UTC RFC 3339"),
        (_text(entry["task"]), "task must be a non-empty string"),
        (
            _exact_keys(entry["actor"], ("kind", "id"))
            and entry["actor"]["kind"] in ACTOR_KINDS
            and _text(entry["actor"]["id"]),
            "actor must be {kind: human|agent|tool, id}",
        ),
        (entry["action"] in ACTIONS, "unknown action"),
        (entry["risk"] in RISKS, "risk must be low, medium, high or critical"),
    )
    for passed, message in checks:
        if not passed:
            return message
    if entry["decision"] not in DECISIONS[entry["action"]]:
        return f"decision for {entry['action']} must be one of {', '.join(DECISIONS[entry['action']])}"
    ids = entry["declaration_ids"]
    if not (
        isinstance(ids, list)
        and all(isinstance(item, str) and _DECLARATION.fullmatch(item) for item in ids)
        and all(first < second for first, second in itertools.pairwise(ids))
    ):
        return "declaration_ids must be sorted, unique ids like D01"
    evidence = _evidence_problem(entry["evidence"])
    if evidence:
        return evidence
    tree = entry["tree"]
    if not (
        _exact_keys(tree, ("hash", "dirty"))
        and (tree["hash"] is None or (isinstance(tree["hash"], str) and _TREE.fullmatch(tree["hash"])))
        and isinstance(tree["dirty"], bool)
    ):
        return "tree must be {hash: git tree hash or null, dirty: boolean}"
    for key in ("prev_hash", "hash"):
        if not (isinstance(entry[key], str) and _HEX64.fullmatch(entry[key])):
            return f"{key} must be 64 lowercase hex digits"
    return None


# ---------------------------------------------------------------------------------------------------- verification


def _depth(value: Any) -> int:
    """How deeply arrays and objects nest in ``value`` (a scalar is 0), without recursion."""
    deepest, stack = 0, [(value, 1)]
    while stack:
        item, level = stack.pop()
        children = item.values() if isinstance(item, dict) else item if isinstance(item, list) else None
        if children is None:
            continue
        deepest = max(deepest, level)
        if level <= MAX_DEPTH:
            stack.extend((child, level + 1) for child in children)
    return deepest


def _lines(text: str) -> list[str]:
    if text.startswith(BOM):  # one leading byte order mark is ignored (SPEC section 2)
        text = text[1:]
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def parse_anchor(value: Any) -> dict[str, Any]:
    """An anchor is ``{"seq": n, "hash": h}`` (any ``format`` member is ignored) or the string ``n:h``."""
    if isinstance(value, str):
        match = _ANCHOR.fullmatch(value)
        if match is None:
            raise ValueError("an anchor is SEQ:HASH")
        value = {"seq": int(match.group(1)), "hash": match.group(2)}
    if not (isinstance(value, dict) and _is_int(value.get("seq")) and value["seq"] >= 0):
        raise ValueError("an anchor needs a non-negative integer seq")
    if not (isinstance(value.get("hash"), str) and _HEX64.fullmatch(value["hash"])):
        raise ValueError("an anchor needs a 64-digit lowercase hex hash")
    return {"seq": int(value["seq"]), "hash": value["hash"]}


def verify_text(text: str, anchor: dict[str, Any] | None = None) -> Verification:
    """Check every line in order and stop at the first problem. Mirrors ``verifyLedger`` in verify.js."""
    result = Verification()
    states: dict[str, str] = {}
    executors: dict[str, str] = {}
    previous = GENESIS
    for index, line in enumerate(_lines(text)):
        number = index + 1
        try:
            entry = loads_strict(line)
        except (ValueError, CanonicalizationError, RecursionError) as error:
            result.error = Problem("parse", number, f"not a JSON object: {error or type(error).__name__}")
            return result
        if _depth(entry) > MAX_DEPTH:
            result.error = Problem("parse", number, f"nested deeper than {MAX_DEPTH} levels")
            return result
        if _has_lone_surrogate(entry):
            result.error = Problem("parse", number, "a string holds a lone surrogate")
            return result
        problem = schema_problem(entry)
        if problem:
            result.error = Problem("schema", number, problem)
            return result
        if entry["seq"] != index:
            result.error = Problem("seq", number, f"seq is {entry['seq']}, expected {index}")
            return result
        if entry["prev_hash"] != previous:
            result.error = Problem("link", number, "prev_hash does not match the previous entry's hash")
            return result
        if entry["hash"] != entry_hash(entry):
            result.error = Problem("hash", number, "hash does not match the entry")
            return result
        step = _step_problem(entry, states, executors)
        if step:
            result.error = Problem(step[0], number, step[1])
            return result
        previous = entry["hash"]
        result.entries.append(entry)
    if anchor is not None:
        if anchor["seq"] >= len(result.entries):
            result.error = Problem("anchor", None, f"the anchored entry {anchor['seq']} is missing: truncated")
        elif result.entries[anchor["seq"]]["hash"] != anchor["hash"]:
            result.error = Problem("anchor", anchor["seq"] + 1, "the anchored entry's hash differs: rewritten")
    return result


def _step_problem(entry: dict[str, Any], states: dict[str, str], executors: dict[str, str]) -> tuple[str, str] | None:
    action, task, actor = entry["action"], entry["task"], entry["actor"]
    if action not in REQUIRES:
        return None
    current = states.get(task)
    if current != REQUIRES[action]:
        needed = REQUIRES[action] or "unplanned"
        return "transition", f"{action} needs the task {needed}; it is {current or 'unplanned'}"
    if action in HUMAN_ONLY and actor["kind"] != "human":
        return "actor", f"{action} must be done by a human"
    if action in {"verify", "approve"} and executors.get(task) == actor["id"]:
        return "actor", f"the executor cannot {action} their own work"
    if entry["decision"] in {"allow", "record"}:
        states[task] = BECOMES[action]
        if action == "execute":
            executors[task] = actor["id"]
    return None


def verify(path: Path, anchor: dict[str, Any] | None = None) -> Verification:
    return verify_text(path.read_bytes().decode("utf-8"), anchor)


# ---------------------------------------------------------------------------------------------------- writing


def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", check=False, timeout=30
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def tree_state(root: Path, ledger: Path | None = None) -> dict[str, Any]:
    """The git tree of HEAD and whether the work tree differs from it. Outside git: ``{hash: null, dirty: true}``.

    ``ledger`` and its lock file, when they lie inside the repository, are left out of the dirty check:
    appending to an untracked ledger must not make the tree it records look changed. A committed ledger
    still changes ``HEAD``'s tree (SPEC section 3).
    """
    tree = _git(root, "rev-parse", "HEAD^{tree}")
    top = _git(root, "rev-parse", "--show-toplevel")
    # The whole repository, wherever ``root`` sits in it: the recorded tree covers all of it.
    pathspec = ["--", ":(top)"]
    if ledger is not None and top:
        try:
            relative = ledger.resolve().relative_to(Path(top).resolve())
        except ValueError:
            relative = None
        if relative is not None:
            for name in (relative, relative.with_name(relative.name + ".lock")):
                pathspec.append(f":(top,exclude,literal){name.as_posix()}")
    status = _git(root, "status", "--porcelain", "--untracked-files=normal", *pathspec)
    if not tree or status is None or not _TREE.fullmatch(tree):
        return {"hash": None, "dirty": True}
    return {"hash": tree, "dirty": bool(status)}


def freshness(entry: dict[str, Any], root: Path, ledger: Path | None = None) -> str:
    """CURRENT: recorded against the tree as it is now. STALE: the tree has changed. UNVERIFIED: no clean tree."""
    recorded = entry["tree"]
    if recorded["hash"] is None or recorded["dirty"]:
        return "UNVERIFIED"
    now = tree_state(root, ledger)
    if now["hash"] == recorded["hash"] and not now["dirty"]:
        return "CURRENT"
    return "STALE"


def _redact(value: Any, found: list[str]) -> Any:
    if isinstance(value, str):
        text, findings = redact_text(value)
        found.extend(finding.rule for finding in findings)
        return text
    if isinstance(value, list):
        return [_redact(item, found) for item in value]
    if isinstance(value, dict):
        return {key: _redact(item, found) for key, item in value.items()}
    return value


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_entry(fields: dict[str, Any], previous: dict[str, Any] | None) -> tuple[dict[str, Any], list[str]]:
    """Fill ``format``, ``seq``, ``prev_hash`` and ``hash``, redact secrets from every string, and check the result.

    ``fields`` holds the rest of the entry; missing ``time``, ``declaration_ids`` and ``evidence`` get defaults.
    Returns the entry and the scan rules that redacted something.
    """
    found: list[str] = []
    body = _redact(dict(fields), found)
    body.setdefault("time", now())
    body.setdefault("declaration_ids", [])
    body.setdefault("evidence", [])
    body["declaration_ids"] = sorted(set(body["declaration_ids"]))
    body["format"] = FORMAT
    body["seq"] = 0 if previous is None else previous["seq"] + 1
    body["prev_hash"] = GENESIS if previous is None else previous["hash"]
    body["hash"] = GENESIS
    extra = sorted(set(body) - set(FIELDS))
    if extra:
        raise LedgerError(f"unknown field {extra[0]}")
    entry = {key: body[key] for key in FIELDS if key in body}
    problem = schema_problem(entry)
    if problem:
        raise LedgerError(problem)
    entry["hash"] = entry_hash(entry)
    return entry, found


def append(path: Path, fields: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Verify the ledger, then append one entry. A broken ledger or an illegal step is refused, not written.

    The read, verify and write happen under ``<ledger>.lock``, created exclusively, so two writers cannot both
    append the same ``seq``. A lock left by a crashed writer must be removed by hand; the error names it.
    """
    lock = path.with_name(path.name + ".lock")
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileNotFoundError:
        raise LedgerError(f"the ledger's directory does not exist: {path.parent}") from None
    except FileExistsError:
        raise LedgerError(f"another append holds {lock}; if no writer is running, delete it") from None
    try:
        os.close(descriptor)
        return _append_locked(path, fields)
    finally:
        lock.unlink(missing_ok=True)


def _append_locked(path: Path, fields: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    text = path.read_bytes().decode("utf-8") if path.is_file() else ""
    checked = verify_text(text)
    if not checked.valid:
        assert checked.error is not None
        raise LedgerError(f"the ledger is broken at line {checked.error.line}: {checked.error.message}")
    if text.removeprefix(BOM) and not text.endswith("\n"):
        raise LedgerError("the ledger's last line has no newline; it may be partly written")
    entry, found = build_entry(fields, checked.entries[-1] if checked.entries else None)
    trial = verify_text(text + json.dumps(entry, ensure_ascii=False) + "\n")
    if not trial.valid:
        assert trial.error is not None
        raise LedgerError(trial.error.message)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    return entry, found


def seal(path: Path) -> dict[str, Any]:
    """The anchor for the ledger's head, to record outside the file (an approval event, a commit, a ticket)."""
    checked = verify(path) if path.is_file() else Verification()
    if not checked.valid or checked.head is None:
        raise LedgerError("only a valid, non-empty ledger can be sealed")
    return {"format": ANCHOR_FORMAT, **checked.head}
