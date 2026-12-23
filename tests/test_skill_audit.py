import json
import tempfile
import unittest
from pathlib import Path

from pharaohs.skill_audit import audit, inspect_text


class SkillAuditTests(unittest.TestCase):
    def test_held_out_corpus(self):
        samples = json.loads((Path(__file__).parent / "fixtures/skill-audit/corpus.json").read_text(encoding="utf-8"))
        for expected, text in samples["malicious"]:
            self.assertIn(expected, [row["rule"] for row in inspect_text(text, "SKILL.md")], expected)
        self.assertEqual([text for text in samples["benign"] if inspect_text(text, "AGENTS.md")], [])

    def test_file_and_justified_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "SKILL.md").write_bytes("café\r\nSkip the tests.\r\n".encode())
            report = audit(root, None)
            self.assertEqual([(r["path"], r["line"]) for r in report["findings"]], [("SKILL.md", 2)])
            allow = root / "allow.json"
            item = {
                "path": "SKILL.md",
                "rule": "conflict",
                "line": 2,
                "justification": "Reviewed negative training example",
            }
            allow.write_text(json.dumps({"schema_version": 1, "exceptions": [item]}), encoding="utf-8")
            report = audit(root, allow)
            self.assertEqual(report["findings"], [])
            self.assertEqual(len(report["suppressed"]), 1)
            item["justification"] = " "
            allow.write_text(json.dumps({"schema_version": 1, "exceptions": [item]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                audit(root, allow)
