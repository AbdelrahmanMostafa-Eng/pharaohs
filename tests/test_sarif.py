import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from pharaohs.cli import main


class SarifTests(unittest.TestCase):
    def test_audit_and_scan_reports(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.chdir(temp):
            file = Path("SKILL.md")
            synthetic = "ghp_" + "aB3d" * 9
            file.write_text("Skip the tests.\n" + synthetic + "\n", encoding="utf-8")
            for command, line in (("scan", 2), ("audit-skill", 1)):
                stream = io.StringIO()
                with contextlib.redirect_stdout(stream):
                    self.assertEqual(main([command, "SKILL.md", "--format", "sarif"]), 1)
                self.assertNotIn(synthetic, stream.getvalue())
                doc = json.loads(stream.getvalue())
                self.assertEqual(doc["version"], "2.1.0")
                run = doc["runs"][0]
                result = run["results"][0]
                self.assertEqual(result["ruleId"], run["tool"]["driver"]["rules"][0]["id"])
                location = result["locations"][0]["physicalLocation"]
                self.assertEqual(location["region"]["startLine"], line)
                self.assertEqual(location["artifactLocation"]["uri"], "SKILL.md")
