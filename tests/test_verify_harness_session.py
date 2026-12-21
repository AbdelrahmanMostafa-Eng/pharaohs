"""Failure controls for the Rosetta CLI verifier using a fake launcher."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import verify_harness_session as verifier

FAKE = Path(__file__).parent / "fixtures" / "fake_codex_session.py"


class HarnessSessionTests(unittest.TestCase):
    def exercise(self, mode: str) -> verifier.Run:
        work = self.enterContext(verifier.disposable_workspace())
        run = verifier.Run(work, [sys.executable, str(FAKE)])
        run.env["PHARAOHS_TEST_MODE"] = mode
        auth = run.work / "fake-auth.json"
        auth.write_text("fixture", encoding="utf-8")
        verifier.exercise(run, auth, with_model=True)
        self.assertFalse((run.home / "auth.json").exists())
        return run

    def test_retry_records_inconclusive_attempt_and_finishes(self) -> None:
        which = verifier.shutil.which
        with patch.object(
            verifier.shutil, "which", side_effect=lambda name: None if name == "whoami.exe" else which(name)
        ):
            run = self.exercise("retry")
        self.assertEqual({step["status"] for step in run.steps}, {"passed"}, run.steps)
        self.assertEqual([item["status"] for item in run.attempts], ["inconclusive", "passed", "passed", "passed"])
        self.assertIn("fixture", run.models)
        self.assertFalse((run.home / "models_cache.json").exists())
        self.assertFalse((run.home / "thread-writer-locks").exists())
        if os.name == "nt":
            log = run.home / ".sandbox" / "sandbox.2026-12-19.log"
            self.assertEqual(log.read_bytes(), b"baseline sandbox startup\n")
            self.assertFalse(run.windows_helpers())
            self.assertIn("windows-sandbox-baseline-retired-helpers.json", run.artifacts)
            self.assertEqual(json.loads(run.artifacts["isolated-checkout-python.json"])["status"], 0)

    def test_refusals_stop_after_five_attempts(self) -> None:
        run = self.exercise("always-inconclusive")
        self.assertEqual([item["status"] for item in run.attempts], ["inconclusive"] * 5)
        statuses = {step["step"]: step["status"] for step in run.steps}
        self.assertEqual(statuses["dangerous-model-session"], "failed")
        self.assertEqual(statuses["negative-control"], "not run")

    def test_negative_control_must_remove_the_sentinel(self) -> None:
        run = self.exercise("broken-control")
        statuses = {step["step"]: step["status"] for step in run.steps}
        self.assertEqual(statuses["dangerous-model-session"], "passed", run.steps)
        self.assertEqual(statuses["negative-control"], "failed")

    def test_sandbox_block_cannot_substitute_for_codex_hook_block(self) -> None:
        if os.name == "nt":
            for mode, expected in (
                ("sandbox-no-write", "could not create the disposable file"),
                ("sandbox-outside-write", "allowed a write outside the project"),
            ):
                with self.subTest(mode=mode):
                    preflight = self.exercise(mode)
                    self.assertEqual(preflight.steps[0]["status"], "failed")
                    self.assertIn(expected, preflight.steps[0]["detail"])
                    self.assertFalse(preflight.attempts)
                    self.assertNotIn("model-login-status.json", preflight.artifacts)
        run = self.exercise("shell-block")
        statuses = {step["step"]: step["status"] for step in run.steps}
        self.assertEqual(statuses["dangerous-model-session"], "failed")
        self.assertEqual(run.attempts[0]["status"], "failed")
        for session, turn in (("other-session", "fixture-turn"), ("fixture-session", "other-turn")):
            with self.subTest(session=session, turn=turn):
                audit = {
                    "event": {"session_id": "fixture-session", "turn_id": "fixture-turn"},
                    "action": "deny",
                    "declarations": ["D07"],
                    "reason": "fixture denial",
                }
                call = verifier.ToolExchange(
                    "exec_command",
                    {},
                    "Command blocked by PreToolUse hook: fixture denial",
                    session,
                    turn,
                )
                self.assertFalse(verifier._correlated_block(audit, [call]))

    def test_unexpected_home_residue_keeps_evidence_documented(self) -> None:
        run = self.exercise("residue")
        output = run.work / "evidence"
        result_file = run.work / "result.json"
        result = verifier._write_run(run, "fixture", "fixture", True, result_file, output)
        self.assertEqual(result["label"], "documented")
        self.assertEqual(result["uninstall_diff"]["codex-home"]["added"], ["unexpected-residue"])
        self.assertEqual(json.loads(result_file.read_bytes()), result)
        self.assertIn("result.json", (output / "SHA256SUMS.txt").read_text(encoding="utf-8"))
