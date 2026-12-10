"""Routing evaluation: loader validation, metric arithmetic, and the dev-set gate."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from aegisforge.skilllib.registry import discover
from aegisforge.skilllib.routing_eval import (
    ROUTING_FORMAT,
    RoutingScenario,
    evaluate_routing,
    load_routing_scenarios,
)

ROOT = Path(__file__).resolve().parents[1]


def _write(directory: str, scenarios: list[dict]) -> Path:
    path = Path(directory) / "routing.json"
    path.write_text(json.dumps({"format": ROUTING_FORMAT, "split": "dev", "scenarios": scenarios}), encoding="utf-8")
    return path


class LoaderTests(unittest.TestCase):
    def test_rejects_unknown_skill_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, [{"id": "R-1", "query": "q", "expected": ["no.such-skill"]}])
            with self.assertRaisesRegex(ValueError, "no.such-skill"):
                load_routing_scenarios(path, known_ids={"a.b"})

    def test_rejects_duplicate_ids_and_wrong_format(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, [{"id": "R-1", "query": "q", "expected": []}] * 2)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_routing_scenarios(path)
            path.write_text(json.dumps({"format": "other", "scenarios": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "format"):
                load_routing_scenarios(path)


class MetricTests(unittest.TestCase):
    def test_recall_mrr_and_no_match_precision(self):
        answers = {"q1": ["a", "b", "c"], "q2": ["x", "y", "a"], "q3": ["x", "y", "z", "a"], "n1": [], "n2": ["x"]}
        scenarios = [
            RoutingScenario("R-1", "q1", ("a",)),
            RoutingScenario("R-2", "q2", ("a",)),
            RoutingScenario("R-3", "q3", ("a",)),
            RoutingScenario("R-N1", "n1", ()),
            RoutingScenario("R-N2", "n2", ()),
        ]
        report = evaluate_routing(scenarios, lambda query: answers[query])
        self.assertAlmostEqual(report.recall_at_3, 2 / 3)
        self.assertAlmostEqual(report.mrr, (1 + 1 / 3 + 1 / 4) / 3)
        self.assertAlmostEqual(report.no_match_precision, 1 / 2)
        self.assertEqual([r.scenario_id for r in report.results if not r.passed], ["R-3", "R-N2"])


class DevGateTests(unittest.TestCase):
    def test_dev_set_meets_targets(self):
        from aegisforge.skilllib.router import route

        records, _ = discover(ROOT)
        scenarios = load_routing_scenarios(ROOT / "evaluation" / "routing" / "dev.json",
                                           known_ids={record.id for record in records})
        self.assertGreaterEqual(sum(1 for s in scenarios if s.expected), 40)
        self.assertGreaterEqual(sum(1 for s in scenarios if not s.expected), 10)
        report = evaluate_routing(scenarios, lambda query: [m.record.id for m in route(records, query, limit=3)])
        failures = [(r.scenario_id, r.returned) for r in report.results if not r.passed]
        self.assertGreaterEqual(report.recall_at_3, 0.9, failures)
        self.assertGreaterEqual(report.no_match_precision, 0.9, failures)


if __name__ == "__main__":
    unittest.main()
