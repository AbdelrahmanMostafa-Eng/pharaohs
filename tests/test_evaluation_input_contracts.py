import json
import tempfile
import unittest
from pathlib import Path

from pharaohs.catalog import discover_skills
from pharaohs.evaluation import ACCEPTED_SCENARIO_FORMATS, evaluate_all, load_scenarios
from pharaohs.skilllib.routing_eval import RoutingScenario, evaluate_routing, routing_markdown


class EvaluationInputContracts(unittest.TestCase):
    def test_invalid_score_inputs(self):
        valid = {"id": "a", "prompt": "Read notes", "expected_risk": "low", "expected_workflow": "lightweight"}
        inputs = [
            ([False], "object"),
            ([{"id": "a"}], "missing"),
            ([{**valid, "tags": "bad"}], "list of strings"),
            ({"format": sorted(ACCEPTED_SCENARIO_FORMATS)[0], "scenarios": "bad"}, "must be a list"),
            (None, "JSON list"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "case.json"
            for data, error in inputs:
                file.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, error):
                    load_scenarios(file)

    def test_empty_and_missed_routes(self):
        self.assertEqual(evaluate_all([]).exact_level_agreement, 1.0)
        scenarios = [RoutingScenario("miss", "read", ("one",), ()), RoutingScenario("hit", "write", ("two",), ())]
        report = evaluate_routing(scenarios, lambda query: ["two"] if query == "write" else [])
        self.assertEqual(report.false_no_match, ("miss",))
        self.assertIn("(no confident match)", routing_markdown(report))
        self.assertIn("two", routing_markdown(report))

    def test_missing_catalog_frontmatter_is_skipped(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / "skills/demo/sample"
            directory.mkdir(parents=True)
            (directory / "SKILL.md").write_text("Unfinished notes.", encoding="utf-8")
            self.assertEqual(discover_skills(root), [])
