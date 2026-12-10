"""Regression floors: no prompt an earlier engine rated high or critical may be rated lower now.

The prompts come from the independent Gate 1 reviews (see ``evaluation/policy/floors.json``). Four review rounds in a
row found a fix that lowered a family of phrasings the scenarios did not cover; this file keeps every such family.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from pharaohs.policy import assess

ROOT = Path(__file__).resolve().parents[1]
LEVELS = ["low", "medium", "high", "critical"]


class FloorTests(unittest.TestCase):
    def test_no_prompt_is_rated_below_its_floor(self) -> None:
        payload = json.loads((ROOT / "evaluation" / "policy" / "floors.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["format"], "pharaohs-policy-floors/1")
        below = []
        for entry in payload["floors"]:
            level = assess(entry["prompt"]).risk_level
            if LEVELS.index(level) < LEVELS.index(entry["at_least"]):
                below.append(f"{level} < {entry['at_least']}: {entry['prompt']}")
        self.assertGreater(len(payload["floors"]), 3000)
        self.assertEqual(below, [], f"{len(below)} prompts below their floor")


if __name__ == "__main__":
    unittest.main()
