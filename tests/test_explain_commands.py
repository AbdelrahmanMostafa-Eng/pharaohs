import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from test_cli import VALID_SKILL

from pharaohs.cli import main
from pharaohs.project_policy import check

ROOT = Path(__file__).resolve().parents[1]


class ExplainCommandTests(unittest.TestCase):
    def output(self, *args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(main(list(args)), 0)
        return json.loads(stream.getvalue())

    def test_assessment_golden(self):
        cases = json.loads((ROOT / "tests/golden/assessment-explanations.json").read_text(encoding="utf-8"))
        for case in cases:
            output = self.output("assess", case["task"], "--trace-json")
            check(output, "assessment-trace")
            self.assertEqual(output, case["output"])

    def test_route_and_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            for slug in ("example-skill", "other-skill"):
                path = Path(temp, "skills/testing", slug, "SKILL.md")
                path.parent.mkdir(parents=True)
                path.write_text(VALID_SKILL.replace("example-skill", slug), encoding="utf-8")
            trace = self.output(
                "route", "Perform an example testing task", "--limit", "1", "--root", temp, "--explain", "--json"
            )
            check(trace, "route-trace")
            expected = json.loads((ROOT / "tests/golden/route-explanation.json").read_text(encoding="utf-8"))
            self.assertEqual(trace, expected)
        for identifier in ("baseline.read", "payments:D01", "_core.task-framing"):
            item = self.output("explain", identifier, "--root", str(ROOT), "--json")
            check(item, "explanation")
            self.assertEqual(item["id"], identifier)
            self.assertTrue(item["description"] and item["docs"])
