"""Generate ``hieroglyphics/rosetta/matrix.json``, the harness support matrix, from evidence only.

Inputs: ``capabilities.json`` (what official documentation establishes), ``floor.json`` (the 33 harnesses the
reference projects support) and ``reports/rosetta/<harness>/result.json`` (clean-session test results). Labels:

- ``verified``: a result file whose every step passed, model session included. The entry carries the file's path
  and SHA-256, so a hand edit to the matrix or the result fails ``--check``.
- ``documented``: a result file that did not reach ``verified``, or a capability entry whose skills directory and
  rules file both rest on official sources (not on search snippets).
- ``generic``: anything else, always with a reason. Such a harness gets ``AGENTS.md`` and ``.agents/skills``.

Run: ``PYTHONPATH=. python3 tools/generate_matrix.py [--check]``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ROSETTA = ROOT / "hieroglyphics" / "rosetta"
RESULTS = ROOT / "reports" / "rosetta"
OUT = ROSETTA / "matrix.json"
INSTALL_FACTS = ("skills_dir", "rules_file")


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _result(harness: str) -> tuple[dict[str, Any], dict[str, str]] | None:
    path = RESULTS / harness / "result.json"
    if not path.is_file():
        return None
    raw = path.read_bytes()
    return json.loads(raw), {"result": path.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(raw).hexdigest()}


def _entry(harness: dict[str, Any]) -> dict[str, Any]:
    found = _result(harness["id"])
    if found is not None:
        result, evidence = found
        steps = result.get("steps", [])
        passed = bool(steps) and all(step.get("status") == "passed" for step in steps)
        if passed and result.get("label") == "verified":
            return {"label": "verified", "reason": "every clean-session step passed", "evidence": evidence}
        open_steps = [f"{s['step']} {s['status']}" for s in steps if s.get("status") != "passed"]
        return {
            "label": "documented",
            "reason": "clean-session test without a passing model session: " + ", ".join(open_steps),
            "evidence": evidence,
        }
    capabilities = harness["capabilities"]
    unverified = set(harness.get("unverified", []))
    missing = [fact for fact in INSTALL_FACTS if capabilities.get(fact) is None]
    snippet = [fact for fact in INSTALL_FACTS if fact in unverified]
    if harness["id"] == "generic":
        return {"label": "generic", "reason": "the portable fallback: AGENTS.md and .agents/skills", "evidence": {}}
    if missing or snippet:
        why = []
        if missing:
            why.append("not established: " + ", ".join(missing))
        if snippet:
            why.append("from search snippets only: " + ", ".join(snippet))
        return {"label": "generic", "reason": "; ".join(why), "evidence": {"sources": harness.get("sources", [])}}
    return {
        "label": "documented",
        "reason": "official documentation gives the skills directory and rules file; no clean-session test yet",
        "evidence": {"sources": harness.get("sources", [])},
    }


def build() -> str:
    capabilities = _read(ROSETTA / "capabilities.json")
    floor = _read(ROSETTA / "floor.json")["floor"]
    by_id = {h["id"]: h for h in capabilities["harnesses"]}
    harnesses = []
    for harness in capabilities["harnesses"]:
        entry = {"id": harness["id"], "name": harness["name"], **_entry(harness)}
        entry["capabilities"] = harness["capabilities"]
        harnesses.append(entry)
    labels = {entry["id"]: entry["label"] for entry in harnesses}
    floor_rows = []
    for item in floor:
        target = item["harness"]
        if target is not None and target not in by_id:
            raise SystemExit(f"floor.json names unknown harness {target!r}")
        if target is None:
            floor_rows.append(
                {"name": item["name"], "harness": "generic", "label": "generic", "reason": item["reason"]}
            )
        else:
            floor_rows.append({"name": item["name"], "harness": target, "label": labels[target]})
    counts = {
        label: sum(1 for e in harnesses if e["label"] == label) for label in ("verified", "documented", "generic")
    }
    floor_counts = {label: sum(1 for r in floor_rows if r["label"] == label) for label in counts}
    data = {
        "format": "pharaohs.harness-matrix/v1",
        "source": "tools/generate_matrix.py",
        "counts": {"harnesses": counts, "floor": floor_counts},
        "harnesses": harnesses,
        "floor": floor_rows,
    }
    return json.dumps(data, indent=1) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if matrix.json is stale instead of writing it")
    args = parser.parse_args(argv)
    text = build()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print(
                "hieroglyphics/rosetta/matrix.json is stale or edited by hand; run tools/generate_matrix.py",
                file=sys.stderr,
            )
            return 1
        print("harness matrix is fresh")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    counts = json.loads(text)["counts"]
    print(f"harnesses {counts['harnesses']}; floor {counts['floor']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
