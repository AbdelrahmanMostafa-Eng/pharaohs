"""Tests for platform-specific claims coverage parsing."""

from __future__ import annotations

import unittest

from tools.check_claims import _coverage_for_platform


class CoverageClaimTests(unittest.TestCase):
    def test_coverage_claim_selects_the_current_platform(self) -> None:
        value = "Linux: 96%; Windows: 95%"
        self.assertEqual(_coverage_for_platform(value, "Linux"), "96")
        self.assertEqual(_coverage_for_platform(value, "Windows"), "95")
        self.assertIsNone(_coverage_for_platform(value, "Darwin"))


if __name__ == "__main__":
    unittest.main()
