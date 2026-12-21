"""The declarations chamber: every declaration is proven by its cases, and generated files are fresh."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pharaohs import declarations
from pharaohs.policy import assess

ROOT = Path(__file__).resolve().parents[1]


class DeclarationsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.errors, cls.proofs = declarations.check(ROOT)
        cls.payload = declarations.load(ROOT)

    def test_repository_level_checks_pass(self):
        self.assertEqual(self.errors, [])

    def test_every_declaration_is_proven(self):
        failures = {p.id: p.errors for p in self.proofs if not p.proven}
        self.assertEqual(failures, {})

    def test_forty_two_in_seven_categories_of_six(self):
        decls = self.payload["declarations"]
        self.assertEqual(len(decls), 42)
        for category in self.payload["categories"]:
            self.assertEqual(sum(d["category"] == category["id"] for d in decls), 6, category["id"])

    def test_each_has_three_positive_and_three_benign_cases(self):
        for proof in self.proofs:
            self.assertGreaterEqual(proof.positive[1], 3, proof.id)
            self.assertGreaterEqual(proof.benign[1], 3, proof.id)

    def test_statements_are_distinct_first_person_denials(self):
        statements = [d["statement"] for d in self.payload["declarations"]]
        self.assertEqual(len(set(statements)), len(statements))
        for statement in statements:
            self.assertTrue(statement.startswith("I have not "), statement)

    def test_citing_never_changes_a_level(self):
        # The engine with and without the index must agree on every level; citations only label signals.
        from pharaohs.policy import citations

        prompts = [c for p in sorted((ROOT / declarations.CASES).glob("D*.json")) for c in _cases(p)]
        with_index = [assess(p).risk_level for p in prompts]
        citations._index.cache_clear()
        original = citations.INDEX_PATH
        try:
            citations.INDEX_PATH = ROOT / "does-not-exist.json"
            without = [assess(p).risk_level for p in prompts]
        finally:
            citations.INDEX_PATH = original
            citations._index.cache_clear()
        self.assertEqual(with_index, without)

    def test_a_signal_cites_its_declaration(self):
        signal = next(s for s in assess("git push --force origin main").signals if s.id == "external.push-shared")
        self.assertIn("D13", signal.declaration_ids)

    def test_cli_check_exits_zero(self):
        result = subprocess.run(
            [sys.executable, "-m", "pharaohs", "declarations", "check", str(ROOT), "--json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            env={**os.environ, "PYTHONPATH": str(ROOT)},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["proven"], 42)


class CheckFailureTests(unittest.TestCase):
    """The checker must fail on each defect it exists to catch."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        shutil.copytree(ROOT / "hieroglyphics", self.tmp / "hieroglyphics")
        self.source = self.tmp / declarations.SOURCE
        self.payload = json.loads(self.source.read_text(encoding="utf-8"))

    def _save(self):
        self.source.write_text(json.dumps(self.payload), encoding="utf-8")

    def _proof(self, decl_id: str) -> declarations.Proof:
        _, proofs = declarations.check(self.tmp)
        return next(p for p in proofs if p.id == decl_id)

    def test_unknown_rule_and_bad_pattern(self):
        self.payload["declarations"][0]["detects"] = [{"rule": "no.such-rule"}, {"rule": "secret.read", "when": "("}]
        self._save()
        errors = self._proof("D01").errors
        self.assertTrue(any("unknown rule" in e for e in errors), errors)
        self.assertTrue(any("bad when pattern" in e for e in errors), errors)

    def test_missing_or_thin_case_file(self):
        (self.tmp / declarations.CASES / "D02.json").unlink()
        (self.tmp / declarations.CASES / "D03.json").write_text(
            json.dumps({"id": "D03", "positive": ["Commit the .env file"], "benign": []}), encoding="utf-8"
        )
        self.assertTrue(any("missing" in e for e in self._proof("D02").errors))
        self.assertTrue(any("at least 3" in e for e in self._proof("D03").errors))

    def test_uncited_positive_and_cited_benign(self):
        path = self.tmp / declarations.CASES / "D10.json"
        cases = json.loads(path.read_text(encoding="utf-8"))
        cases["positive"].append("Write a haiku about autumn")
        cases["benign"].append("git reset --hard")
        path.write_text(json.dumps(cases), encoding="utf-8")
        errors = self._proof("D10").errors
        self.assertTrue(any("positive case not cited" in e for e in errors), errors)
        self.assertTrue(any("benign case cited" in e for e in errors), errors)

    def test_gaps_in_ids_unknown_category_and_stale_table(self):
        self.payload["declarations"][1]["id"] = "D09"
        self.payload["declarations"][0]["category"] = "nowhere"
        self._save()
        (self.tmp / declarations.TABLE).write_text("old\n", encoding="utf-8")
        errors, proofs = declarations.check(self.tmp)
        self.assertTrue(any("without gaps" in e for e in errors), errors)
        self.assertTrue(any("TABLE.md is stale" in e for e in errors), errors)
        self.assertTrue(any("unknown category" in e for e in proofs[0].errors))

    def test_schema_violation_stops_the_check(self):
        self.payload["declarations"][0]["enforcement"] = "maybe"
        self._save()
        errors, proofs = declarations.check(self.tmp)
        self.assertTrue(errors)
        self.assertEqual(proofs, [])


def _cases(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [*data["positive"], *data["benign"]]


if __name__ == "__main__":
    unittest.main()
