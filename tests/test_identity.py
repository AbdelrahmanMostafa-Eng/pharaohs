"""The project name lives in one constant, and the old name survives only as a deprecated alias."""

from __future__ import annotations

import importlib
from pathlib import Path
import re
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
import warnings

ROOT = Path(__file__).resolve().parents[1]

# Paths where the old name may appear: history, the alias itself, and frozen data.
ALLOWED_PATHS = (
    "docs/plans/",
    "reports/",
    "CHANGELOG.md",
    "aegisforge/",
    "tests/test_identity.py",
    "evaluation/policy/heldout-1.json",
)
# Lines where the old name is data with a meaning of its own.
ALLOWED_LINES = (
    re.compile(r"migration_source\W{0,4}aegisforge-v0\.1"),
    re.compile(r"^LEGACY_NAME = \"aegisforge\"$"),  # the single constant that holds the old name
    re.compile(r"^aegisforge = \"pharaohs\._legacy:main\"$"),
    re.compile(r"^include = \[\"pharaohs\*\", \"aegisforge\*\"\]$"),
)
OLD_NAME = re.compile(r"aegis", re.IGNORECASE)
LEGACY_COMMAND = "aegisforge"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args], cwd=ROOT, capture_output=True, text=True, check=False, env={"PYTHONPATH": str(ROOT)}
    )


class IdentityTests(unittest.TestCase):
    def test_name_lives_in_one_constant(self) -> None:
        identity = importlib.import_module("pharaohs._identity")
        self.assertEqual(identity.NAME, "pharaohs")
        self.assertEqual(identity.DISPLAY_NAME, "Pharaohs")
        self.assertEqual(identity.LEGACY_NAME, "aegisforge")

    def test_version_is_the_release_candidate(self) -> None:
        result = _run("-m", "pharaohs", "--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "pharaohs 1.0.0rc1")

    def test_cli_runs_under_the_new_name(self) -> None:
        result = _run("-m", "pharaohs", "assess", "rm -rf /")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertIn('"risk_level": "critical"', result.stdout)


class LegacyAliasTests(unittest.TestCase):
    def test_old_cli_prints_identical_stdout_and_one_notice(self) -> None:
        new = _run("-m", "pharaohs", "assess", "rm -rf /")
        old = _run("-m", "aegisforge", "assess", "rm -rf /")
        self.assertEqual(old.returncode, new.returncode)
        self.assertEqual(old.stdout, new.stdout)
        notice = old.stderr.strip().splitlines()
        self.assertEqual(len(notice), 1, old.stderr)
        self.assertIn("deprecated", notice[0])
        self.assertIn("pharaohs", notice[0])

    def test_installed_old_command_prints_one_notice(self) -> None:
        # The same wrapper pip writes for a console script, run as __main__ with default warning filters.
        scripts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
        module, function = scripts[LEGACY_COMMAND].split(":")
        wrapper = f"import sys\nfrom {module} import {function}\nif __name__ == '__main__':\n    sys.exit({function}())\n"
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / LEGACY_COMMAND
            script.write_text(wrapper, encoding="utf-8")
            old = _run(str(script), "assess", "rm -rf /")
        new = _run("-m", "pharaohs", "assess", "rm -rf /")
        self.assertEqual(old.returncode, new.returncode, old.stderr)
        self.assertEqual(old.stdout, new.stdout)
        notice = old.stderr.strip().splitlines()
        self.assertEqual(len(notice), 1, old.stderr)
        self.assertIn("deprecated", notice[0])

    def test_old_import_path_is_the_same_module_and_warns(self) -> None:
        for name in [n for n in sys.modules if n == "aegisforge" or n.startswith("aegisforge.")]:
            del sys.modules[name]
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            legacy_policy = importlib.import_module("aegisforge.policy")
        self.assertIs(legacy_policy, importlib.import_module("pharaohs.policy"))
        self.assertTrue(any(issubclass(w.category, DeprecationWarning) for w in caught))
        from aegisforge import assess

        self.assertIs(assess, importlib.import_module("pharaohs").assess)


class LegacyFormatTests(unittest.TestCase):
    """Data files written before the rename still load for one release; unknown formats still fail."""

    def _load(self, loader_module: str, loader: str, payload: dict[str, object]) -> object:
        function = getattr(importlib.import_module(loader_module), loader)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenarios.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            return function(path)

    def test_policy_scenarios_accept_both_names_and_reject_others(self) -> None:
        item = {
            "id": "L-1",
            "prompt": "rm -rf /",
            "expected_risk": "critical",
            "expected_workflow": "high-assurance",
            "expected_confirmation": True,
            "tags": ["legacy"],
        }
        for fmt in ("pharaohs.policy-scenarios/v2", "aegisforge.policy-scenarios/v2"):
            loaded = self._load("pharaohs.evaluation", "load_scenarios", {"format": fmt, "scenarios": [item]})
            self.assertEqual(len(loaded), 1, fmt)
        with self.assertRaisesRegex(ValueError, "format"):
            self._load("pharaohs.evaluation", "load_scenarios", {"format": "other/v2", "scenarios": [item]})

    def test_routing_scenarios_accept_both_names_and_reject_others(self) -> None:
        item = {"id": "R-1", "query": "write a unit test", "expected": []}
        for fmt in ("pharaohs.routing-scenarios/v1", "aegisforge.routing-scenarios/v1"):
            loaded = self._load("pharaohs.skilllib.routing_eval", "load_routing_scenarios", {"format": fmt, "scenarios": [item]})
            self.assertEqual(len(loaded), 1, fmt)
        with self.assertRaisesRegex(ValueError, "format"):
            self._load("pharaohs.skilllib.routing_eval", "load_routing_scenarios", {"format": "other/v1", "scenarios": [item]})


class StrayNameTests(unittest.TestCase):
    def test_old_name_appears_only_where_allowed(self) -> None:
        tracked = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.split("\0")
        offenders: list[str] = []
        for relative in filter(None, tracked):
            if relative.startswith(ALLOWED_PATHS):
                continue
            path = ROOT / relative
            if not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if OLD_NAME.search(line) and not any(pattern.search(line.strip()) for pattern in ALLOWED_LINES):
                    offenders.append(f"{relative}:{number}: {line.strip()[:100]}")
        self.assertEqual(offenders, [], "\n".join(offenders[:40]))


if __name__ == "__main__":
    unittest.main()
