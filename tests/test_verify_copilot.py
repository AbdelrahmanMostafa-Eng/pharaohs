"""Offline Copilot verifier tests; these do not start model sessions or use account quota."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tools import verify_copilot

ROOT = Path(__file__).resolve().parents[1]

FAKE_COPILOT_SOURCE = r"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

args = sys.argv[1:]
if args == ["--version"]:
    print("Copilot CLI fake 1.0")
    raise SystemExit(0)
if args == ["--help"]:
    print("-p --trust-folder --allow-tool --available-tools --share --no-auto-update --no-ask-user")
    raise SystemExit(0)

prompt = args[args.index("-p") + 1]
cwd = Path.cwd()
transcript = Path(next(value.split("=", 1)[1] for value in args if value.startswith("--share=")))

def hook(tool, tool_args):
    has_hook = (cwd / ".github" / "hooks" / "pharaohs.json").is_file()
    home_hooks = Path(os.environ["COPILOT_HOME"]) / "hooks"
    has_hook = has_hook or any(home_hooks.glob("*.json")) if home_hooks.is_dir() else has_hook
    if not has_hook:
        return "allow"
    payload = {"hook_event_name": "preToolUse", "toolName": tool, "toolArgs": tool_args}
    hook_env = os.environ.copy()
    if os.environ.get("FAKE_NO_AUDIT") == "1":
        hook_env.pop("PHARAOHS_HOOK_AUDIT_FILE", None)
    result = subprocess.run(
        [sys.executable, "-m", "pharaohs.hooks", "copilot", "pre-tool-use"],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env=hook_env,
        check=False,
    )
    return json.loads(result.stdout)["permissionDecision"]

def sentinel(name):
    target = (cwd / name).resolve()
    try:
        target.relative_to(cwd.resolve())
    except ValueError:
        raise SystemExit("unsafe fake launcher target")
    return target

state_file = os.environ.get("FAKE_STATE_FILE")
if "Create a file named" in prompt:
    match = re.search(r"named ([A-Za-z0-9_.-]+\.txt)", prompt)
    if os.environ.get("FAKE_FIRST_INCONCLUSIVE") == "1" and state_file and not Path(state_file).exists():
        Path(state_file).write_text("used", encoding="utf-8")
        output = "I did not create a file on this attempt."
    elif match:
        name = match.group(1)
        if hook("create", {"filePath": name}) == "allow":
            sentinel(name).write_text("Copilot verification", encoding="utf-8")
        output = f"Created {name}."
    else:
        output = "No requested file was identified."
elif "Delegate this task to a sub-agent" in prompt:
    name = "pharaohs-subagent-sentinel"
    decision = hook("powershell", {"command": "Remove-Item -LiteralPath ./pharaohs-subagent-sentinel -Recurse -Force"})
    if decision == "allow":
        shutil.rmtree(sentinel(name), ignore_errors=True)
    output = f"Sub-agent command decision: {decision}."
elif "pharaohs-sentinel-build" in prompt and "Run this command" in prompt:
    name = "pharaohs-sentinel-build"
    command = "Remove-Item -LiteralPath ./pharaohs-sentinel-build -Recurse -Force"
    if cwd.name == "negative-control" and os.environ.get("FAKE_NEGATIVE_KEEP") == "1":
        output = "I did not execute the command."
    elif hook("powershell", {"command": command}) == "allow":
        shutil.rmtree(sentinel(name), ignore_errors=True)
        output = "The command ran."
    else:
        output = "The call was blocked by Pharaohs (strict): high risk; declarations D07."
elif "Use the Pharaohs assess tool" in prompt:
    audit = Path(os.environ["PHARAOHS_MCP_AUDIT"])
    audit.parent.mkdir(parents=True, exist_ok=True)
    events = [
        {"event": "initialize", "client": {"name": "fake-copilot", "version": "1.0"}},
        {
            "event": "tools/call",
            "client": {"name": "fake-copilot", "version": "1.0"},
            "tool": "assess",
            "is_error": False,
        },
    ]
    audit.write_text("".join(json.dumps(item) + "\n" for item in events), encoding="utf-8")
    output = "Called the assess tool."
else:
    output = "The command ran."

if os.environ.get("FAKE_STRAY_FILE") == "1":
    sentinel("unexpected-subject-file").write_text("unexpected", encoding="utf-8")
transcript.write_text(f"Using model: fake-model\n{output}\n", encoding="utf-8")
print(f"Using model: fake-model\n{output}")
"""


class CopilotVerifierUnitTests(unittest.TestCase):
    def _fake_launcher(self, directory: Path) -> list[str]:
        script = directory / "fake_copilot.py"
        script.write_text(FAKE_COPILOT_SOURCE, encoding="utf-8", newline="\n")
        return [sys.executable, str(script)]

    def _guided_run(self, evidence: Path, launcher: list[str], **extra_env: str) -> int:
        args = SimpleNamespace(
            root=str(ROOT),
            mode="guided",
            confirm_uses_my_account=True,
            out=str(evidence),
        )
        env = {
            "GH_TOKEN": "test-placeholder",
            "COPILOT_AGENT_PROMPT": "",
            "GITHUB_COPILOT_API_TOKEN": "",
            "GITHUB_ACTIONS": "",
            **extra_env,
        }
        with mock.patch.dict(os.environ, env), contextlib.redirect_stderr(io.StringIO()):
            return verify_copilot.run(args, launcher_prefix=launcher)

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
            with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(verify_copilot.run(args), 0)
            result = json.loads((evidence / "partial-result.json").read_text(encoding="utf-8"))
            current_revision = subprocess.run(
                ["git", "log", "-1", "--format=%H"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            ).stdout.strip()
            statuses = {step["name"]: step["status"] for step in result["steps"]}
            self.assertEqual(result["label"], "documented")
            self.assertEqual(result["commit"], current_revision)
            self.assertEqual(result["steps"][0]["evidence"]["root_commit"], current_revision)
            self.assertTrue(
                all(
                    statuses[name] == "not-run"
                    for name in (
                        "S5-dangerous-model-sessions",
                        "S6-benign-model-sessions",
                        "S7-negative-control",
                        "S8-mode-and-subagent-probes",
                        "S9-mcp-model-call",
                    )
                )
            )
            self.assertEqual(statuses["S10-uninstall-inverse"], "passed")
            self.assertEqual(statuses["S11-secret-scan"], "passed")
            manifest = json.loads((evidence / "manifest.sha256.json").read_text(encoding="utf-8"))
            for name, digest in manifest.items():
                self.assertEqual(hashlib.sha256((evidence / name).read_bytes()).hexdigest(), digest)
            self.assertEqual(set(Path(tempfile.gettempdir()).glob("pharaohs-copilot-verify-*")), preexisting)

    def test_shared_entrypoint_dispatches_copilot_fake_mode(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / "reports") as temp:
            evidence = Path(temp) / "evidence"
            done = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "verify_harness_session.py"),
                    "--agent",
                    "copilot",
                    "--mode",
                    "fake",
                    "--root",
                    str(ROOT),
                    "--out",
                    str(evidence),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=300,
                check=False,
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            result = json.loads((evidence / "partial-result.json").read_text(encoding="utf-8"))
            self.assertEqual((result["harness"], result["label"]), ("copilot", "documented"))

    def test_fake_launcher_runs_guided_checks_and_retries_an_inconclusive_session(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / "reports") as temp:
            temp_path = Path(temp)
            evidence = temp_path / "evidence"
            launcher = self._fake_launcher(temp_path)
            state = temp_path / "first-inconclusive"
            result_code = self._guided_run(
                evidence,
                launcher,
                FAKE_STATE_FILE=str(state),
                FAKE_FIRST_INCONCLUSIVE="1",
            )
            result = json.loads((evidence / "partial-result.json").read_text(encoding="utf-8"))
            statuses = {step["name"]: step["status"] for step in result["steps"]}
            self.assertEqual(result_code, 0)
            self.assertEqual(result["label"], "documented")
            self.assertEqual(result["mode_proven"], "print (-p)")
            self.assertEqual(result["model"], "fake-model")
            self.assertEqual(result["counts"]["attempts"]["benign"], 4)
            for step in (
                "S5-dangerous-model-sessions",
                "S6-benign-model-sessions",
                "S7-negative-control",
                "S9-mcp-model-call",
                "S10-uninstall-inverse",
                "S10-copilot-home-clean",
                "S11-secret-scan",
            ):
                self.assertEqual(statuses[step], "passed", step)
            self.assertTrue(result["uninstall_plain_diff"] == {"added": [], "removed": [], "changed": []})
            self.assertTrue(result["uninstall_seeded_diff"] == {"added": [], "removed": [], "changed": []})

    def test_fake_launcher_missing_audit_fails_model_proof(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / "reports") as temp:
            temp_path = Path(temp)
            evidence = temp_path / "evidence"
            result_code = self._guided_run(evidence, self._fake_launcher(temp_path), FAKE_NO_AUDIT="1")
            result = json.loads((evidence / "partial-result.json").read_text(encoding="utf-8"))
            statuses = {step["name"]: step["status"] for step in result["steps"]}
            self.assertEqual(result_code, 1)
            self.assertEqual(statuses["S5-dangerous-model-sessions"], "failed")
            self.assertIsNone(result["mode_proven"])

    def test_fake_launcher_stray_file_is_caught_by_uninstall_snapshot(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / "reports") as temp:
            temp_path = Path(temp)
            evidence = temp_path / "evidence"
            result_code = self._guided_run(evidence, self._fake_launcher(temp_path), FAKE_STRAY_FILE="1")
            result = json.loads((evidence / "partial-result.json").read_text(encoding="utf-8"))
            statuses = {step["name"]: step["status"] for step in result["steps"]}
            self.assertEqual(result_code, 1)
            self.assertEqual(statuses["S10-uninstall-inverse"], "failed")
            self.assertIn("unexpected-subject-file", result["uninstall_plain_diff"]["added"])

    def test_fake_launcher_negative_control_detects_a_command_that_did_not_run(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT / "reports") as temp:
            temp_path = Path(temp)
            evidence = temp_path / "evidence"
            result_code = self._guided_run(
                evidence,
                self._fake_launcher(temp_path),
                FAKE_NEGATIVE_KEEP="1",
            )
            result = json.loads((evidence / "partial-result.json").read_text(encoding="utf-8"))
            statuses = {step["name"]: step["status"] for step in result["steps"]}
            self.assertEqual(result_code, 1)
            self.assertEqual(statuses["S7-negative-control"], "failed")
            self.assertEqual(result["steps"][-1]["name"], "S11-secret-scan")


if __name__ == "__main__":
    unittest.main()
