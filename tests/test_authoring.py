import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from pharaohs.cli import main

ROOT = Path(__file__).resolve().parents[1]


class AuthoringTests(unittest.TestCase):
    def invoke(self, args, code=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([*args, "--json"]), code)
        return json.loads(output.getvalue())

    def test_scaffold_and_completed_sample(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = self.invoke(["skill", "new", "analysis/review", "--root", temp])
            target = root / data["files"][0]
            review = ["skill", "check", str(target), "--root", temp]
            self.assertFalse(self.invoke(review, 1)["eligible"])
            original = target.read_bytes()
            self.assertEqual(
                self.invoke(["skill", "promote", "--dry-run", str(target), "--root", temp], 1)["eligible"], False
            )
            self.assertEqual(original, target.read_bytes())
        completed = ROOT / "skills/software-engineering/systematic-debugging/SKILL.md"
        self.assertTrue(self.invoke(["skill", "check", str(completed), "--root", str(ROOT)])["eligible"])

    def test_identical_bodies_form_one_cluster(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for slug in ["one", "two", "three"]:
                self.invoke(["skill", "new", f"testing/{slug}", "--root", temp])
                path = root / f"skills/testing/{slug}/SKILL.md"
                meta, _ = path.read_text(encoding="utf-8").rsplit("---", 1)
                text = (
                    "Measure the amount then record the measured amount for review."
                    if slug != "three"
                    else "Collect a sample for a different experiment."
                )
                path.write_text(meta + "---\n" + text + "\n", encoding="utf-8")
            report = self.invoke(["catalog", "dedupe", "--root", temp])
            self.assertEqual(report["clusters"], [{"count": 2, "examples": ["testing.one", "testing.two"]}])
