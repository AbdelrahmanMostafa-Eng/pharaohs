import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PremiumExamples(unittest.TestCase):
    def test_four_end_to_end_examples(self):
        result = subprocess.run(
            [sys.executable, "examples/premium/run.py", "--check"], cwd=ROOT, capture_output=True, encoding="utf-8"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout), json.loads((ROOT / "examples/premium/expected.json").read_text(encoding="utf-8"))
        )

    def test_reference_covers_actual_command_tree(self):
        from pharaohs.cli import build_parser
        from tools.cli_reference import render

        doc = (ROOT / "docs/reference/cli-generated.md").read_text(encoding="utf-8")

        # argparse wrapping and option headings can change across supported Python versions.
        def headings(text):
            return [line for line in text.splitlines() if line.startswith("## ")]

        self.assertEqual(headings(doc), headings(render(build_parser())))
        if sys.version_info[:2] == (3, 13):
            subprocess.run([sys.executable, "tools/cli_reference.py", "--check"], cwd=ROOT, check=True)
        self.assertIn("--trace-json", doc)
