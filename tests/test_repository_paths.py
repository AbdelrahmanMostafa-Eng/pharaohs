"""Paths that work on Windows, macOS and Linux (plan decision D17)."""

from __future__ import annotations

import subprocess
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parents[1]
MAX_PATH = 160  # repository-relative; leaves room under Windows' 260-character limit for a checkout folder
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def _tracked() -> list[str]:
    listed = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        check=True,
    )
    return [name for name in listed.stdout.decode("utf-8").split("\0") if name]


class RepositoryPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.paths = _tracked()

    def test_paths_are_short(self) -> None:
        self.assertEqual([p for p in self.paths if len(p) > MAX_PATH], [])

    def test_no_two_paths_differ_only_in_case(self) -> None:
        seen: dict[str, set[str]] = defaultdict(set)
        for path in self.paths:
            parts = path.split("/")
            for depth in range(1, len(parts) + 1):
                prefix = "/".join(parts[:depth])
                seen[prefix.lower()].add(prefix)
        self.assertEqual({key: names for key, names in seen.items() if len(names) > 1}, {})

    def test_names_are_portable(self) -> None:
        bad = [
            p
            for p in self.paths
            for part in p.split("/")
            if part.split(".")[0].lower() in RESERVED
            or part.endswith((" ", "."))
            or any(c in part for c in '<>:"\\|?*')
        ]
        self.assertEqual(bad, [])

    def test_no_symlinks(self) -> None:
        self.assertEqual([p for p in self.paths if (ROOT / p).is_symlink()], [])

    def test_text_files_use_lf(self) -> None:
        attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("* text=auto eol=lf", attributes)
        crlf = [
            p
            for p in self.paths
            if p.endswith((".py", ".md", ".json", ".toml"))
            and (ROOT / p).is_file()
            and b"\r\n" in (ROOT / p).read_bytes()
        ]
        self.assertEqual(crlf, [])


if __name__ == "__main__":
    unittest.main()
