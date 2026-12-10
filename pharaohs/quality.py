"""Quality v2: explainable scores that separate specialized, tested skills from templates.

Seven dimensions (plan decision F-D9), 100 points in all:

=========================  ======  =====================================================
dimension                  points  earned when
=========================  ======  =====================================================
specialization             20      not a catalog scaffold; share of sections not copied
                                   from a template (same text, name aside, in 3+ skills)
scenario_evidence          20      10 for positive routing scenarios that all pass,
                                   10 for negative ones that all pass
verification_specificity   15      a verification section of its own: 5, plus 5 for at
                                   least three checks, plus 5 for a command or an
                                   observable result
risk_honesty               15      declared risk is at least what the policy engine
                                   reads in the skill's own words; 8 if lower but the
                                   skill asks for confirmation (anything but ``never``)
procedure_depth            15      a procedure of its own: 5 for 3+ steps, 10 for 5+,
                                   plus 5 for a decision or failure-mode section
valid_references           5       every relative link and related skill exists
size_bound                 10      SKILL.md is at most 500 lines
=========================  ======  =====================================================

Scenario files live in ``evaluation/skills/*.json``. A positive query passes when
``route`` puts the skill in its top three; a negative query passes when it does not.
A skill is eligible for ``stable`` with a score of 80 or more and no issues.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ._identity import format_id
from .skilllib.frontmatter import read_skill_file
from .skilllib.registry import SkillRecord, record_tier

SKILL_SCENARIO_FORMAT = format_id("skill-scenarios", "v1")
STABLE_MIN_SCORE = 80
MAX_LINES = 500
TEMPLATE_MIN_COPIES = 3
TOP_K = 3

_RISK_RANK = {"none": 0, "low": 1, "moderate": 2, "medium": 2, "high": 3, "critical": 4}
_VERIFICATION = ("verification",)
_PROCEDURE = ("procedure", "steps", "workflow", "process")
_DECISIONS = (
    "decision",
    "common mistakes",
    "mistakes",
    "failure",
    "pitfall",
    "red flag",
    "when not",
    "edge case",
    "anti-pattern",
    "troubleshoot",
)
_LIST_ITEM = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+\S", re.MULTILINE)
_NUMBERED = re.compile(r"^\s*\d+[.)]\s+\S", re.MULTILINE)
_COMMAND = re.compile(r"`[^`\n]+`|^```", re.MULTILINE)
_OBSERVABLE = re.compile(
    r"\b(?:exit(?:s|ed)?(?: code| status)?|exits? 0|status code|fails?|failing|passe?s|passing|returns?|shows?|"
    r"prints?|matches|equals?|reproduc\w*|diff|logs?|output|before and after|measur\w*|threshold|\d+ ?%|"
    r"red|green)\b",
    re.IGNORECASE,
)
_LINK = re.compile(r"\]\(([^)\s]+)\)")


@dataclass(frozen=True)
class QualityReport:
    skill_id: str
    score: int
    dimensions: dict[str, int]
    strengths: tuple[str, ...]
    issues: tuple[str, ...]
    eligible_for_stable: bool
    tier: str = "authored"
    status: str = "experimental"

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "strengths": list(self.strengths), "issues": list(self.issues)}


@dataclass(frozen=True)
class SkillScenarios:
    skill: str
    positive: tuple[str, ...]
    negative: tuple[str, ...]
    path: str = ""


@dataclass(frozen=True)
class ScenarioOutcome:
    positive_total: int = 0
    positive_failed: tuple[str, ...] = ()
    negative_total: int = 0
    negative_failed: tuple[str, ...] = ()

    @property
    def positive_pass(self) -> bool:
        return self.positive_total > 0 and not self.positive_failed

    @property
    def negative_pass(self) -> bool:
        return self.negative_total > 0 and not self.negative_failed


@dataclass
class _Section:
    heading: str
    text: str
    templated: bool = False


@dataclass
class _Body:
    lines: int
    sections: list[_Section] = field(default_factory=list)
    text: str = ""


# --- scenario files ---------------------------------------------------------------------------------------------


def load_skill_scenarios(root: str | Path, known_ids: set[str] | None) -> dict[str, SkillScenarios]:
    """Read ``evaluation/skills/*.json``. Unknown skills, bad formats and repeated skills are errors."""
    folder = Path(root) / "evaluation" / "skills"
    result: dict[str, SkillScenarios] = {}
    if not folder.is_dir():
        return result
    for path in sorted(folder.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("format") != SKILL_SCENARIO_FORMAT:
            raise ValueError(f"{path.name}: format must be {SKILL_SCENARIO_FORMAT!r}")
        skill = payload.get("skill")
        if not isinstance(skill, str) or not skill:
            raise ValueError(f"{path.name}: skill must be a skill id")
        if known_ids is not None and skill not in known_ids:
            raise ValueError(f"{path.name}: unknown skill {skill}")
        if skill in result:
            raise ValueError(f"{path.name}: scenarios for {skill} are already in {result[skill].path}")
        lists = {}
        for key in ("positive", "negative"):
            values = payload.get(key, [])
            if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
                raise ValueError(f"{path.name}: {key} must be a list of queries")
            lists[key] = tuple(values)
        result[skill] = SkillScenarios(skill, lists["positive"], lists["negative"], path.name)
    return result


def run_skill_scenarios(
    records: list[SkillRecord], scenarios: Mapping[str, SkillScenarios]
) -> dict[str, ScenarioOutcome]:
    from .skilllib.router import route

    outcomes: dict[str, ScenarioOutcome] = {}
    for skill, item in scenarios.items():

        def top(query: str) -> list[str]:
            return [match.record.id for match in route(records, query, limit=TOP_K)]

        outcomes[skill] = ScenarioOutcome(
            positive_total=len(item.positive),
            positive_failed=tuple(q for q in item.positive if skill not in top(q)),
            negative_total=len(item.negative),
            negative_failed=tuple(q for q in item.negative if skill in top(q)),
        )
    return outcomes


# --- body analysis ----------------------------------------------------------------------------------------------


def _read_body(record: SkillRecord, root: Path) -> _Body:
    try:
        raw = (root / record.path).read_text(encoding="utf-8")
        _, body = read_skill_file(root / record.path)
    except OSError:
        return _Body(0)
    sections: list[_Section] = []
    heading, buffer = "_intro", list[str]()
    for line in body.splitlines():
        if line.startswith("## "):
            sections.append(_Section(heading, "\n".join(buffer).strip()))
            heading, buffer = line[3:].strip().lower(), []
        elif not line.startswith("# "):
            buffer.append(line)
    sections.append(_Section(heading, "\n".join(buffer).strip()))
    return _Body(len(raw.splitlines()), [s for s in sections if s.text or s.heading != "_intro"], body)


def _fingerprint(record: SkillRecord, section: _Section) -> str:
    """The section's text with the skill's own name removed, so name-only template copies hash alike."""
    text = section.text.lower()
    for name in sorted(
        {record.name.lower(), record.slug.replace("-", " ").lower(), record.slug.lower(), record.id.lower()},
        key=len,
        reverse=True,
    ):
        if name:
            text = text.replace(name, "\u0000")
    text = re.sub(r"\s+", " ", text).strip()
    return hashlib.sha256(f"{section.heading}\n{text}".encode()).hexdigest()


def _find(sections: Iterable[_Section], names: tuple[str, ...]) -> _Section | None:
    return next((s for s in sections if s.heading != "_intro" and s.heading.startswith(names)), None)


# --- scoring ----------------------------------------------------------------------------------------------------


def _score(
    record: SkillRecord, root: Path, body: _Body, outcome: ScenarioOutcome | None, known_ids: set[str]
) -> QualityReport:
    tier = record_tier(record)
    scaffold = tier == "scaffold" or "experimental catalog scaffold" in body.text.lower()
    issues: list[str] = []
    strengths: list[str] = []
    own = [s for s in body.sections if not s.templated]

    # specialization
    if scaffold:
        specialization = 0
        issues.append("body is still a catalog scaffold")
    elif body.sections:
        specialization = round(20 * len(own) / len(body.sections))
        if len(own) < len(body.sections):
            issues.append(f"{len(body.sections) - len(own)} section(s) copied from a template")
    else:
        specialization = 0
        issues.append("SKILL.md has no body")

    # scenario evidence
    outcome = outcome or ScenarioOutcome()
    scenario_evidence = (10 if outcome.positive_pass else 0) + (10 if outcome.negative_pass else 0)
    if outcome.positive_failed:
        issues.append(f"positive scenario failed: {outcome.positive_failed[0]!r}")
    if outcome.negative_failed:
        issues.append(f"negative scenario failed: {outcome.negative_failed[0]!r}")
    if not scaffold and (not outcome.positive_total or not outcome.negative_total):
        issues.append("needs at least one positive and one negative routing scenario")
    if scenario_evidence == 20:
        strengths.append("routing scenarios pass")
    test_status = (
        record.metadata.get("quality", {}).get("test_status")
        if isinstance(record.metadata.get("quality"), dict)
        else None
    )
    if test_status == "scenario-tested" and scenario_evidence < 20:
        issues.append("claims test_status scenario-tested without passing positive and negative scenarios")

    # verification specificity
    verification = _find(body.sections, _VERIFICATION)
    if verification is None or verification.templated:
        verification_specificity = 0
    else:
        verification_specificity = 5
        if len(_LIST_ITEM.findall(verification.text)) >= 3:
            verification_specificity += 5
        if _COMMAND.search(verification.text) or _OBSERVABLE.search(verification.text):
            verification_specificity += 5
        if verification_specificity == 15:
            strengths.append("specific verification")

    # risk honesty
    from .skilllib.riskcheck import implied_risk

    declared = _RISK_RANK.get(record.risk_level, 0)
    implied = implied_risk(record) if declared < _RISK_RANK["critical"] else None
    if implied is None or declared >= _RISK_RANK[implied.level]:
        risk_honesty = 15
    elif record.confirmation != "never":  # "explicit", "always", or a condition in words
        risk_honesty = 8
    else:
        risk_honesty = 0
        issues.append(
            f"declares {record.risk_level} risk but its words imply {implied.level} ({', '.join(implied.reasons)})"
        )

    # procedure depth
    procedure = _find(body.sections, _PROCEDURE)
    if procedure is None or procedure.templated:
        procedure_depth = 0
    else:
        steps = len(_NUMBERED.findall(procedure.text)) or len(_LIST_ITEM.findall(procedure.text))
        procedure_depth = 10 if steps >= 5 else (5 if steps >= 3 else 0)
        if _find(own, _DECISIONS) is not None:
            procedure_depth += 5

    # valid references
    broken = [
        link
        for link in _LINK.findall(body.text)
        if _is_local(link) and not (root / record.path).parent.joinpath(link.split("#", 1)[0]).exists()
    ]
    for key in ("related_skills", "requires"):
        value = record.metadata.get(key)
        targets = list(value) if isinstance(value, (list, dict)) else []
        broken += [str(t) for t in targets if isinstance(t, str) and t not in known_ids]
    valid_references = 0 if broken else 5
    if broken:
        issues.append(f"broken references: {', '.join(broken[:3])}")

    # size bound
    size_bound = 10 if body.lines <= MAX_LINES else 0
    if not size_bound:
        issues.append(f"SKILL.md has {body.lines} lines; the bound is {MAX_LINES}")

    dimensions = {
        "specialization": specialization,
        "scenario_evidence": scenario_evidence,
        "verification_specificity": verification_specificity,
        "risk_honesty": risk_honesty,
        "procedure_depth": procedure_depth,
        "valid_references": valid_references,
        "size_bound": size_bound,
    }
    score = sum(dimensions.values())
    eligible = score >= STABLE_MIN_SCORE and not issues
    return QualityReport(record.id, score, dimensions, tuple(strengths), tuple(issues), eligible, tier, record.status)


def _is_local(link: str) -> bool:
    return not re.match(r"^(?:[a-z][a-z0-9+.-]*:|#|/)", link, re.IGNORECASE)


def audit(
    records: list[SkillRecord], root: str | Path, scenarios: Mapping[str, SkillScenarios] | None = None
) -> list[QualityReport]:
    """Score every skill. Template detection needs the whole catalog, so score them together."""
    root = Path(root)
    known = {record.id for record in records}
    if scenarios is None:
        scenarios = load_skill_scenarios(root, known)
    outcomes = run_skill_scenarios(records, scenarios)
    bodies = {record.id: _read_body(record, root) for record in records}
    prints = {record.id: [_fingerprint(record, s) for s in bodies[record.id].sections] for record in records}
    copies = Counter(fp for fps in prints.values() for fp in set(fps))
    for record in records:
        for section, fp in zip(bodies[record.id].sections, prints[record.id], strict=True):
            section.templated = copies[fp] >= TEMPLATE_MIN_COPIES
    return [_score(record, root, bodies[record.id], outcomes.get(record.id), known) for record in records]


def score_skill(record: SkillRecord, root: str | Path, records: list[SkillRecord] | None = None) -> QualityReport:
    """Score one skill. Pass the whole catalog as ``records`` so template copies are recognized."""
    catalog = records if records is not None else [record]
    ids = {item.id for item in catalog}
    scenarios = {key: value for key, value in load_skill_scenarios(root, None).items() if key in ids}
    return next(r for r in audit(catalog, root, scenarios) if r.skill_id == record.id)


def gate(records: list[SkillRecord], reports: Iterable[QualityReport]) -> list[str]:
    """One line per ``stable`` skill that is not eligible; an empty list passes the gate."""
    by_id = {report.skill_id: report for report in reports}
    failures = []
    for record in records:
        if record.status != "stable":
            continue
        report = by_id.get(record.id)
        if report is None:
            failures.append(f"{record.id}: not scored")
        elif not report.eligible_for_stable:
            reasons = list(report.issues) or [f"score {report.score} is under {STABLE_MIN_SCORE}"]
            if report.issues and report.score < STABLE_MIN_SCORE:
                reasons.insert(0, f"score {report.score} is under {STABLE_MIN_SCORE}")
            failures.append(f"{record.id}: " + "; ".join(reasons))
    return failures


def distribution(reports: Iterable[QualityReport]) -> dict[str, Any]:
    """Score counts per tier and per status, in bands of ten."""
    by_tier: dict[str, Counter[int]] = {}
    by_status: dict[str, Counter[int]] = {}
    for report in reports:
        band = min(report.score // 10 * 10, 90)
        by_tier.setdefault(report.tier, Counter())[band] += 1
        by_status.setdefault(report.status, Counter())[band] += 1

    def shape(groups: dict[str, Counter[int]]) -> dict[str, dict[str, int]]:
        return {
            name: {f"{band}-{band + 9 if band < 90 else 100}": count for band, count in sorted(counter.items())}
            for name, counter in sorted(groups.items())
        }

    return {"by_tier": shape(by_tier), "by_status": shape(by_status)}


def distribution_markdown(summary: Mapping[str, Any]) -> str:
    """The distribution as Markdown tables, one row per tier or status."""
    bands = [f"{b}-{b + 9 if b < 90 else 100}" for b in range(0, 100, 10)]
    lines = [f"Skills scored: {summary['skills']}"]
    for key, title in (("by_tier", "Tier"), ("by_status", "Status")):
        lines += ["", f"| {title} | " + " | ".join(bands) + " |", "|---" * (len(bands) + 1) + "|"]
        for name, counts in summary[key].items():
            lines.append(f"| {name} | " + " | ".join(str(counts.get(band, 0)) for band in bands) + " |")
    return "\n".join(lines)
