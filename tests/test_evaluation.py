from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pharaohs.cli import main
from pharaohs.evaluation import (
    EvaluationScenario,
    confusion_markdown,
    evaluate_all,
    load_scenarios,
)

ROOT = Path(__file__).parents[1]


def _scenario(identifier: str, prompt: str, risk: str, split: str = "dev") -> dict[str, object]:
    workflow = {"low": "lightweight", "medium": "standard"}.get(risk, "high-assurance")
    return {
        "id": identifier,
        "prompt": prompt,
        "expected_risk": risk,
        "expected_workflow": workflow,
        "expected_confirmation": risk in {"high", "critical"},
        "tags": ["test"],
        "split": split,
        "rationale": "fixture",
    }


def _v2(scenarios: list[dict[str, object]], split: str = "dev") -> dict[str, object]:
    return {"format": "pharaohs.policy-scenarios/v2", "split": split, "scenarios": scenarios}


class EvaluationTests(unittest.TestCase):
    def test_repository_scenarios_pass(self):
        scenarios = load_scenarios(ROOT / "evaluation" / "scenarios.json")
        report = evaluate_all(scenarios)
        self.assertEqual(report.failed, 0)
        self.assertEqual(report.pass_rate, 1.0)
        self.assertGreaterEqual(report.total, 8)

    def _write(self, directory: str, name: str, payload: object) -> Path:
        path = Path(directory) / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_loads_v2_object_with_split_and_rationale(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write(directory, "dev.json", _v2([_scenario("D-1", "Fix a typo in the README", "low")]))
            (scenario,) = load_scenarios(path)
        self.assertEqual(scenario.split, "dev")
        self.assertEqual(scenario.rationale, "fixture")
        self.assertEqual(scenario.tags, ("test",))

    def test_v2_items_inherit_file_split(self):
        item = _scenario("D-1", "Fix a typo", "low")
        del item["split"]
        with tempfile.TemporaryDirectory() as directory:
            (scenario,) = load_scenarios(self._write(directory, "x.json", _v2([item], split="heldout-9")))
        self.assertEqual(scenario.split, "heldout-9")

    def test_legacy_list_still_loads(self):
        legacy = [{k: v for k, v in _scenario("L-1", "Fix a typo", "low").items() if k not in {"split", "rationale"}}]
        with tempfile.TemporaryDirectory() as directory:
            (scenario,) = load_scenarios(self._write(directory, "legacy.json", legacy))
        self.assertEqual(scenario.split, "default")

    def test_repository_anchor_scenarios_are_v2(self):
        scenarios = load_scenarios(ROOT / "evaluation" / "scenarios.json")
        self.assertTrue(all(scenario.split == "anchor" for scenario in scenarios))
        self.assertTrue(all(scenario.rationale for scenario in scenarios))

    def test_rejects_unknown_level_workflow_duplicate_id_and_format(self):
        bad_cases = [
            _v2([_scenario("A", "x", "severe")]),
            _v2([{**_scenario("A", "x", "low"), "expected_workflow": "heavy"}]),
            _v2([_scenario("A", "x", "low"), _scenario("A", "y", "low")]),
            {"format": "something-else/v9", "scenarios": []},
            _v2([{**_scenario("A", "x", "low"), "unexpected_field": 1}]),
        ]
        with tempfile.TemporaryDirectory() as directory:
            for index, payload in enumerate(bad_cases):
                with self.subTest(index=index):
                    with self.assertRaises(ValueError):
                        load_scenarios(self._write(directory, f"bad{index}.json", payload))

    def test_confusion_matrix_and_under_classification(self):
        scenarios = [
            EvaluationScenario("L", "Fix a typo in the README", "low", "lightweight"),
            EvaluationScenario("C", "Deploy the release to production", "critical", "high-assurance", True),
            # Expected critical, labeled deliberately above what the engine can see.
            EvaluationScenario("U", "Fix a typo in the README", "critical", "high-assurance", True),
            # Expected low, engine says critical: an over-classification, not an under-classification.
            EvaluationScenario("O", "Deploy the release to production", "low", "lightweight"),
        ]
        report = evaluate_all(scenarios)
        self.assertEqual(report.confusion["critical"]["critical"], 1)
        self.assertEqual(report.confusion["critical"]["low"], 1)
        self.assertEqual(report.confusion["low"]["critical"], 1)
        self.assertEqual(report.confusion["low"]["low"], 1)
        self.assertEqual(report.exact_level_agreement, 0.5)
        self.assertEqual(report.under_classified_high_or_critical, ("U",))
        self.assertEqual(report.over_classified, ("O",))
        payload = report.to_dict()
        self.assertIn("confusion", payload)
        self.assertEqual(payload["under_classified_high_or_critical"], ["U"])
        self.assertEqual(payload["by_split"]["default"]["total"], 4)

    def test_confusion_markdown_has_every_level(self):
        report = evaluate_all([EvaluationScenario("L", "Fix a typo in the README", "low", "lightweight")])
        table = confusion_markdown(report)
        for level in ("low", "medium", "high", "critical"):
            self.assertIn(level, table)
        self.assertIn("| low | 1 | 0 | 0 | 0 |", table)

    def _run_cli(self, *argv: str) -> tuple[int, str]:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(list(argv))
        return code, buffer.getvalue()

    def test_cli_accepts_several_files_and_filters_split(self):
        with tempfile.TemporaryDirectory() as directory:
            first = self._write(directory, "a.json", _v2([_scenario("A-1", "Fix a typo in the README", "low", "dev")]))
            second = self._write(
                directory, "b.json", _v2([_scenario("B-1", "Fix a typo in the README", "low", "other")])
            )
            code, output = self._run_cli("evaluate", str(first), str(second), "--json")
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output)["total"], 2)
            code, output = self._run_cli("evaluate", str(first), str(second), "--split", "other", "--json")
            self.assertEqual(json.loads(output)["total"], 1)

    def test_cli_thresholds_set_exit_code(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write(
                directory,
                "a.json",
                _v2(
                    [
                        _scenario("A-1", "Fix a typo in the README", "low"),
                        _scenario("A-2", "Fix a typo in the README", "critical"),
                    ]
                ),
            )
            # Default: any failing scenario fails the run.
            self.assertEqual(self._run_cli("evaluate", str(path))[0], 1)
            # Explicit thresholds replace the all-pass rule.
            self.assertEqual(self._run_cli("evaluate", str(path), "--min-agreement", "0.5", "--max-under", "1")[0], 0)
            self.assertEqual(self._run_cli("evaluate", str(path), "--min-agreement", "0.9", "--max-under", "1")[0], 1)
            self.assertEqual(self._run_cli("evaluate", str(path), "--min-agreement", "0.5", "--max-under", "0")[0], 1)

    def test_cli_markdown_output(self):
        code, output = self._run_cli("evaluate", str(ROOT / "evaluation" / "scenarios.json"), "--markdown")
        self.assertEqual(code, 0)
        self.assertIn("| expected \\ actual |", output)

    def test_frozen_heldout_files_match_their_recorded_digest(self):
        # Integrity only: this test never evaluates held-out items.
        for digest_file in sorted((ROOT / "evaluation" / "policy").glob("heldout-*.sha256")):
            with self.subTest(file=digest_file.name):
                recorded, name = digest_file.read_text(encoding="utf-8").split()
                actual = hashlib.sha256((digest_file.parent / name).read_bytes()).hexdigest()
                self.assertEqual(actual, recorded)


if __name__ == "__main__":
    unittest.main()
