"""Read-only explanations for assessments, routing candidates and catalog IDs."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any

from .policy import Assessment
from .policy.lexicon import RULES_BY_ID
from .project_policy import builtin_packs, load_policy, resolve_pack
from .skilllib.registry import SkillRecord, record_tier
from .skilllib.router import CONFIDENCE_THRESHOLD, Match, RouteExplanation

RUBRIC = "docs/evaluation/labeling-rubric.md"
DERIVED = {
    "baseline.read": "The requested work is read-only or explanatory.",
    "baseline.read-command": "The command reads local information.",
    "baseline.command": "The task requests a local command.",
    "baseline.step": "The clause supplies a condition for another requested step.",
    "baseline.ambiguous": "The action requires clarification.",
    "baseline.docs": "The task changes documentation or prose.",
    "baseline.change": "The task requests an ordinary engineering change.",
    "baseline.negated": "The task forbids the described action.",
    "baseline.unclear": "The requested action is unclear.",
    "baseline.context": "The clause gives context for another request.",
    "production.read": "The request reads from production.",
    "production.change": "An active change affects production.",
    "production.scope": "The request mentions production scope.",
    "production.mention": "The task involves production scope.",
}


def assessment_trace(result: Assessment) -> dict[str, Any]:
    determining = [s.id for s in result.signals if s.active and s.level == result.risk_level]
    confirmation = []
    if result.requires_confirmation:
        if result.risk_level in ("high", "critical"):
            confirmation.append(f"{result.risk_level} risk requires authorization")
        if result.external_side_effects:
            confirmation.append("external side effects")
        if not result.reversible:
            confirmation.append("irreversible operation")
        if not confirmation:
            confirmation.append(
                "confirmation requested by policy" if not result.ambiguity else "ambiguous intent requires review"
            )
    return {
        "schema_version": 1,
        "assessment": result.to_dict(),
        "determining_signals": determining,
        "confirmation_reasons": confirmation,
        "sources": [
            {
                "id": s.id,
                "source": s.category if s.category.endswith(".toml") or s.category.startswith("pack ") else "built-in",
                "declarations": list(s.declaration_ids),
            }
            for s in result.signals
        ],
    }


def route_trace(explanation: RouteExplanation, include_scaffolds: bool) -> list[dict[str, Any]]:
    rows = []

    def row(match: Match, selected: bool) -> dict[str, Any]:
        if selected:
            reason = "cleared the confidence threshold and ranked within the selection limit"
        elif match.confidence < CONFIDENCE_THRESHOLD:
            reason = "below the confidence threshold"
        elif record_tier(match.record) == "scaffold" and not (include_scaffolds or explanation.fallback):
            reason = "an authored candidate qualified"
        else:
            reason = "ranked outside the selection limit"
        return {
            "id": match.record.id,
            "score": round(match.score, 3),
            "confidence": round(match.confidence, 6),
            "selected": selected,
            "reason": reason,
            "evidence": list(match.reasons),
        }

    for match in explanation.selected:
        rows.append(row(match, True))
    for match in explanation.rejected:
        rows.append(row(match, False))
    return rows


def lookup(identifier: str, root: Path, records: list[SkillRecord]) -> dict[str, Any]:
    entries = {key: (value, RUBRIC) for key, value in DERIVED.items()}
    entries.update({key: (rule.reason, RUBRIC) for key, rule in RULES_BY_ID.items()})
    entries.update({record.id: (record.summary, record.path) for record in records})
    packs = builtin_packs()
    policy = load_policy(root / "pharaohs.toml")
    for source in policy.settings.get("packs", []):
        pack = resolve_pack(source, root)
        packs[pack["id"]] = pack
    for name in policy.packs:
        installed = root / ".pharaohs" / "packs" / f"{name}.json"
        if installed.is_file():
            packs[name] = resolve_pack(str(installed), root)
    matches = []
    for name, pack in packs.items():
        for item in pack["declarations"]:
            key = f"{name}:{item['id']}"
            entries[key] = (item["statement"], "docs/reference/project-policy.md")
            if identifier == item["id"]:
                matches.append(key)
        for item in pack["rules"]:
            desc = "; ".join(d["statement"] for d in pack["declarations"] if d["id"] in item["declaration_ids"])
            entries[f"{name}.{item['id']}"] = (desc, "docs/reference/project-policy.md")
    for source, rule in policy.rules:
        entries.setdefault(
            rule["id"], (f"{source} requires at least {rule['level']} risk.", "docs/reference/project-policy.md")
        )
    if len(matches) == 1:
        entries[identifier] = entries[matches[0]]
    if identifier not in entries:
        candidates = sorted(matches) or difflib.get_close_matches(identifier, sorted(entries))
        hint = " Did you mean " + ", ".join(candidates) + "?" if candidates else ""
        raise ValueError(f"unknown or ambiguous ID {identifier!r}.{hint}")
    description, docs = entries[identifier]
    return {"schema_version": 1, "id": identifier, "description": description, "docs": docs}
