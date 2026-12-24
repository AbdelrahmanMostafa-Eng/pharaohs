"""The commands that install writes into an agent's hook and MCP files run under every distribution.

Those files call ``<interpreter> -m pharaohs.hooks AGENT EVENT`` and ``<interpreter> -m pharaohs mcp``. In the
standalone executable the interpreter is the executable itself, so its entry point must accept both forms; the
zipapp cannot be imported by another interpreter, so it refuses to write them instead of writing a dead command.
"""

from __future__ import annotations

import contextlib
import io
import json
import shlex
import sys
import unittest
from unittest import mock

from pharaohs import _entry, _resources
from pharaohs.adapters import hook_files, mcp_files
from pharaohs.cli import main as cli_main

CALL = json.dumps({"tool_name": "Bash", "tool_input": {"command": "rm -rf ~"}})


def _run(argv: list[str], stdin: str = "") -> tuple[int, str]:
    out = io.StringIO()
    stream = io.TextIOWrapper(io.BytesIO(stdin.encode("utf-8")), encoding="utf-8")
    with (
        mock.patch.object(sys, "stdin", stream),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(io.StringIO()),
    ):
        try:
            code = _entry.main(argv)
        except SystemExit as stop:  # argparse exits for --help and bad arguments
            code = int(stop.code or 0)
    return code, out.getvalue()


class EntryTests(unittest.TestCase):
    def test_the_written_hook_command_runs_and_denies(self):
        for agent in ("gemini-cli", "qwen-code"):
            command = json.dumps([item.data for item in hook_files.configs(agent, python="EXE")])
            self.assertIn(f"EXE -m pharaohs.hooks {agent} pre-tool-use", command)
        argv = shlex.split("EXE -m pharaohs.hooks claude-code pre-tool-use")[1:]
        code, out = _run(argv, CALL)
        self.assertEqual(code, 0)
        self.assertIn('"deny"', out)

    def test_the_written_mcp_command_reaches_the_cli(self):
        text = mcp_files.configs("gemini-cli", python="EXE")[0].text
        self.assertEqual(json.loads(text)["mcpServers"]["pharaohs"]["args"], ["-m", "pharaohs", "mcp"])
        with mock.patch("pharaohs.cli.main", return_value=7) as cli:
            self.assertEqual(_entry.main(["-m", "pharaohs", "mcp"]), 7)
        cli.assert_called_once_with(["mcp"])

    def test_plain_arguments_go_to_the_cli(self):
        code, out = _run(["assess", "--text", "drop the production users table", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["risk_level"], "critical")


class ZipappRefusalTests(unittest.TestCase):
    def test_the_zipapp_refuses_to_write_commands_no_agent_could_run(self):
        with mock.patch.object(_resources, "in_zipapp", return_value=True):
            with self.assertRaisesRegex(ValueError, "zipapp"):
                hook_files.configs("gemini-cli")
            with self.assertRaisesRegex(ValueError, "zipapp"):
                mcp_files.configs("gemini-cli")
            self.assertTrue(hook_files.configs("gemini-cli", python="/usr/bin/python3"))  # a named interpreter is fine
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                code = cli_main(["hook-config", "--agent", "gemini-cli"])
            self.assertNotEqual(code, 0)
            self.assertIn("zipapp", err.getvalue())

    def test_a_folder_install_is_not_a_zipapp(self):
        self.assertFalse(_resources.in_zipapp())


if __name__ == "__main__":
    unittest.main()
