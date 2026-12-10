"""Explainable quality scoring for canonical skills."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
from .skilllib.frontmatter import read_skill_file
from .skilllib.registry import SkillRecord

@dataclass(frozen=True)
class QualityReport:
    skill_id: str
    score: int
    dimensions: dict[str, int]
    strengths: tuple[str, ...]
    issues: tuple[str, ...]
    eligible_for_stable: bool
    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "strengths": list(self.strengths), "issues": list(self.issues)}

def score_skill(record: SkillRecord, root: str | Path) -> QualityReport:
    body = ""
    try:
        _, body = read_skill_file(Path(root) / record.path)
    except OSError:
        body = ""
    sections = {line.strip().lower() for line in body.splitlines() if line.startswith("## ")}
    dimensions = {
        "metadata": 10 if len(record.metadata) >= 16 else 7,
        "clarity": 10 if len(record.summary) >= 24 and len(record.description) >= 40 else 7,
        "actionability": min(20, 8 + sum(2 for section in ("## procedure", "## decision points", "## best practices") if section in sections)),
        "workflow": min(20, 8 + sum(2 for section in ("## when to use", "## inputs", "## outputs", "## common mistakes") if section in sections)),
        "verification": 18 if "## verification" in sections else 5,
        "examples": 10 if "## examples" in sections else (6 if "example" in body.lower() else 2),
        "uniqueness": 6,
        "compatibility": 5 if record.compatible_harnesses else 0,
    }
    issues: list[str] = []
    strengths: list[str] = []
    if record.status == "stable" and record.metadata.get("quality", {}).get("test_status") in {"pending", "unverified"}:
        issues.append("stable skill has no completed test evidence")
    if "experimental catalog scaffold" in body.lower():
        issues.append("body is still a catalog scaffold")
    if "## verification" in sections: strengths.append("explicit verification")
    if "## when to use" in sections: strengths.append("clear trigger")
    if record.metadata.get("related_skills") or record.metadata.get("requires"):
        strengths.append("declares relationships")
    score = max(0, min(100, sum(dimensions.values())))
    eligible = record.status == "stable" and score >= 80 and not issues
    return QualityReport(record.id, score, dimensions, tuple(strengths), tuple(issues), eligible)

def audit(records: list[SkillRecord], root: str | Path) -> list[QualityReport]:
    return [score_skill(record, root) for record in records]
