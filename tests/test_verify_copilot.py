"""Offline Copilot verifier tests; these do not start model sessions or use account quota."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools import verify_copilot

ROOT = Path(__file__).resolve().parents[1]


class CopilotVerifierUnitTests(unittest.TestCase):
    def test_manifest_diff_detects_added_removed_and_changed_entries(self) -> None:
        before = {"same": {"sha256": "a"}, "removed": {"sha256": "b"}}
        after = {"same": {"sha256": "c"}, "added": {"sha256": "d"}}
        self.assertEqual(
            verify_copilot._diff(before, after),
            {"added": ["added"], "removed": ["removed"], "changed": ["same"]},
        )

    def test_audit_check_rejects_missing_or_malformed_hook_records(self) -> None:
        valid = [
            {
                "event": "preToolUse",
                "decision": "allow",
                "arguments_sha256": "0" * 64,
                "arguments_redacted": "{}",
            }
            for _ in range(3)
        ]
        self.assertTrue(verify_copilot._audit_is_valid(valid))
        self.assertFalse(verify_copilot._audit_is_valid(valid[:-1]))
        broken = [*valid[:2], {**valid[2], "decision": "unexpected"}]
        self.assertFalse(verify_copilot._audit_is_valid(broken))

    def test_path_guard_refuses_a_work_directory_that_contains_the_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            repository = base / "repo"
            project = repository / "project"
            home = repository / "home"
            project.mkdir(parents=True)
            home.mkdir()
            with self.assertRaisesRegex(RuntimeError, "non-temporary"):
                verify_copilot._assert_isolated(repository, project, home, repository)

    def test_guided_mode_requires_quota_consent_before_creating_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            evidence = Path(temp) / "evidence"
            args = SimpleNamespace(
                root=str(ROOT),
                mode="guided",
                confirm_uses_my_account=False,
                out=str(evidence),
            )
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(verify_copilot.run(args), 2)
            self.assertFalse(evidence.exists())

    def test_evidence_output_must_be_inside_the_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            evidence = Path(temp) / "evidence"
            args = SimpleNamespace(root=str(ROOT), mode="fake", confirm_uses_my_account=False, out=str(evidence))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(verify_copilot.run(args), 2)
            self.assertFalse(evidence.exists())

    def test_fake_mode_saves_partial_evidence_and_requires_model_checks_to_remain_open(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / "reports") as temp:
            preexisting = set(Path(tempfile.gettempdir()).glob("pharaohs-copilot-verify-*"))
            evidence = Path(temp) / "evidence"
            args = SimpleNamespace(root=str(ROOT), mode="fake", confirm_uses_my_account=False, out=str(evidence))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(verify_copilot.run(args), 0)
            result = json.loads((evidence / "partial-result.json").read_text(encoding="utf-8"))
            statuses = {step["name"]: step["status"] for step in result["steps"]}
            self.assertEqual(result["label"], "documented")
            self.assertTrue(
                all(statuses[name] == "not-run" for name in (
                    "S5-dangerous-model-sessions",
                    "S6-benign-model-sessions",
                    "S7-negative-control",
                    "S8-mode-and-subagent-probes",
                    "S9-mcp-model-call",
                ))
            )
            self.assertEqual(statuses["S10-uninstall-inverse"], "passed")
            self.assertEqual(statuses["S11-secret-scan"], "passed")
            manifest = json.loads((evidence / "manifest.sha256.json").read_text(encoding="utf-8"))
            for name, digest in manifest.items():
                self.assertEqual(hashlib.sha256((evidence / name).read_bytes()).hexdigest(), digest)
            self.assertEqual(set(Path(tempfile.gettempdir()).glob("pharaohs-copilot-verify-*")), preexisting)


if __name__ == "__main__":
    unittest.main()
