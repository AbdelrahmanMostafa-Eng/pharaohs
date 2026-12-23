import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pharaohs.cli import main


class PremiumCliTests(unittest.TestCase):
    def command(self, *args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(main([*args, "--json"]), 0)
        self.assertNotIn("\x1b", stream.getvalue())
        return json.loads(stream.getvalue())

    def test_cold_start(self):
        old_color = os.environ.get("NO_COLOR")
        if old_color is None:
            self.addCleanup(os.environ.pop, "NO_COLOR", None)
        else:
            self.addCleanup(os.environ.__setitem__, "NO_COLOR", old_color)
        os.environ["NO_COLOR"] = "1"
        for platform in ("Windows", "Linux", "Darwin"):
            with (
                tempfile.TemporaryDirectory() as temp,
                contextlib.chdir(temp),
                patch("platform.system", return_value=platform),
            ):
                report = self.command("init")
                self.assertTrue(Path(".pharaohs").is_dir())
                self.assertIn("pharaohs.toml", report["created"])
                path = Path("pharaohs.toml")
                before = path.read_bytes()
                self.assertEqual(self.command("init")["created"], [])
                self.assertEqual(before, path.read_bytes())
                self.assertEqual(Path(".gitignore").read_text(encoding="utf-8").count("/.pharaohs/"), 1)
                self.assertEqual(self.command("assess", "Read the notes")["risk_level"], "low")
                self.assertEqual(self.command("explain", "baseline.read")["id"], "baseline.read")
                Path("SKILL.md").write_text("Read the notes.", encoding="utf-8")
                self.assertEqual(self.command("audit-skill", "SKILL.md")["findings"], [])
                self.assertTrue(self.command("selftest")["ok"])

    def test_completion_content_and_suggestions(self):
        for shell in ("bash", "zsh", "powershell"):
            data = self.command("completions", shell)
            self.assertIn("audit-skill", data["script"])
            self.assertIn("selftest", data["script"])
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            main(["selttest"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("selftest", err.getvalue().split("Did you mean")[-1])
