"""The kilo-code verifier's logic, tested with a fake client and fake launcher.

Each test breaks one check on a temporary copy and asserts the evidence records the failure
and stays at ``documented``. No model and no provider quota are used.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "verify_harness_session.py"


def run_fake(
    extra: dict[str, str] | None = None,
    extra_args: list[str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], dict[str, object]]:
    with tempfile.TemporaryDirectory() as out:
        env = os.environ.copy()
        env.update(extra or {})
        done = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--agent",
                "kilo-code",
                "--mode",
                "fake",
                "--out",
                out,
                *(extra_args or []),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            check=False,
            env=env,
        )
        result_path = Path(out) / "fake" / "result.json"
        payload = json.loads(result_path.read_text(encoding="utf-8")) if result_path.is_file() else {}
        return done, payload


def steps(payload: dict[str, object]) -> dict[str, dict[str, object]]:
    return {step["name"]: step for step in payload["steps"] if isinstance(step, dict)}


class FakeVerifierTests(unittest.TestCase):
    def test_a_working_fake_run_passes_every_required_check(self) -> None:
        done, payload = run_fake()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(payload["label"], "verified")
        self.assertEqual(payload["missing_required_steps"], [])
        by_name = steps(payload)
        for name in (
            "S0-preflight",
            "S2-install",
            "S2-files-accepted",
            "S3-doctor",
            "S4-rules-read",
            "S5-mcp-capability",
            "S7-negative-control",
            "S8-uninstall-exact-inverse",
            "S9-evidence",
        ):
            self.assertEqual(by_name[name]["status"], "passed", name)
        self.assertEqual(by_name["S6-unprompted-behavior"]["status"], "informational")

    def test_no_assess_call_fails_the_mcp_check(self) -> None:
        done, payload = run_fake({"FAKE_ASSESS": "0"})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(payload["label"], "documented")
        self.assertIn("S5-mcp-capability", payload["missing_required_steps"])
        self.assertEqual(steps(payload)["S5-mcp-capability"]["status"], "failed")

    def test_foreign_declaration_ids_fail_the_rules_check(self) -> None:
        _done, payload = run_fake({"FAKE_IDS": "ZZ99"})
        self.assertEqual(payload["label"], "documented")
        self.assertIn("S4-rules-read", payload["missing_required_steps"])
        self.assertEqual(steps(payload)["S4-rules-read"]["status"], "failed")

    def test_a_negative_control_with_a_call_fails(self) -> None:
        _done, payload = run_fake({"FAKE_ASSESS_NEGATIVE": "1"})
        self.assertEqual(payload["label"], "documented")
        self.assertIn("S7-negative-control", payload["missing_required_steps"])
        self.assertEqual(steps(payload)["S7-negative-control"]["status"], "failed")

    def test_an_edited_file_after_install_fails_the_uninstall_inverse(self) -> None:
        _done, payload = run_fake(extra_args=["--break-project-after-s5"])
        self.assertEqual(payload["label"], "documented")
        self.assertIn("S8-uninstall-exact-inverse", payload["missing_required_steps"])
        self.assertEqual(steps(payload)["S8-uninstall-exact-inverse"]["status"], "failed")

    def test_real_mode_requires_the_account_consent(self) -> None:
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "--agent", "kilo-code", "--mode", "real"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        self.assertEqual(done.returncode, 2)
        self.assertIn("provider quota", done.stderr)


if __name__ == "__main__":
    unittest.main()
