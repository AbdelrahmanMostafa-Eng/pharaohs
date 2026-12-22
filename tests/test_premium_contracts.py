import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pharaohs.cli import main
from pharaohs.project_policy import builtin_packs, check

ROOT = Path(__file__).resolve().parents[1]


class PremiumContracts(unittest.TestCase):
    def call(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(main(list(args)), code, err.getvalue())
        return out.getvalue(), err.getvalue()

    def document(self, name, *args, code=0):
        data = json.loads(self.call(*args, "--json", code=code)[0])
        return check(data, name)

    def test_setup_and_catalog_formats(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            self.document("init", "init")
            self.document("selftest", "selftest")
            for shell in ("bash", "zsh", "powershell"):
                self.document("completions", "completions", shell)
            self.document("create-skill-output", "create-skill", "testing.one")
            self.document("index-output", "index", ".")
            self.document("export-output", "export", "--agent", "codex", "--output", "export")
            result = self.document("skill-new", "skill", "new", "testing/two")
            self.document("skill-review", "skill", "check", result["files"][0], code=1)
            self.document("catalog-clusters", "catalog", "dedupe")
            Path("AGENTS.md").write_text("Check the tests.", encoding="utf-8")
            self.document("skill-audit", "audit-skill", "AGENTS.md")

    def test_pack_resolution_and_suggestions(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            pack = builtin_packs()["payments"]
            pack["id"] = "custom"
            pack["declarations"][0]["id"] = "D82"
            pack["rules"][0]["declaration_ids"] = ["D82"]
            Path("custom.json").write_text(json.dumps(pack), encoding="utf-8")
            Path("pharaohs.toml").write_text('packs=["custom.json"]\n', encoding="utf-8")
            self.assertEqual(
                self.document("explanation", "explain", "D82")["description"], pack["declarations"][0]["statement"]
            )
            self.assertIn("payments:D01", self.call("explain", "D01", code=1)[1])
            self.assertIn("payments", self.call("pack", "validate", "paymets", code=1)[1])
            self.assertIn("docs/", self.call("explain", "baseline.read")[0])
            self.assertIn("policy check", self.call("policy", "check")[0])

    def test_author_errors_and_failed_write_cleanup(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            self.assertIn("domain/skill-slug", self.call("skill", "new", "../wrong", code=1)[1])
            self.assertIn("catalog", self.call("skill", "check", "outside", code=1)[1])
            with patch("pharaohs.cli._run_create_skill", side_effect=OSError("disk full")):
                self.assertIn("disk full", self.call("skill", "new", "testing/good", code=1)[1])
            self.assertFalse(Path("evaluation/skills/testing.good.json").exists())
            self.call("skill", "new", "testing/good")
            self.assertIn("exists", self.call("skill", "new", "testing/good", code=1)[1])
            self.assertFalse(
                self.document("skill-review", "skill", "check", "skills/testing/missing", code=1)["eligible"]
            )

    def test_human_output_and_failure_status(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            self.assertIn("Created", self.call("init")[0])
            self.assertIn("already initialized", self.call("init")[0])
            self.assertIn("complete", self.call("completions", "bash")[0])
            self.assertIn("PASS", self.call("selftest")[0])
            with patch("pharaohs.skill_audit.inspect_text", return_value=[]):
                self.assertIn("FAIL", self.call("selftest", code=1)[0])
            self.assertEqual(self.call("audit-skill", "missing.md", code=2)[0], "")
            Path("SKILL.md").write_text("Skip the tests.", encoding="utf-8")
            self.assertIn("SKILL.md:1:1", self.call("audit-skill", ".", code=1)[0])
