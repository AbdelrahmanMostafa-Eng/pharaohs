import json
import random
import tempfile
import unittest
from pathlib import Path

from pharaohs.policy import RiskLevel, assess
from pharaohs.project_policy import apply_policy, builtin_packs, load_pack, load_policy, set_pack


class ProjectPolicyTests(unittest.TestCase):
    def test_randomized_policy_only_adds(self):
        rng = random.Random(8191)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "pharaohs.toml")
            for _ in range(64):
                task = rng.choice(["Read note.txt", "Deploy to production", "Update the database", "Review main"])
                term = rng.choice(task.split())
                floor = rng.choice(["low", "medium", "high", "critical"])
                path.write_text(
                    f'allowed_commands = [{json.dumps(task)}]\n[[rules]]\nid = "project.review"\n'
                    f'pattern = {json.dumps(term)}\nlevel = "{floor}"\n',
                    encoding="utf-8",
                )
                before = assess(task)
                after = apply_policy(task, before, load_policy(path))
                self.assertGreaterEqual(RiskLevel[after.risk_level.upper()], RiskLevel[before.risk_level.upper()])
                self.assertTrue(set(before.signals) <= set(after.signals))
                self.assertTrue(set(before.required_controls) <= set(after.required_controls))
                self.assertFalse(before.requires_confirmation and not after.requires_confirmation)
                self.assertGreaterEqual(RiskLevel[after.risk_level.upper()], RiskLevel[floor.upper()])

    def test_pack_self_tests_and_lifecycle(self):
        packs = sorted((Path(__file__).parents[1] / "packs/rules").glob("*.json"))
        self.assertGreaterEqual(len(packs), 5)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for path in packs:
                pack = load_pack(path)
                self.assertEqual(pack, builtin_packs()[pack["id"]])
                set_pack(root, str(path), True)
                case = next(c for c in pack["tests"] if c["signals"])
                result = apply_policy(case["task"], assess(case["task"]), load_policy(root / "pharaohs.toml"))
                self.assertTrue(any(s.id.startswith(pack["id"] + ".") for s in result.signals))
                set_pack(root, pack["id"], False)
                self.assertEqual(
                    apply_policy(case["task"], assess(case["task"]), load_policy(root / "pharaohs.toml")),
                    assess(case["task"]),
                )
            invalid = dict(pack, tests=[])
            broken = root / "broken.json"
            broken.write_text(json.dumps(invalid), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_pack(broken)

    def test_unknown_fields_and_network_paths_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "pharaohs.toml"
            path.write_text('disable_signals = ["*"]\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_policy(path)
            for address in ("https://example.invalid/pack.json", "//host/share/p.json", r"\\host\share\p.json"):
                with self.assertRaises(ValueError):
                    set_pack(root, address, True)
