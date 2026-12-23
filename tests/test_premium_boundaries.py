import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pharaohs.cli_tools import initialize
from pharaohs.explanations import assessment_trace, lookup, route_trace
from pharaohs.policy import assess
from pharaohs.project_policy import apply_policy, builtin_packs, load_policy, local_path, set_pack
from pharaohs.skill_audit import audit
from pharaohs.skilllib.disk_index import cached_index
from pharaohs.skilllib.registry import load_registry
from pharaohs.skilllib.router import Match, RouteExplanation


class PremiumBoundaries(unittest.TestCase):
    def test_protection_sources_and_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "pharaohs.toml"
            path.write_text('protected_paths=["ddl/*"]\nprotected_branches=["main"]\n', encoding="utf-8")
            data = load_policy(path)
            task = "Read ddl/item.sql on main"
            after = apply_policy(task, assess(task), data)
            self.assertEqual(after.risk_level, "high")
            self.assertEqual(
                {s.id for s in after.signals if s.category == "pharaohs.toml"},
                {"project.protected_paths.0", "project.protected_branches.0"},
            )
            reasons = assessment_trace(assess("Delete the production database"))["confirmation_reasons"]
            self.assertIn("irreversible operation", reasons)
            self.assertIn(
                "external side effects", assessment_trace(assess("Email the customer"))["confirmation_reasons"]
            )
            config = '[[rules]]\nid="pause"\nlevel="low"\nconfirm=true\npattern="notes"'
            path.write_text(config, encoding="utf-8")
            after = apply_policy("Read notes", assess("Read notes"), load_policy(path))
            self.assertIn("confirmation requested by policy", assessment_trace(after)["confirmation_reasons"])

    def test_rank_rejection_reasons(self):
        root = Path(__file__).resolve().parents[1]
        records = load_registry(root)
        scaffold = next(
            r
            for r in records
            if r.metadata.get("tier") == "scaffold" or r.metadata.get("quality", {}).get("maturity") == "scaffold"
        )
        rejected = (Match(scaffold, 1.0, (), 0.01), Match(scaffold, 1.0, (), 1.0))
        data = route_trace(RouteExplanation((), rejected, "test"), False)
        self.assertEqual(
            [r["reason"] for r in data], ["below the confidence threshold", "an authored candidate qualified"]
        )

    def test_cache_write_failure_and_uninitialized_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(cached_index(root, []))
            (root / ".pharaohs").mkdir()
            with patch("pharaohs.skilllib.disk_index.os.replace", side_effect=OSError("readonly")):
                self.assertIsNotNone(cached_index(root, []))
            self.assertEqual(list((root / ".pharaohs").iterdir()), [])

    def test_validation_and_install_race(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pack = builtin_packs()["payments"]
            file = root / "my-pack"
            file.write_text(json.dumps(pack), encoding="utf-8")
            set_pack(root, "my-pack", True)
            self.assertIn("settlement", lookup("payments.settlement", root, [])["description"].lower())
            set_pack(root, "payments", False)

            def concurrent_install(source, target):
                pack["declarations"][0]["statement"] = "another document"
                target.write_text(json.dumps(pack), encoding="utf-8")
                raise FileExistsError

            with (
                patch("pharaohs.project_policy.os.link", side_effect=concurrent_install),
                self.assertRaisesRegex(ValueError, "different pack"),
            ):
                set_pack(root, "my-pack", True)
            with patch.object(Path, "is_symlink", return_value=True), self.assertRaisesRegex(ValueError, "linked"):
                local_path(str(file))

    def test_directories_and_exception_collisions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pharaohs.toml").mkdir()
            with self.assertRaises(OSError):
                initialize(root)
            (root / "hooks").mkdir()
            (root / "hooks" / "check.ps1").write_text("Skip the tests.", encoding="utf-8")
            self.assertEqual(audit(root, None)["findings"][0]["path"], "hooks/check.ps1")
            row = {"path": "hooks/check.ps1", "rule": "conflict", "line": 1, "justification": "training"}
            allow = root / "allowed.json"
            allow.write_text(json.dumps({"schema_version": 1, "exceptions": [row, row]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unique"):
                audit(root, allow)
