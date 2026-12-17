"""Measure the router against a labeled set of queries.

A match query passes when any of its expected skills is in the top three.
A no-match query (``expected`` is empty) passes when the router returns
nothing, that is, when it reports no confident match.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .._identity import format_id, legacy_format_id

ROUTING_FORMAT = format_id("routing-scenarios", "v1")
ACCEPTED_ROUTING_FORMATS = frozenset({ROUTING_FORMAT, legacy_format_id("routing-scenarios", "v1")})
TOP_K = 3


@dataclass(frozen=True)
class RoutingScenario:
    id: str
    query: str
    expected: tuple[str, ...]
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class RoutingResult:
    scenario_id: str
    query: str
    expected: tuple[str, ...]
    returned: tuple[str, ...]
    rank: int | None
    passed: bool


@dataclass(frozen=True)
class RoutingReport:
    results: tuple[RoutingResult, ...]
    recall_at_3: float
    mrr: float
    no_match_precision: float
    false_no_match: tuple[str, ...] = field(default_factory=tuple)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for result in self.results if result.passed)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "passed": self.passed,
            "recall_at_3": self.recall_at_3,
            "mrr": self.mrr,
            "no_match_precision": self.no_match_precision,
            "false_no_match": list(self.false_no_match),
            "results": [
                {
                    "id": result.scenario_id,
                    "query": result.query,
                    "expected": list(result.expected),
                    "returned": list(result.returned),
                    "rank": result.rank,
                    "passed": result.passed,
                }
                for result in self.results
            ],
        }


def load_routing_scenarios(path: str | Path, *, known_ids: set[str] | None = None) -> tuple[RoutingScenario, ...]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("format") not in ACCEPTED_ROUTING_FORMATS:
        raise ValueError(f"{path}: format must be {ROUTING_FORMAT!r}")
    items = payload.get("scenarios")
    if not isinstance(items, list) or not items:
        raise ValueError(f"{path}: scenarios must be a non-empty list")
    scenarios: list[RoutingScenario] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError(f"{path}: every scenario must be an object")
        identifier, query, expected = item.get("id"), item.get("query"), item.get("expected")
        if not isinstance(identifier, str) or not identifier:
            raise ValueError(f"{path}: scenario id must be a non-empty string")
        if identifier in seen:
            raise ValueError(f"{path}: duplicate scenario id {identifier}")
        seen.add(identifier)
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"{path}: {identifier} needs a query")
        if not isinstance(expected, list) or not all(isinstance(value, str) for value in expected):
            raise ValueError(f"{path}: {identifier} expected must be a list of skill ids")
        if known_ids is not None:
            unknown = sorted(set(expected) - known_ids)
            if unknown:
                raise ValueError(f"{path}: {identifier} names unknown skills: {', '.join(unknown)}")
        tags = item.get("tags", [])
        scenarios.append(RoutingScenario(identifier, query, tuple(expected), tuple(tags)))
    return tuple(scenarios)


def evaluate_routing(scenarios: Iterable[RoutingScenario], route: Callable[[str], list[str]]) -> RoutingReport:
    """Run ``route(query) -> ranked skill ids`` over every scenario."""
    results: list[RoutingResult] = []
    reciprocal: list[float] = []
    hits = matches = quiet = no_match = 0
    false_no_match: list[str] = []
    for scenario in scenarios:
        returned = tuple(route(scenario.query))
        if scenario.expected:
            matches += 1
            rank = next((index + 1 for index, skill in enumerate(returned) if skill in scenario.expected), None)
            reciprocal.append(1 / rank if rank else 0.0)
            passed = rank is not None and rank <= TOP_K
            hits += passed
            if not returned:
                false_no_match.append(scenario.id)
        else:
            no_match += 1
            rank = None
            passed = not returned
            quiet += passed
        results.append(RoutingResult(scenario.id, scenario.query, scenario.expected, returned[:TOP_K], rank, passed))
    return RoutingReport(
        results=tuple(results),
        recall_at_3=hits / matches if matches else 1.0,
        mrr=sum(reciprocal) / len(reciprocal) if reciprocal else 1.0,
        no_match_precision=quiet / no_match if no_match else 1.0,
        false_no_match=tuple(false_no_match),
    )


def routing_markdown(report: RoutingReport) -> str:
    lines = [
        (
            f"Queries: {report.total} | recall@3: {report.recall_at_3:.1%} | MRR: {report.mrr:.3f} | "
            f"no-match precision: {report.no_match_precision:.1%} | false no-match: {len(report.false_no_match)}"
        ),
        "",
        "| id | passed | rank | top 3 returned |",
        "|---|---|---|---|",
    ]
    for result in report.results:
        lines.append(
            f"| {result.scenario_id} | {'yes' if result.passed else 'no'} | {result.rank or '-'} | "
            f"{', '.join(result.returned) or '(no confident match)'} |"
        )
    return "\n".join(lines)
