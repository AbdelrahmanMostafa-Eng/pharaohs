"""Duplicate, relationship, and coverage intelligence for the skill ecosystem."""

from __future__ import annotations

import contextlib
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .skilllib.frontmatter import read_skill_file
from .skilllib.registry import SkillRecord


@dataclass(frozen=True)
class Overlap:
    left: str
    right: str
    classification: str
    similarity: float
    recommendation: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _terms(record: SkillRecord, root: Path) -> set[str]:
    text = record.searchable_text()
    with contextlib.suppress(OSError):
        text += " " + read_skill_file(root / record.path)[1]
    return {
        x
        for x in re.findall(r"[a-z0-9][a-z0-9+#.-]{2,}", text.lower())
        if x not in {"the", "and", "for", "with", "this", "that"}
    }


def find_overlaps(records: list[SkillRecord], root: str | Path, threshold: float = 0.42) -> list[Overlap]:
    root = Path(root)
    terms = {r.id: _terms(r, root) for r in records}
    result = []
    # Candidate generation avoids quadratic comparisons for large catalogs. Very
    # common words are not useful duplicate signals; require two shared terms.
    postings: dict[str, list[str]] = {}
    for record in records:
        for term in terms[record.id]:
            postings.setdefault(term, []).append(record.id)
    candidates: set[tuple[str, str]] = set()
    for ids in postings.values():
        if len(ids) > max(80, len(records) // 8):
            continue
        for i, left_id in enumerate(ids):
            for right_id in ids[i + 1 :]:
                first, second = sorted((left_id, right_id))
                candidates.add((first, second))
    by_id = {r.id: r for r in records}
    for left_id, right_id in candidates:
        left, right = by_id[left_id], by_id[right_id]
        if left.id == right.id:
            continue
        a, b = terms[left.id], terms[right.id]
        if not a or not b:
            continue
        shared = a & b
        if len(shared) < 2:
            continue
        similarity = len(shared) / len(a | b)
        if similarity < threshold:
            continue
        exact = left.summary.strip().lower() == right.summary.strip().lower()
        classification = "exact duplicate" if exact else ("high overlap" if similarity >= 0.65 else "near duplicate")
        recommendation = (
            "merge"
            if exact
            else ("keep separate" if left.slug != right.slug and left.domains != right.domains else "link as related")
        )
        result.append(
            Overlap(
                left.id,
                right.id,
                classification,
                round(similarity, 3),
                recommendation,
                f"shared {len(a & b)} normalized terms",
            )
        )
    return sorted(result, key=lambda x: (-x.similarity, x.left, x.right))


def duplicate_summary(records: list[SkillRecord], overlaps: list[Overlap], limit: int | None = 50) -> dict[str, Any]:
    """The total number of overlapping pairs, by classification and by tier pair, with the top ``limit`` pairs."""
    from .skilllib.registry import record_tier

    tiers = {record.id: record_tier(record) for record in records}
    by_classification: dict[str, int] = {}
    by_tier_pair: dict[str, int] = {}
    for item in overlaps:
        by_classification[item.classification] = by_classification.get(item.classification, 0) + 1
        pair = "-".join(sorted((tiers.get(item.left, "authored"), tiers.get(item.right, "authored"))))
        by_tier_pair[pair] = by_tier_pair.get(pair, 0) + 1
    shown = overlaps if limit is None else overlaps[:limit]
    return {
        "total": len(overlaps),
        "by_classification": dict(sorted(by_classification.items())),
        "by_tier_pair": dict(sorted(by_tier_pair.items())),
        "shown": len(shown),
        "pairs": [item.to_dict() for item in shown],
    }


def relationship_report(records: list[SkillRecord]) -> dict[str, Any]:
    ids = {r.id for r in records}
    edges = []
    broken = []
    for record in records:
        metadata = record.metadata
        related = metadata.get("related_skills", []) if isinstance(metadata.get("related_skills"), list) else []
        requires = metadata.get("requires", {})
        required = list(requires) if isinstance(requires, dict) else (requires if isinstance(requires, list) else [])
        for kind, values in (("related", related), ("requires", required)):
            for target in values:
                if not isinstance(target, str):
                    continue
                if target not in ids:
                    broken.append({"source": record.id, "target": target, "kind": kind})
                else:
                    edges.append({"source": record.id, "target": target, "kind": kind})
    return {"nodes": len(ids), "edges": len(edges), "broken": broken, "relationships": edges}


def coverage(records: list[SkillRecord]) -> dict[str, Any]:
    domains: dict[str, int] = {}
    statuses: dict[str, int] = {}
    risks: dict[str, int] = {}
    for r in records:
        for d in r.domains:
            domains[d] = domains.get(d, 0) + 1
        statuses[r.status] = statuses.get(r.status, 0) + 1
        risks[r.risk_level] = risks.get(r.risk_level, 0) + 1
    return {
        "skill_count": len(records),
        "domain_count": len(domains),
        "domains": dict(sorted(domains.items(), key=lambda x: (-x[1], x[0]))),
        "lifecycle": dict(sorted(statuses.items())),
        "risk": dict(sorted(risks.items())),
    }
