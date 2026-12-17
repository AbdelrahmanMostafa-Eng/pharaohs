"""Hooks fail closed on input they cannot judge: deep nesting, odd shapes, Windows paths and oversized calls.

Each case was found by the Gate 3 code review: before these fixes every one of them was allowed through.
"""

from __future__ import annotations

import io
import json
import time
import unittest
from typing import Any
from unittest import mock

from pharaohs import hooks

DEEP = '{"a":' * 100_000 + "1" + "}" * 100_000


def run(harness: str, payload: Any, profile: str = "strict") -> tuple[str, str, int]:
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    return hooks.HANDLERS[(harness, "pre-tool-use")](raw, {"PHARAOHS_HOOK_PROFILE": profile})


def blocked(result: tuple[str, str, int]) -> bool:
    """True when the harness would stop the call: a deny or ask answer on stdout, or exit status 2."""
    out, _err, code = result
    if code == 2:
        return True
    return any(word in out for word in ('"deny"', '"ask"', '"block"'))


def snake(tool: str, tool_input: Any) -> dict[str, Any]:
    return {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input}


class DeepInputTests(unittest.TestCase):
    def test_every_handler_fails_closed_on_deeply_nested_json(self) -> None:
        for key in hooks.HANDLERS:
            self.assertTrue(blocked(run(key[0], DEEP)), key)

    def test_main_never_lets_a_handler_fault_through(self) -> None:
        def broken(raw: str, env: Any) -> tuple[str, str, int]:
            raise RecursionError("boom")

        err = io.StringIO()
        with mock.patch.dict(hooks.HANDLERS, {("claude-code", "pre-tool-use"): broken}):
            code = hooks.main(
                ["claude-code", "pre-tool-use"], stdin=io.StringIO("{}"), stdout=io.StringIO(), stderr=err, env={}
            )
        self.assertEqual(code, 2)
        self.assertIn("Pharaohs", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())


class ShapeTests(unittest.TestCase):
    def test_claude_code_shell_arguments_in_other_shapes(self) -> None:
        for tool_input in (["rm -rf ~"], "rm -rf ~", {"command": ["rm", "-rf", "~"]}, {"command": 3}):
            self.assertTrue(blocked(run("claude-code", snake("Bash", tool_input))), tool_input)

    def test_claude_code_file_tool_without_a_path(self) -> None:
        for tool in ("Read", "Write", "Edit"):
            self.assertTrue(blocked(run("claude-code", snake(tool, {"content": "x"}))), tool)
            self.assertTrue(blocked(run("claude-code", snake(tool, ["/repo/.env"]))), tool)

    def test_copilot_args_that_are_a_json_list(self) -> None:
        payload = {"toolName": "bash", "toolArgs": json.dumps(["rm -rf /"])}
        self.assertTrue(blocked(run("copilot", payload)))

    def test_gemini_shell_args_that_are_a_list(self) -> None:
        self.assertTrue(blocked(run("gemini-cli", snake("run_shell_command", ["rm -rf ~"]))))

    def test_apply_patch_without_a_readable_patch(self) -> None:
        for tool_input in ({"body": "*** Delete File: .env"}, ["*** Delete File: .env"], {"input": "garbage rm -rf /"}):
            self.assertTrue(blocked(run("codex", snake("apply_patch", tool_input))), tool_input)

    def test_paths_nested_in_operations(self) -> None:
        payload = snake("read_file", {"operations": [{"path": ".env"}]})
        self.assertTrue(blocked(run("kiro", payload, "standard")))

    def test_a_safe_call_in_a_list_shape_is_still_allowed(self) -> None:
        self.assertEqual(run("gemini-cli", snake("run_shell_command", ["ls -la"]), "standard"), ("", "", 0))

    def test_a_patch_with_headers_still_judges_only_its_paths(self) -> None:
        patch = "*** Begin Patch\n*** Update File: src/app.py\n+print('rm -rf ~')\n*** End Patch"
        self.assertEqual(run("codex", snake("apply_patch", {"input": patch}), "standard"), ("", "", 0))


class WindowsPathTests(unittest.TestCase):
    def test_drive_letter_paths_are_judged_like_posix_paths(self) -> None:
        for path in (r"C:\proj\.env", "C:/Users/me/.aws/credentials", r"D:\x\.env", r"proj\.env"):
            out, _err, _code = run("claude-code", snake("Read", {"file_path": path}), "standard")
            self.assertIn('"deny"', out, path)
            self.assertTrue(blocked(run("kiro", snake("read_file", {"path": path}), "standard")), path)

    def test_drive_letter_paths_in_a_shell_command(self) -> None:
        payload = snake("Bash", {"command": r"type C:\Users\me\.aws\credentials"})
        self.assertIn('"deny"', run("claude-code", payload, "standard")[0])

    def test_backslash_paths_without_a_drive_letter(self) -> None:
        # Found by the Gate 3 re-review; fixed in the policy lexicon (SECRET_PATH_PREFIX accepts "\\").
        for command in (
            r"type .\.aws\credentials",
            r"type \\server\share\.aws\credentials",
            r"Get-Content $env:USERPROFILE\.aws\credentials",
            r"type %USERPROFILE%\.aws\credentials",
        ):
            self.assertIn('"deny"', run("claude-code", snake("Bash", {"command": command}), "standard")[0], command)

    def test_subject_normalizes_paths(self) -> None:
        self.assertEqual(hooks.subject("Read", {"file_path": r"C:\proj\.env"}), "read /proj/.env")


class BacktrackingTests(unittest.TestCase):
    def test_runs_of_backslashes_stay_linear(self) -> None:
        # Gate 3 quality re-check: the Windows path prefix made these quadratic (8,000 backslashes took 5 s).
        from pharaohs.policy import assess

        for text in ("echo " + "\\" * 20_000, "printf '" + "\\n" * 8_000, "\\a" * 8_000, "\\." * 8_000):
            start = time.perf_counter()
            assess(text)
            self.assertLess(time.perf_counter() - start, 1.0, text[:12])


class SizeTests(unittest.TestCase):
    def test_a_call_too_large_to_assess_fails_closed(self) -> None:
        text = "echo hi; " * 40_000
        self.assertGreater(len(text), hooks.MAX_TEXT)
        for profile, action in hooks.ON_ERROR.items():
            decision = hooks.decide(text, profile, assessor=mock.Mock(side_effect=AssertionError("not called")))
            self.assertEqual(decision.action, action, profile)
            self.assertIn("too large", decision.reason)


if __name__ == "__main__":
    unittest.main()
