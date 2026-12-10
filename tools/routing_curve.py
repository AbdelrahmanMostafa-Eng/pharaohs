"""Sweep the router's confidence threshold over a routing scenario file.

Usage: python3 tools/routing_curve.py [scenarios.json] [--root .]

Prints recall@3, MRR and no-match precision per threshold, as a Markdown table,
so the threshold in pharaohs/skilllib/router.py can be checked by anyone.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pharaohs.skilllib.registry import SkillRecord, discover
from pharaohs.skilllib.router import CONFIDENCE_THRESHOLD, route
from pharaohs.skilllib.routing_eval import RoutingScenario, evaluate_routing, load_routing_scenarios

THRESHOLDS = (0.0, 0.025, 0.05, 0.075, 0.1, 0.125, 0.15, 0.2, 0.25, 0.3)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scenarios", nargs="?", default="evaluation/routing/dev.json")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    records, _ = discover(Path(args.root))
    scenarios = load_routing_scenarios(args.scenarios, known_ids={record.id for record in records})
    print("| threshold | passed | recall@3 | MRR | no-match precision |")
    print("|---|---|---|---|---|")
    for threshold in THRESHOLDS:

        def select(query: str, t: float = threshold) -> list[str]:
            return [match.record.id for match in route(records, query, limit=3, threshold=t)]

        report = evaluate_routing(scenarios, select)
        marker = " (current)" if threshold == CONFIDENCE_THRESHOLD else ""
        print(
            f"| {threshold:.3f}{marker} | {report.passed}/{report.total} | {report.recall_at_3:.1%} | "
            f"{report.mrr:.3f} | {report.no_match_precision:.1%} |"
        )
    _false_positives(records, scenarios)
    return 0


def _top_confidence(records: list[SkillRecord], query: str) -> float:
    selected = route(records, query, limit=1)
    return selected[0].confidence if selected else 0.0


def _false_positives(records: list[SkillRecord], scenarios: tuple[RoutingScenario, ...]) -> None:
    """For each no-match query that still returns a skill, count the passing match queries it outscores."""
    report = evaluate_routing(scenarios, lambda query: [m.record.id for m in route(records, query, limit=3)])
    passing = [r.query for r in report.results if r.passed and r.expected]
    floor = sorted(_top_confidence(records, query) for query in passing)
    print()
    print("| no-match query returning a skill | top confidence | passing match queries below it |")
    print("|---|---|---|")
    for result in report.results:
        if not result.expected and result.returned:
            top = _top_confidence(records, result.query)
            below = sum(1 for value in floor if value < top)
            print(f"| {result.scenario_id} | {top:.3f} | {below} of {len(floor)} |")


if __name__ == "__main__":
    raise SystemExit(main())
