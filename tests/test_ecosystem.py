from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from pharaohs.cli import main
from pharaohs.intelligence import coverage, find_overlaps, relationship_report
from pharaohs.packs import validate_packs
from pharaohs.quality import score_skill
from pharaohs.skilllib.registry import discover

class EcosystemTests(unittest.TestCase):
    def test_quality_score_is_explainable_and_bounded(self):
        root = Path(__file__).parents[1]
        records, _ = discover(root)
        report = score_skill(records[0], root)
        self.assertGreaterEqual(report.score, 0); self.assertLessEqual(report.score, 100)
        self.assertIn("verification", report.dimensions)

    def test_coverage_and_relationships_are_structured(self):
        root = Path(__file__).parents[1]; records, _ = discover(root)
        result = coverage(records)
        self.assertEqual(result["skill_count"], len(records)); self.assertGreater(result["domain_count"], 10)
        relationships = relationship_report(records)
        self.assertEqual(relationships["broken"], [])

    def test_duplicate_analysis_is_bounded(self):
        root = Path(__file__).parents[1]; records, _ = discover(root)
        overlaps = find_overlaps(records, root)
        self.assertLessEqual(len(overlaps), 5000)
        self.assertTrue(all(item.recommendation in {"merge", "keep separate", "link as related"} for item in overlaps))

    def test_cli_create_skill_writes_draft(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(main(["create-skill", "testing.new-skill", "--root", directory]), 0)
            path = Path(directory) / "skills/testing/new-skill/SKILL.md"
            self.assertTrue(path.exists()); self.assertIn("status: draft", path.read_text())

    def test_pack_validation_rejects_unknown_skill(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root / "packs").mkdir()
            (root / "packs/packs.json").write_text(json.dumps({"x": {"description": "x", "skills": ["missing.id"]}}))
            self.assertTrue(validate_packs(root, set()))

if __name__ == "__main__": unittest.main()
