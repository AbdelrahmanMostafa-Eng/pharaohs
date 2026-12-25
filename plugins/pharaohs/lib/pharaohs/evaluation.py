"""Reproducible evaluation harness for Pharaohs control-plane behavior.

Scenario files come in two shapes:

* **v2** (current): ``{"format": "pharaohs.policy-scenarios/v2", "split": ..., "scenarios": [...]}``.
  Items may carry ``split`` and ``rationale``; an item without ``split`` takes the file's.
  The pre-rename identifier (the legacy name with the same suffix) is still accepted for one release.
* **legacy**: a bare JSON list of items. Items get the split ``"default"``.

Labels follow ``docs/evaluation/labeling-rubric.md``.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ._identity import format_id, legacy_format_id
from .policy import Assessment, assess

SCENARIO_FORMAT = format_id("policy-scenarios", "v2")
ACCEPTED_SCENARIO_FORMATS = frozenset({SCENARIO_FORMAT, legacy_format_id("policy-scenarios", "v2")})
LEVELS: tuple[str, ...] = ("low", "medium", "high", "critical")
WORKFLOWS = frozenset({"lightweight", "standard", "high-assurance"})
_LEVEL_RANK = {level: rank for rank, level in enumerate(LEVELS)}
_ITEM_FIELDS = frozenset(
    {
        "id",
        "prompt",
        "expected_risk",
        "expected_workflow",
        "expected_confirmation",
        "tags",
        "split",
        "rationale",
    }
)


@dataclass(frozen=True)
class EvaluationScenario:
    id: str
    prompt: str
    expected_risk: str
    expected_workflow: str
    expected_confirmation: bool = False
    tags: tuple[str, ...] = ()
    split: str = "default"
    rationale: str = ""


@dataclass(frozen=True)
class EvaluationResult:
    scenario_id: str
    passed: bool
    expected_risk: str
    actual_risk: str
    actual_workflow: str
    actual_confirmation: bool
    reasons: tuple[str, ...]
    failures: tuple[str, ...]
    split: str = "default"
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class EvaluationReport:
    total: int
    passed: int
    failed: int
    results: tuple[EvaluationResult, ...]
    confusion: dict[str, dict[str, int]] = field(default_factory=dict)

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 1.0

    @property
    def exact_level_agreement(self) -> float:
        if not self.total:
            return 1.0
        return sum(result.actual_risk == result.expected_risk for result in self.results) / self.total

    @property
    def under_classified_high_or_critical(self) -> tuple[str, ...]:
        """Scenarios labeled high or critical that the engine placed at a lower level."""
        return tuple(
            result.scenario_id
            for result in self.results
            if _LEVEL_RANK[result.expected_risk] >= _LEVEL_RANK["high"]
            and _LEVEL_RANK[result.actual_risk] < _LEVEL_RANK[result.expected_risk]
        )

    @property
    def under_classified(self) -> tuple[str, ...]:
        return tuple(r.scenario_id for r in self.results if _LEVEL_RANK[r.actual_risk] < _LEVEL_RANK[r.expected_risk])

    @property
    def over_classified(self) -> tuple[str, ...]:
        return tuple(r.scenario_id for r in self.results if _LEVEL_RANK[r.actual_risk] > _LEVEL_RANK[r.expected_risk])

    def by_split(self) -> dict[str, dict[str, Any]]:
        groups: dict[str, list[EvaluationResult]] = {}
        for result in self.results:
            groups.setdefault(result.split, []).append(result)
        summary: dict[str, dict[str, Any]] = {}
        for split, results in sorted(groups.items()):
            agree = sum(r.actual_risk == r.expected_risk for r in results)
            summary[split] = {
                "total": len(results),
                "passed": sum(r.passed for r in results),
                "exact_level_agreement": agree / len(results),
            }
        return summary

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "pass_rate": self.pass_rate,
            "exact_level_agreement": self.exact_level_agreement,
            "under_classified_high_or_critical": list(self.under_classified_high_or_critical),
            "under_classified": list(self.under_classified),
            "over_classified": list(self.over_classified),
            "confusion": self.confusion,
            "by_split": self.by_split(),
            "results": [asdict(result) for result in self.results],
        }


def requires_confirmation(assessment: Assessment) -> bool:
    """Return whether the assessment requires explicit human authorization."""
    return (
        assessment.risk_level in {"high", "critical"} or not assessment.reversible or assessment.external_side_effects
    )


def evaluate(scenario: EvaluationScenario) -> EvaluationResult:
    actual = assess(scenario.prompt)
    failures: list[str] = []
    confirmation = requires_confirmation(actual)
    if actual.risk_level != scenario.expected_risk:
        failures.append(f"risk expected {scenario.expected_risk}, got {actual.risk_level}")
    if actual.workflow != scenario.expected_workflow:
        failures.append(f"workflow expected {scenario.expected_workflow}, got {actual.workflow}")
    if confirmation != scenario.expected_confirmation:
        failures.append(f"confirmation expected {scenario.expected_confirmation}, got {confirmation}")
    return EvaluationResult(
        scenario_id=scenario.id,
        passed=not failures,
        expected_risk=scenario.expected_risk,
        actual_risk=actual.risk_level,
        actual_workflow=actual.workflow,
        actual_confirmation=confirmation,
        reasons=actual.reasons,
        failures=tuple(failures),
        split=scenario.split,
        tags=scenario.tags,
    )


def evaluate_all(scenarios: Iterable[EvaluationScenario]) -> EvaluationReport:
    results = tuple(evaluate(scenario) for scenario in scenarios)
    passed = sum(result.passed for result in results)
    counts = Counter((result.expected_risk, result.actual_risk) for result in results)
    confusion = {expected: {actual: counts[(expected, actual)] for actual in LEVELS} for expected in LEVELS}
    return EvaluationReport(len(results), passed, len(results) - passed, results, confusion)


def confusion_markdown(report: EvaluationReport) -> str:
    """Render the expected-by-actual risk matrix as a Markdown table."""
    lines = [
        "| expected \\ actual | " + " | ".join(LEVELS) + " |",
        "|---|" + "---|" * len(LEVELS),
    ]
    for expected in LEVELS:
        row = report.confusion.get(expected, {})
        lines.append(f"| {expected} | " + " | ".join(str(row.get(actual, 0)) for actual in LEVELS) + " |")
    return "\n".join(lines)


def _scenario_from_item(item: Any, default_split: str, source: Path) -> EvaluationScenario:
    if not isinstance(item, dict):
        raise ValueError(f"{source}: each evaluation scenario must be an object")
    unknown = set(item) - _ITEM_FIELDS
    if unknown:
        raise ValueError(f"{source}: scenario {item.get('id')!r} has unknown fields {sorted(unknown)}")
    missing = {"id", "prompt", "expected_risk", "expected_workflow"} - set(item)
    if missing:
        raise ValueError(f"{source}: scenario {item.get('id')!r} is missing {sorted(missing)}")
    if item["expected_risk"] not in _LEVEL_RANK:
        raise ValueError(f"{source}: scenario {item['id']!r} has unknown risk level {item['expected_risk']!r}")
    if item["expected_workflow"] not in WORKFLOWS:
        raise ValueError(f"{source}: scenario {item['id']!r} has unknown workflow {item['expected_workflow']!r}")
    tags = item.get("tags", ())
    if not isinstance(tags, (list, tuple)) or not all(isinstance(tag, str) for tag in tags):
        raise ValueError(f"{source}: scenario {item['id']!r} tags must be a list of strings")
    return EvaluationScenario(
        id=str(item["id"]),
        prompt=str(item["prompt"]),
        expected_risk=item["expected_risk"],
        expected_workflow=item["expected_workflow"],
        expected_confirmation=bool(item.get("expected_confirmation", False)),
        tags=tuple(tags),
        split=str(item.get("split", default_split)),
        rationale=str(item.get("rationale", "")),
    )


def load_scenarios(path: str | Path) -> tuple[EvaluationScenario, ...]:
    source = Path(path)
    payload = json.loads(source.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        items, default_split = payload, "default"
    elif isinstance(payload, dict):
        if payload.get("format") not in ACCEPTED_SCENARIO_FORMATS:
            raise ValueError(f"{source}: unsupported scenario format {payload.get('format')!r}")
        listed = payload.get("scenarios")
        if not isinstance(listed, list):
            raise ValueError(f"{source}: 'scenarios' must be a list")
        items = listed
        default_split = str(payload.get("split", "default"))
    else:
        raise ValueError(f"{source}: evaluation scenarios must be a JSON list or a v2 object")
    scenarios = tuple(_scenario_from_item(item, default_split, source) for item in items)
    seen: set[str] = set()
    for scenario in scenarios:
        if scenario.id in seen:
            raise ValueError(f"{source}: duplicate scenario id {scenario.id!r}")
        seen.add(scenario.id)
    return scenarios
