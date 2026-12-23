import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from pharaohs.cli import main
from pharaohs.evaluation import load_scenarios
from pharaohs.policy import assess
from pharaohs.project_policy import apply_policy, builtin_packs, check, load_policy, set_pack


class PolicyCommandTests(unittest.TestCase):
    def command(self, *args):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(main(list(args)), 0)
        return stream.getvalue()

    def test_pack_preview_and_explanation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "old.toml").write_text("", encoding="utf-8")
            (root / "new.toml").write_text('packs = ["payments"]', encoding="utf-8")
            (root / "tasks.json").write_text(
                json.dumps({"schema_version": 1, "tasks": ["Read settlement_batch"]}), encoding="utf-8"
            )

            def invoke(*argv):
                return check(json.loads(self.command(*argv, "--root", directory, "--json")), "policy-command")["result"]

            self.assertIn("payments", invoke("pack", "list")["available"])
            self.assertEqual(invoke("pack", "validate", "payments")["passed"], 2)
            self.assertEqual(invoke("policy", "check", "--file", "new.toml")["packs"], ["payments"])
            diff = invoke("policy", "diff", "old.toml", "new.toml", "--tasks", "tasks.json")
            self.assertEqual((diff["tasks"][0]["before"], diff["tasks"][0]["after"]), ("low", "high"))
            invoke("pack", "enable", "payments")
            explanation = invoke("policy", "explain", "Read settlement_batch")
            self.assertEqual(explanation["signals"][-1]["category"], "pack payments")
            with contextlib.chdir(root):
                self.assertIn("pack payments", self.command("assess", "Read settlement_batch", "--explain"))
                self.assertEqual(json.loads(self.command("route", "Read settlement_batch"))["effective_risk"], "high")
            invoke("pack", "disable", "payments")
            self.assertEqual(invoke("pack", "list")["enabled"], [])

    def test_shipped_packs_preserve_evaluation_levels(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in builtin_packs():
                set_pack(root, name, True)
            policy = load_policy(root / "pharaohs.toml")
            for filename in ("scenarios.json", "policy/dev.json", "policy/probes.json"):
                for case in load_scenarios(repo / "evaluation" / filename):
                    base = assess(case.prompt)
                    self.assertEqual(apply_policy(case.prompt, base, policy).risk_level, base.risk_level, case.id)
