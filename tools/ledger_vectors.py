"""Generate the ledger test vectors in ``hieroglyphics/ledger/vectors/``.

Each vector is a ledger file plus an expectation written here by hand (valid, or the first error's code and line).
The Python verifier and the browser verifier must both meet every expectation; ``tests/test_ledger.py`` checks the
first, ``hieroglyphics/ledger/run-vectors.mjs`` the second, and a freshness test regenerates this directory.

Run: ``PYTHONPATH=. python3 tools/ledger_vectors.py [--check]``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pharaohs.ledger import build_entry, entry_hash  # noqa: E402

OUT = ROOT / "hieroglyphics" / "ledger" / "vectors"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
FILE_HASH = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
CLAUDE = {"kind": "agent", "id": "claude"}
ANA = {"kind": "human", "id": "ana"}
CI = {"kind": "tool", "id": "ci"}


def step(action: str, actor: dict[str, str], decision: str, task: str = "T-1", **extra: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "time": "2026-12-17T10:00:00Z",
        "task": task,
        "actor": actor,
        "action": action,
        "risk": "high",
        "decision": decision,
        "tree": {"hash": EMPTY_TREE, "dirty": False},
    }
    fields.update(extra)
    return fields


LIFECYCLE = [
    step("assess", CLAUDE, "ask", declaration_ids=["D19"], evidence=[{"note": "assessed by pharaohs"}]),
    step("plan", CLAUDE, "record"),
    step("authorize", ANA, "allow"),
    step(
        "execute",
        CLAUDE,
        "record",
        evidence=[{"command": "pytest -q", "exit": 0, "files": [{"path": "src/app.py", "sha256": FILE_HASH}]}],
    ),
    step("verify", CI, "record", evidence=[{"command": "make check", "exit": 0}]),
    step("approve", ANA, "allow"),
    step("release", ANA, "allow", risk="critical", declaration_ids=["D19", "D20"]),
    step("note", CLAUDE, "record", evidence=[{"note": 'caf\u00e9 \u2713 \u2014 \u6f22\u5b57 \U0001f600 "q" \\ \t\n'}]),
]


def chain(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for fields in steps:
        entry, _ = build_entry(fields, entries[-1] if entries else None)
        entries.append(entry)
    return entries


def line(entry: dict[str, Any]) -> str:
    return json.dumps(entry, ensure_ascii=False)


def text(lines: list[str], ending: str = "\n") -> str:
    return "".join(item + ending for item in lines)


def rehash(entry: dict[str, Any]) -> dict[str, Any]:
    return {**entry, "hash": entry_hash(entry)}


def anchor(entries: list[dict[str, Any]]) -> dict[str, Any]:
    return {"seq": entries[-1]["seq"], "hash": entries[-1]["hash"]}


def expect(valid: bool, code: str | None = None, line_number: int | None = None) -> dict[str, Any]:
    return {"valid": valid, "code": code, "line": line_number}


def vectors() -> list[tuple[str, str, str, dict[str, Any] | None, dict[str, Any]]]:
    """(name, what it shows, file text, anchor, expectation)."""
    base = chain(LIFECYCLE)
    lines = [line(entry) for entry in base]
    head = anchor(base)
    out: list[tuple[str, str, str, dict[str, Any] | None, dict[str, Any]]] = []

    def add(name: str, about: str, body: str, expected: dict[str, Any], anchored: dict[str, Any] | None = None) -> None:
        out.append((name, about, body, anchored, expected))

    add(
        "valid",
        "A full lifecycle: assess, plan, authorize, execute, verify, approve, release, note.",
        text(lines),
        expect(True),
        head,
    )
    add("valid-crlf", "The same ledger with Windows line endings.", text(lines, "\r\n"), expect(True), head)
    add("empty", "No entries.", "", expect(True))

    edited = dict(base[2], actor={"kind": "human", "id": "eve"})
    add(
        "edited",
        "Line 3 names another approver; its hash was not recomputed.",
        text([*lines[:2], line(edited), *lines[3:]]),
        expect(False, "hash", 3),
    )

    rehashed = rehash(dict(base[3], evidence=[{"command": "pytest -q", "exit": 1}]))
    add(
        "edited-rehashed",
        "Line 4's exit status changed and its hash was recomputed; line 5 still links the old one.",
        text([*lines[:3], line(rehashed), *lines[4:]]),
        expect(False, "link", 5),
    )

    add(
        "reordered",
        "Lines 4 and 5 swapped.",
        text([*lines[:3], lines[4], lines[3], *lines[5:]]),
        expect(False, "seq", 4),
    )
    swapped = [dict(base[4], seq=3), dict(base[3], seq=4)]
    add(
        "reordered-renumbered",
        "Lines 4 and 5 swapped and renumbered.",
        text([*lines[:3], *(line(item) for item in swapped), *lines[5:]]),
        expect(False, "link", 4),
    )

    add(
        "truncated",
        "The last two lines removed; the anchor names the original head.",
        text(lines[:-2]),
        expect(False, "anchor", None),
        head,
    )
    add(
        "truncated-unanchored",
        "The last two lines removed and no anchor given: a hash chain alone cannot see this.",
        text(lines[:-2]),
        expect(True),
    )

    inserted, _ = build_entry(step("note", CLAUDE, "record"), base[2])
    add(
        "inserted",
        "A well-formed entry inserted after line 3.",
        text([*lines[:3], line(inserted), *lines[3:]]),
        expect(False, "seq", 5),
    )
    rebuilt = chain([*LIFECYCLE[:3], step("note", CLAUDE, "record"), *LIFECYCLE[3:]])
    add(
        "rechained",
        "An entry inserted and every later hash recomputed; only the anchor exposes it.",
        text([line(entry) for entry in rebuilt]),
        expect(False, "anchor", 8),
        head,
    )
    add("deleted", "Line 4 removed.", text([*lines[:3], *lines[4:]]), expect(False, "seq", 4))

    broken = rehash(dict(base[4], prev_hash="f" * 64))
    add(
        "broken-link",
        "Line 5 points at a previous hash that does not exist.",
        text([*lines[:4], line(broken), *lines[5:]]),
        expect(False, "link", 5),
    )

    add("not-json", "Line 2 is not JSON.", text([lines[0], "{not json", *lines[2:]]), expect(False, "parse", 2))
    add(
        "duplicate-key",
        "Line 2 has two risk members.",
        text([lines[0], lines[1].replace('"risk": "high"', '"risk": "low", "risk": "high"'), *lines[2:]]),
        expect(False, "parse", 2),
    )
    add(
        "lone-surrogate",
        "Line 8 holds an unpaired UTF-16 surrogate.",
        text([*lines[:7], lines[7].replace('"note": "', '"note": "\\ud800', 1)]),
        expect(False, "parse", 8),
    )
    add("blank-line", "An empty line between entries.", text([*lines[:2], "", *lines[2:]]), expect(False, "parse", 3))
    add("not-an-object", "Line 1 is a JSON array.", text(["[1, 2]", *lines[1:]]), expect(False, "schema", 1))

    extra = rehash(dict(base[1], comment="added later"))
    add(
        "extra-field",
        "Line 2 has a member the format does not define.",
        text([lines[0], line(extra), *lines[2:]]),
        expect(False, "schema", 2),
    )
    short_id = rehash(dict(base[0], declaration_ids=["D1"]))
    add(
        "bad-declaration-id",
        "Line 1 cites D1 instead of D01.",
        text([line(short_id), *lines[1:]]),
        expect(False, "schema", 1),
    )
    unsorted = rehash(dict(base[0], declaration_ids=["D19", "D02"]))
    add(
        "unsorted-declarations",
        "Line 1's declaration ids are out of order.",
        text([line(unsorted), *lines[1:]]),
        expect(False, "schema", 1),
    )
    big = rehash(dict(base[3], evidence=[{"command": "pytest -q", "exit": 2**53 + 2}]))
    add(
        "unsafe-integer",
        "Line 4's exit status is beyond 2^53.",
        text([*lines[:3], line(big), *lines[4:]]),
        expect(False, "schema", 4),
    )
    bad_time = rehash(dict(base[0], time="2026-12-17 10:00:00"))
    add(
        "bad-time", "Line 1's time is not UTC RFC 3339.", text([line(bad_time), *lines[1:]]), expect(False, "schema", 1)
    )
    bad_decision = rehash(dict(base[3], decision="allow"))
    add(
        "bad-decision",
        "An execute step that claims to allow.",
        text([*lines[:3], line(bad_decision), *lines[4:]]),
        expect(False, "schema", 4),
    )
    add(
        "integral-float",
        "Line 2 writes seq as 1.0, which is the number 1 in JSON.",
        text([lines[0], lines[1].replace('"seq": 1,', '"seq": 1.0,'), *lines[2:]]),
        expect(True),
        head,
    )

    add(
        "bom",
        "The valid ledger with one leading byte order mark, which readers ignore.",
        "\ufeff" + text(lines),
        expect(True),
        head,
    )
    add(
        "two-boms",
        "Two leading byte order marks: readers ignore only the first, so line 1 starts with U+FEFF.",
        "\ufeff\ufeff" + text(lines),
        expect(False, "parse", 1),
    )
    arabic = rehash(dict(base[0], time="\u0662\u0660\u0662\u0666-01-01T00:00:00Z"))
    add(
        "non-ascii-digits",
        "Line 1's time uses Arabic-Indic digits; only ASCII digits are allowed.",
        text([line(arabic), *lines[1:]]),
        expect(False, "schema", 1),
    )
    deep = '{"task": ' + "[" * 65 + "]" * 65 + "}"
    add(
        "too-deep",
        "Line 1 nests 66 levels; more than 64 is a parse problem.",
        text([deep, *lines[1:]]),
        expect(False, "parse", 1),
    )
    add(
        "huge-integer",
        "Line 1's seq has 5,000 digits: outside the double range, so not an integer.",
        text([lines[0].replace('"seq": 0,', '"seq": ' + "9" * 5000 + ",", 1), *lines[1:]]),
        expect(False, "schema", 1),
    )

    skipped = chain([LIFECYCLE[0], LIFECYCLE[1], LIFECYCLE[3]])
    add(
        "skipped-authorization",
        "Execute straight after plan.",
        text([line(entry) for entry in skipped]),
        expect(False, "transition", 3),
    )
    agent_approves = chain([*LIFECYCLE[:5], step("approve", CLAUDE, "allow")])
    add(
        "agent-approves",
        "An agent approves.",
        text([line(entry) for entry in agent_approves]),
        expect(False, "actor", 6),
    )
    self_verified = chain([*LIFECYCLE[:4], step("verify", CLAUDE, "record")])
    add(
        "self-verified",
        "The executor verifies its own work.",
        text([line(entry) for entry in self_verified]),
        expect(False, "actor", 5),
    )
    twice = chain([*LIFECYCLE[:7], step("release", ANA, "allow")])
    add(
        "released-twice",
        "A second release of a released task.",
        text([line(entry) for entry in twice]),
        expect(False, "transition", 8),
    )
    denied = chain([LIFECYCLE[0], LIFECYCLE[1], step("authorize", ANA, "deny"), *LIFECYCLE[2:]])
    add(
        "denied-then-allowed",
        "A refused authorization, then a granted one.",
        text([line(e) for e in denied]),
        expect(True),
    )
    denied_then_run = chain([LIFECYCLE[0], LIFECYCLE[1], step("authorize", ANA, "deny"), LIFECYCLE[3]])
    add(
        "run-after-denial",
        "Execution after a refused authorization.",
        text([line(e) for e in denied_then_run]),
        expect(False, "transition", 4),
    )
    two_tasks = chain(
        [
            step("plan", CLAUDE, "record", task="T-2"),
            *LIFECYCLE[:3],
            step("authorize", ANA, "allow", task="T-2"),
            step("execute", CLAUDE, "record", task="T-2"),
            *LIFECYCLE[3:5],
        ]
    )
    add(
        "two-tasks",
        "Two tasks interleaved; each follows its own steps.",
        text([line(e) for e in two_tasks]),
        expect(True),
    )
    return out


def render() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    manifest = []
    for name, about, body, anchored, expected in vectors():
        files[f"{name}.jsonl"] = body.encode("utf-8")
        manifest.append({"name": name, "about": about, "file": f"{name}.jsonl", "anchor": anchored, "expect": expected})
    document = {"format": "pharaohs.ledger-vectors/v1", "vectors": manifest}
    files["manifest.json"] = (json.dumps(document, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the committed vectors differ")
    args = parser.parse_args(argv)
    files = render()
    if args.check:
        on_disk = {path.name: path.read_bytes() for path in OUT.glob("*")} if OUT.is_dir() else {}
        if on_disk != files:
            print("ledger vectors are stale; run: PYTHONPATH=. python3 tools/ledger_vectors.py")
            return 1
        print(f"ledger vectors: {len(files) - 1} fresh")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in OUT.glob("*"):
        if stale.name not in files:
            stale.unlink()
    for name, data in files.items():
        (OUT / name).write_bytes(data)
    print(f"ledger vectors: wrote {len(files) - 1}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
