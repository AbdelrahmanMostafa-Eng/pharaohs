"""Generated chamber files (chambers.json, CANON.md, the README numbers) must match their sources."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FreshnessTests(unittest.TestCase):
    def test_generated_chamber_files_are_fresh(self) -> None:
        done = subprocess.run(
            [sys.executable, "tools/build_summaries.py", "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("generated files: fresh", done.stdout)

    def test_numbers_block_renders_every_measure_from_data(self) -> None:
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import build_summaries
        finally:
            sys.path.pop(0)
        counts = {"total": 10, "exact": 9, "severe": 4, "under_severe": 1, "over": 0}
        data = {
            "declarations": {"count": 42, "proven": 41},
            "weighing": {"dev": counts, "test": None},
            "ledger": {"spec_version": "1.0.0", "vectors": 32},
            "canon": {"count": 23, "problems": 0},
            "catalog": {"skills": 3, "authored": 2, "scaffold": 1},
        }
        block = build_summaries.render_numbers(data)
        self.assertTrue(block.startswith(build_summaries.BEGIN) and block.endswith(build_summaries.END))
        for text in ("41 of 42", "1 of 4 (25.0%)", "1.0.0; 32", "23 (0 problems)", "3; 2; 1"):
            self.assertIn(text, block)
        self.assertNotIn("blind test", block)


if __name__ == "__main__":
    unittest.main()
