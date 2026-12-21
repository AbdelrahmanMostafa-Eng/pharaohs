"""The canon chamber: a curated manifest of skills that pass every admission rule.

Skills stay where they live under ``skills/``; ``hieroglyphics/canon/canon.json`` only names them and places each
in a stage of the sprint. A member must be ``stable``, cite the declarations it upholds, score at least 80 with no
quality issues (which needs its own verification section and passing positive and negative routing scenarios),
read honestly on risk, and conform to the Agent Skills front matter layout. Every ``stable`` skill must be in the
canon, so the status and the manifest cannot drift apart.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Protocol

from .quality import STABLE_MIN_SCORE

MANIFEST = Path("hieroglyphics") / "canon" / "canon.json"
FORMAT = "pharaohs.canon/v1"
MIN_SKILLS = 20
MAX_SKILLS = 30
STAGES = ("assess", "frame", "plan", "build", "review", "verify", "ship", "reflect", "always")


class _Record(Protocol):
    @property
    def id(self) -> str: ...
    @property
    def status(self) -> str: ...
    @property
    def metadata(self) -> dict[str, Any]: ...


class _Report(Protocol):
    @property
    def skill_id(self) -> str: ...
    @property
    def score(self) -> int: ...
    @property
    def eligible_for_stable(self) -> bool: ...
    @property
    def dimensions(self) -> dict[str, int]: ...


def load(root: Path) -> dict[str, Any]:
    payload: dict[str, Any] = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    return payload


def upholds(record: _Record) -> list[str]:
    value = record.metadata.get("upholds")
    if isinstance(value, str):
        value = [part.strip() for part in value.split(",")]
    return [str(item) for item in value if str(item)] if isinstance(value, list) else []


def problems(
    doc: Mapping[str, Any],
    records: Iterable[_Record],
    reports: Iterable[_Report],
    declaration_ids: set[str],
    spec: Mapping[str, list[str]],
) -> list[str]:
    """Every admission breach, as readable lines. An empty list admits the whole canon."""
    found: list[str] = []
    if doc.get("format") != FORMAT:
        found.append(f"canon format must be {FORMAT!r}, got {doc.get('format')!r}")
    entries = [e for e in doc.get("skills", []) if isinstance(e, dict)]
    if not MIN_SKILLS <= len(entries) <= MAX_SKILLS:
        found.append(f"the canon must hold between {MIN_SKILLS} and {MAX_SKILLS} skills, not {len(entries)}")
    by_id = {r.id: r for r in records}
    by_report = {r.skill_id: r for r in reports}
    counts = Counter(str(e.get("id")) for e in entries)
    found += [f"{skill}: duplicate canon entry" for skill, n in sorted(counts.items()) if n > 1]
    used_stages = set()
    for entry in entries:
        skill, stage = str(entry.get("id")), entry.get("stage")
        if stage not in STAGES:
            found.append(f"{skill}: stage {stage!r} is not one of {', '.join(STAGES)}")
        else:
            used_stages.add(stage)
        record = by_id.get(skill)
        if record is None:
            found.append(f"{skill}: unknown skill")
            continue
        if record.status != "stable":
            found.append(f"{skill}: status is {record.status!r}; canon skills are stable")
        cited = upholds(record)
        if not cited:
            found.append(f"{skill}: metadata names no declarations in upholds")
        found += [f"{skill}: upholds {d}, which is not a declaration" for d in cited if d not in declaration_ids]
        report = by_report.get(skill)
        if report is None:
            found.append(f"{skill}: no quality report")
        else:
            if report.score < STABLE_MIN_SCORE:
                found.append(f"{skill}: quality {report.score} is under {STABLE_MIN_SCORE}")
            elif not report.eligible_for_stable:
                found.append(f"{skill}: quality issues make it not eligible for stable")
            if report.dimensions.get("risk_honesty", 0) < 15:
                found.append(f"{skill}: declared risk is lower than its own words imply")
        found += [f"{skill}: Agent Skills layout: {issue}" for issue in spec.get(skill, [])]
    found += [f"no skill for stage {stage}" for stage in STAGES if stage not in used_stages]
    members = set(counts)
    found += [
        f"{r.id}: stable but not in the canon"
        for r in sorted(by_id.values(), key=lambda r: r.id)
        if r.status == "stable" and r.id not in members
    ]
    return found


def check(root: Path) -> tuple[dict[str, Any], list[str]]:
    """Load the manifest, the catalog, quality reports and declarations, and return the doc and its problems."""
    from . import declarations
    from .quality import audit
    from .skilllib.frontmatter import read_raw_skill_file, spec_problems
    from .skilllib.registry import discover

    doc = load(root)
    records, issues = discover(root)
    errors = [f"validation: {issue.path}: {issue.message}" for issue in issues if issue.severity == "error"]
    if errors:
        return doc, errors
    members = {str(e.get("id")) for e in doc.get("skills", []) if isinstance(e, dict)}
    spec: dict[str, list[str]] = {}
    for record in records:
        if record.id in members:
            raw, _body = read_raw_skill_file(root / record.path)
            spec[record.id] = spec_problems(raw, Path(record.path).parent.name)
    declaration_ids = {d["id"] for d in declarations.load(root)["declarations"]}
    return doc, problems(doc, records, audit(records, root), declaration_ids, spec)
