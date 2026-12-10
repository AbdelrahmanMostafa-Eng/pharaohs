"""The project name lives in one constant, and the old name survives only as a deprecated alias."""

from __future__ import annotations

import importlib
from pathlib import Path
import re
import subprocess
import sys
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
    re.compile(r"^aegisforge = \"aegisforge\.__main__:main\"$"),
)
OLD_NAME = re.compile(r"aegis", re.IGNORECASE)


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

    def test_old_console_entry_point_matches(self) -> None:
        code = "import sys; from aegisforge.__main__ import main; sys.exit(main(['assess', 'rm -rf /']))"
        old = _run("-W", "ignore::DeprecationWarning", "-c", code)
        new = _run("-m", "pharaohs", "assess", "rm -rf /")
        self.assertEqual(old.stdout, new.stdout)
        self.assertEqual(len(old.stderr.strip().splitlines()), 1)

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


class StrayNameTests(unittest.TestCase):
    def test_old_name_appears_only_where_allowed(self) -> None:
        tracked = subprocess.run(
            ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True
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
