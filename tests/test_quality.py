"""Quality v2 (plan task 1.8, decision F-D9): scores that tell scaffolds from specialized, tested skills."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from pharaohs.cli import main
from pharaohs.quality import audit, gate, load_skill_scenarios
from pharaohs.skilllib.registry import discover

ROOT = Path(__file__).parents[1]

SPECIALIZED_BODY = """# {name}

## When to Use

Use when {topic} needs a careful, repeatable treatment and the inputs are at hand.

## Procedure

1. Collect the {topic} inputs and write down the expected result.
2. Reproduce the current {topic} behavior and keep the output.
3. Change one thing at a time and rerun the same check.
4. Compare the new output with the expected result.
5. Record the commands you ran and what each one showed.

## Decision Points

- If the {topic} result cannot be reproduced, stop and report what differs.

## Verification

- Run `make check` and confirm it exits 0.
- The {topic} output matches the expected result written in step 1.
- Every claim in the report points to a command and its output.
"""

SCAFFOLD_BODY = """# {name}

> This is an **experimental catalog scaffold** generated from the SKILL.md capability inventory.

## When to Use

Use this skill when the user's request clearly requires **{lower}**. Confirm the objective first.

## Procedure

1. Clarify the intended outcome and identify the information or files required.
2. Choose the smallest safe method that satisfies the request.
3. Perform the work in observable steps and preserve relevant assumptions.
4. Check the result against the user's requested format and quality criteria.
5. Report what was completed, what remains uncertain, and what should be reviewed.

## Verification

Verify that the requested output exists, is internally consistent, and does not claim unproduced work.
"""


def _front(identifier: str, name: str, summary: str, status: str, maturity: str, extra: str = "") -> str:
    domain, slug = identifier.split(".")
    return (
        f"---\nid: {identifier}\nname: {name}\nslug: {slug}\nversion: 0.1.0\nstatus: {status}\n"
        f"summary: {summary}\ndescription: Use when a request needs {name.lower()}.\n"
        f"domains:\n  - {domain}\ncapabilities:\n  - analysis\nskill_type: procedure\nkeywords:\n"
        f"  - {slug}\ninputs:\n  - request\noutputs:\n  - result\n"
        f"risk:\n  level: low\n  confirmation: never\ncompatible_harnesses:\n  - generic\n"
        f"quality:\n  maturity: {maturity}\n  test_status: unverified\n{extra}---\n"
    )


def _write(root: Path, identifier: str, text: str) -> None:
    domain, slug = identifier.split(".")
    path = root / "skills" / domain / slug / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _specialized(
    root: Path, identifier: str, name: str, topic: str, status: str = "experimental", extra: str = ""
) -> None:
    _write(
        root,
        identifier,
        _front(identifier, name, f"Handle {topic} carefully.", status, "production", extra)
        + SPECIALIZED_BODY.format(name=name, topic=topic),
    )


def _scaffold(root: Path, identifier: str, name: str) -> None:
    _write(
        root,
        identifier,
        _front(identifier, name, f"{name}.", "experimental", "scaffold")
        + SCAFFOLD_BODY.format(name=name, lower=name.lower()),
    )


def _scenarios(root: Path, skill: str, positive: list[str], negative: list[str]) -> None:
    folder = root / "evaluation" / "skills"
    folder.mkdir(parents=True, exist_ok=True)
    payload = {"format": "pharaohs.skill-scenarios/v1", "skill": skill, "positive": positive, "negative": negative}
    (folder / f"{skill}.json").write_text(json.dumps(payload), encoding="utf-8")


def _catalog(directory: str) -> Path:
    root = Path(directory)
    _specialized(root, "testing.flaky-test-triage", "Flaky Test Triage", "flaky test", status="stable")
    _specialized(root, "writing.release-notes", "Release Notes", "release notes")
    for index, name in enumerate(("Draw Bar Chart", "Plan Garden Beds", "Name A Puppy", "Tune A Guitar")):
        _scaffold(root, f"misc.scaffold-{index}", name)
    _scenarios(
        root,
        "testing.flaky-test-triage",
        ["triage the flaky test that fails one run in ten"],
        ["write the release notes for version 2"],
    )
    return root


def _reports(root: Path) -> dict[str, object]:
    records, _ = discover(root)
    return {report.skill_id: report for report in audit(records, root)}


class DimensionTests(unittest.TestCase):
    def test_dimensions_are_the_planned_ones_and_sum_to_the_score(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report = _reports(_catalog(directory))["testing.flaky-test-triage"]
        self.assertEqual(
            set(report.dimensions),
            {
                "specialization",
                "scenario_evidence",
                "verification_specificity",
                "risk_honesty",
                "procedure_depth",
                "valid_references",
                "size_bound",
            },
        )
        self.assertEqual(report.score, sum(report.dimensions.values()))

    def test_scaffolds_score_at_most_40(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            reports = _reports(_catalog(directory))
        scaffold_scores = [r.score for key, r in reports.items() if key.startswith("misc.")]
        self.assertTrue(scaffold_scores and max(scaffold_scores) <= 40, scaffold_scores)

    def test_specialized_and_scenario_tested_scores_at_least_80(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report = _reports(_catalog(directory))["testing.flaky-test-triage"]
        self.assertGreaterEqual(report.score, 80, report.dimensions)
        self.assertTrue(report.eligible_for_stable, report.issues)

    def test_scenarios_add_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            reports = _reports(_catalog(directory))
        self.assertEqual(reports["testing.flaky-test-triage"].dimensions["scenario_evidence"], 20)
        self.assertEqual(reports["writing.release-notes"].dimensions["scenario_evidence"], 0)
        self.assertLess(reports["writing.release-notes"].score, reports["testing.flaky-test-triage"].score)

    def test_failing_negative_scenario_counts_against_the_skill(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            _scenarios(
                root,
                "testing.flaky-test-triage",
                ["triage the flaky test that fails one run in ten"],
                ["the flaky test fails one run in ten"],
            )
            report = _reports(root)["testing.flaky-test-triage"]
        self.assertEqual(report.dimensions["scenario_evidence"], 10)
        self.assertTrue(any("negative scenario" in issue for issue in report.issues), report.issues)

    def test_templated_sections_do_not_count_as_specialized(self) -> None:
        # Four skills share the same verification text with only the name changed: none of them earns it.
        with tempfile.TemporaryDirectory() as directory:
            reports = _reports(_catalog(directory))
        self.assertEqual(reports["misc.scaffold-0"].dimensions["verification_specificity"], 0)
        self.assertEqual(reports["misc.scaffold-0"].dimensions["procedure_depth"], 0)
        self.assertGreater(reports["writing.release-notes"].dimensions["procedure_depth"], 0)

    def test_understated_risk_loses_risk_honesty(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            _specialized(root, "data.run-database-migration", "Run Database Migration", "schema migration")
            report = _reports(root)["data.run-database-migration"]
        self.assertEqual(report.dimensions["risk_honesty"], 0)

    def test_broken_reference_loses_valid_references(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            path = root / "skills" / "writing" / "release-notes" / "SKILL.md"
            path.write_text(
                path.read_text(encoding="utf-8") + "\nSee [the guide](references/missing.md).\n", encoding="utf-8"
            )
            report = _reports(root)["writing.release-notes"]
        self.assertEqual(report.dimensions["valid_references"], 0)
        self.assertTrue(any("references/missing.md" in issue for issue in report.issues))

    def test_oversized_skill_loses_size_bound(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            path = root / "skills" / "writing" / "release-notes" / "SKILL.md"
            path.write_text(path.read_text(encoding="utf-8") + "\nfiller line\n" * 500, encoding="utf-8")
            report = _reports(root)["writing.release-notes"]
        self.assertEqual(report.dimensions["size_bound"], 0)

    def test_scenario_tested_claim_needs_scenarios(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            path = root / "skills" / "writing" / "release-notes" / "SKILL.md"
            path.write_text(
                path.read_text(encoding="utf-8").replace("test_status: unverified", "test_status: scenario-tested"),
                encoding="utf-8",
            )
            report = _reports(root)["writing.release-notes"]
        self.assertTrue(any("scenario-tested" in issue for issue in report.issues), report.issues)


class ScenarioFileTests(unittest.TestCase):
    def test_unknown_skill_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            _scenarios(root, "testing.no-such-skill", ["anything"], ["anything else"])
            with self.assertRaisesRegex(ValueError, "unknown skill"):
                load_skill_scenarios(root, {"testing.flaky-test-triage"})

    def test_wrong_format_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            (root / "evaluation" / "skills" / "bad.json").write_text('{"format": "x"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "format"):
                load_skill_scenarios(root, None)


class GateTests(unittest.TestCase):
    def test_gate_passes_when_every_stable_skill_is_eligible(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            records, _ = discover(root)
            self.assertEqual(gate(records, audit(records, root)), [])

    def test_gate_fails_a_stable_skill_without_scenarios(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _catalog(directory)
            (root / "evaluation" / "skills" / "testing.flaky-test-triage.json").unlink()
            records, _ = discover(root)
            failures = gate(records, audit(records, root))
        self.assertEqual(len(failures), 1)
        self.assertIn("testing.flaky-test-triage", failures[0])

    def test_cli_gate_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()) as output:
            root = _catalog(directory)
            self.assertEqual(main(["quality", str(root), "--gate"]), 0)
            (root / "evaluation" / "skills" / "testing.flaky-test-triage.json").unlink()
            self.assertEqual(main(["quality", str(root), "--gate"]), 1)
        self.assertIn("FAIL testing.flaky-test-triage", output.getvalue())


class CatalogTests(unittest.TestCase):
    """The real catalog: the plan's acceptance numbers for task 1.8."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.records, _ = discover(ROOT)
        cls.reports = {report.skill_id: report for report in audit(cls.records, ROOT)}

    def test_every_scaffold_scores_at_most_40(self) -> None:
        from pharaohs.skilllib.registry import record_tier

        scores = [self.reports[r.id].score for r in self.records if record_tier(r) == "scaffold"]
        self.assertGreater(len(scores), 2000)
        self.assertLessEqual(max(scores), 40)

    def test_gate_passes_on_the_catalog(self) -> None:
        self.assertEqual(gate(self.records, list(self.reports.values())), [])


if __name__ == "__main__":
    unittest.main()
