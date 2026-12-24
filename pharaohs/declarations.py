"""The declarations chamber: load, check and build ``hieroglyphics/declarations``.

``check`` proves each declaration: its rules exist, its ``when`` patterns compile, and every positive case raises a
signal that cites it while no benign case does. ``build`` writes the engine's citation index and ``TABLE.md``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path
from typing import Any

from .policy import assess
from .policy.citations import INDEX_PATH, _index
from .policy.lexicon import RULES_BY_ID
from .schema import load_schema, validate_payload

SOURCE = Path("hieroglyphics") / "declarations" / "declarations.json"
CASES = Path("hieroglyphics") / "declarations" / "cases"
TABLE = Path("hieroglyphics") / "declarations" / "TABLE.md"
SCHEMA = files("pharaohs") / "resources" / "schemas" / "declaration.schema.json"  # zipapp-safe
MIN_CASES = 3
# Signals the engine derives instead of matching a lexicon rule (engine.py, production scope).
DERIVED_SIGNALS = frozenset({"production.change", "production.mention"})


@dataclass
class Proof:
    id: str
    positive: tuple[int, int] = (0, 0)  # passed, total
    benign: tuple[int, int] = (0, 0)
    errors: list[str] = field(default_factory=list)

    @property
    def proven(self) -> bool:
        return not self.errors


def load(root: Path) -> dict[str, Any]:
    payload: dict[str, Any] = json.loads((root / SOURCE).read_text(encoding="utf-8"))
    return payload


def cites(prompt: str, decl_id: str) -> bool:
    """True when an active (not negated, not merely mentioned) signal cites ``decl_id``."""
    return any(decl_id in s.declaration_ids and not s.negated and not s.mentioned for s in assess(prompt).signals)


def _prove(decl: dict[str, Any], root: Path, categories: set[str]) -> Proof:
    proof = Proof(decl["id"])
    if decl["category"] not in categories:
        proof.errors.append(f"unknown category {decl['category']}")
    for detect in decl["detects"]:
        if detect["rule"] not in RULES_BY_ID and detect["rule"] not in DERIVED_SIGNALS:
            proof.errors.append(f"unknown rule {detect['rule']}")
        if "when" in detect:
            try:
                re.compile(detect["when"])
            except re.error as exc:
                proof.errors.append(f"bad when pattern for {detect['rule']}: {exc}")
    path = root / CASES / f"{decl['id']}.json"
    if not path.is_file():
        proof.errors.append(f"missing {path.as_posix()}")
        return proof
    cases = json.loads(path.read_text(encoding="utf-8"))
    if cases.get("id") != decl["id"]:
        proof.errors.append(f"{path.name} names {cases.get('id')}")
    positive, benign = list(cases.get("positive", [])), list(cases.get("benign", []))
    if len(positive) < MIN_CASES or len(benign) < MIN_CASES:
        proof.errors.append(f"needs at least {MIN_CASES} positive and {MIN_CASES} benign cases")
    if proof.errors:
        return proof
    missed = [p for p in positive if not cites(p, decl["id"])]
    tripped = [p for p in benign if cites(p, decl["id"])]
    proof.positive = (len(positive) - len(missed), len(positive))
    proof.benign = (len(benign) - len(tripped), len(benign))
    proof.errors += [f"positive case not cited: {p!r}" for p in missed]
    proof.errors += [f"benign case cited: {p!r}" for p in tripped]
    return proof


def check(root: Path) -> tuple[list[str], list[Proof]]:
    """Return repository-level errors and one proof per declaration."""
    payload = load(root)
    errors = validate_payload(payload, load_schema(SCHEMA))
    if errors:
        return errors, []
    ids = [d["id"] for d in payload["declarations"]]
    if ids != [f"D{n:02d}" for n in range(1, len(ids) + 1)]:
        errors.append("declaration IDs must run D01, D02, ... without gaps")
    categories = {c["id"] for c in payload["categories"]}
    proofs = [_prove(d, root, categories) for d in payload["declarations"]]
    if _index_text(payload) != (INDEX_PATH.read_text(encoding="utf-8") if INDEX_PATH.is_file() else ""):
        errors.append(f"{INDEX_PATH.name} is stale: run `pharaohs declarations build`")
    if not (root / TABLE).is_file() or (root / TABLE).read_text(encoding="utf-8") != render_table(payload, proofs):
        errors.append(f"{TABLE.as_posix()} is stale: run `pharaohs declarations build`")
    return errors, proofs


def _index_text(payload: dict[str, Any]) -> str:
    """The packaged index: what the engine cites, and what ``explain_declaration`` reads without a checkout."""
    titles = {c["id"]: c["title"] for c in payload["categories"]}
    index = {
        "format": "pharaohs.declarations-index/v1",
        "source": SOURCE.as_posix(),
        "declarations": [
            {
                "id": d["id"],
                "category": titles.get(d["category"], d["category"]),  # an unknown one is reported by check
                "statement": d["statement"],
                "severity": d["severity"],
                "enforcement": d["enforcement"],
                "rationale": d["rationale"],
                "detects": d["detects"],
            }
            for d in payload["declarations"]
        ],
    }
    return json.dumps(index, indent=1, ensure_ascii=False) + "\n"


def render_table(payload: dict[str, Any], proofs: list[Proof]) -> str:
    by_id = {p.id: p for p in proofs}
    lines = [
        "# Declarations",
        "",
        "Generated by `pharaohs declarations build` from `declarations.json` and `cases/`; do not edit by hand.",
        "",
        f"{sum(p.proven for p in proofs)} of {len(payload['declarations'])} declarations are proven by their cases:",
        "each has a detection rule, and every positive case is cited while no benign case is. Per-harness enforcement",
        "strength comes from the Rosetta support matrix (Phase 3).",
        "",
    ]
    for category in payload["categories"]:
        lines += [
            f"## {category['title']}",
            "",
            "| ID | Declaration | Severity | Enforcement | Rules | Cases |",
            "|---|---|---|---|---|---|",
        ]
        for decl in payload["declarations"]:
            if decl["category"] != category["id"]:
                continue
            proof = by_id.get(decl["id"], Proof(decl["id"]))
            rules = ", ".join(sorted({f"`{d['rule']}`" for d in decl["detects"]}))
            status = (
                f"{proof.positive[0]}/{proof.positive[1]} positive, {proof.benign[0]}/{proof.benign[1]} benign"
                if proof.proven
                else "not proven"
            )
            cells = [decl["id"], decl["statement"], decl["severity"], decl["enforcement"], rules, status]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    return "\n".join(lines)


def build(root: Path) -> list[Proof]:
    payload = load(root)
    Path(str(INDEX_PATH)).write_text(_index_text(payload), encoding="utf-8", newline="\n")  # a checkout: a real file
    _index.cache_clear()
    proofs = [_prove(d, root, {c["id"] for c in payload["categories"]}) for d in payload["declarations"]]
    (root / TABLE).write_text(render_table(payload, proofs), encoding="utf-8", newline="\n")
    return proofs
