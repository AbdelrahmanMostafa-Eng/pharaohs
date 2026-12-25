"""MCP server registrations for each harness: format, scope, and an opt-in, reversible install."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pharaohs import adapters, cli
from pharaohs.adapters import hook_files, mcp_files

ROOT = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def test_every_entry_names_a_known_harness(self) -> None:
        self.assertLessEqual(set(mcp_files.CONFIGS), set(adapters.load_harnesses()))
        self.assertNotIn("claude-code", mcp_files.CONFIGS)  # its plugin carries .mcp.json

    def test_each_entry_runs_the_server(self) -> None:
        for agent in mcp_files.CONFIGS:
            for item in mcp_files.configs(agent, python="py"):
                self.assertIn("pharaohs", item.text, agent)
                self.assertIn("mcp", item.text, agent)
                if item.path.endswith((".json", ".jsonc")):
                    json.loads(item.text)  # the jsonc files Pharaohs writes are plain JSON
                if item.path.endswith(".toml"):
                    server = tomllib.loads(item.text)["mcp_servers"]["pharaohs"]
                    self.assertEqual([server["command"], *server["args"]], ["py", "-m", "pharaohs", "mcp"])

    def test_json_entries_name_the_interpreter_and_module(self) -> None:
        item = mcp_files.configs("kiro", python="py")[0]
        server = json.loads(item.text)["mcpServers"]["pharaohs"]
        self.assertEqual((server["command"], server["args"]), ("py", ["-m", "pharaohs", "mcp"]))
        opencode = json.loads(mcp_files.configs("opencode", python="py")[0].text)
        self.assertEqual(opencode["mcp"]["servers"]["pharaohs"]["command"], ["py", "-m", "pharaohs", "mcp"])

    def test_default_python_is_the_interpreter_running_pharaohs(self) -> None:
        self.assertEqual(mcp_files.DEFAULT_PYTHON, sys.executable)
        done = subprocess.run(
            [mcp_files.DEFAULT_PYTHON, "-c", "import pharaohs"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_hook_default_python_is_the_interpreter_running_pharaohs(self) -> None:
        self.assertEqual(hook_files.DEFAULT_PYTHON, sys.executable)
        done = subprocess.run(
            [hook_files.DEFAULT_PYTHON, "-c", "import pharaohs.hooks"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_mcp_config_default_uses_the_running_interpreter(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(cli.main(["mcp-config", "--agent", "kilo-code"]), 0)
        payload = json.loads(out.getvalue())
        content = json.loads(payload["files"][0]["content"])
        self.assertEqual(content["mcp"]["pharaohs"]["command"][0], sys.executable)

    def test_scopes(self) -> None:
        scope = {agent: mcp_files.configs(agent)[0].scope for agent in mcp_files.CONFIGS}
        self.assertEqual(scope["copilot"], "merge")
        for agent in ("windsurf", "kiro", "junie", "warp", "continue", "roo-code"):
            self.assertEqual(scope[agent], "file", agent)
        self.assertEqual(scope["codex"], "append")
        for agent in ("gemini-cli", "qwen-code", "amp", "opencode", "zed", "kilo-code"):
            self.assertEqual(scope[agent], "merge", agent)
        for agent in ("goose", "cline"):
            self.assertEqual(scope[agent], "user", agent)


class InstallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_mcp_is_opt_in_and_reversible(self) -> None:
        adapter = adapters.registry()["kiro"]
        self.assertNotIn(".kiro/settings/mcp.json", adapter.install(ROOT, self.project).written)
        adapter.uninstall(self.project)
        result = adapter.install(ROOT, self.project, mcp=True)
        self.assertIn(".kiro/settings/mcp.json", result.written)
        adapter.uninstall(self.project)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_merge_scoped_files_are_never_written(self) -> None:
        adapters.registry()["gemini-cli"].install(ROOT, self.project, mcp=True)
        self.assertFalse((self.project / ".gemini" / "settings.json").exists())


class CliTests(unittest.TestCase):
    def test_mcp_config(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(cli.main(["mcp-config", "--agent", "codex"]), 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["files"][0]["path"], ".codex/config.toml")
        self.assertEqual(payload["files"][0]["scope"], "append")
        self.assertIn("[mcp_servers.pharaohs]", payload["files"][0]["content"])


if __name__ == "__main__":
    unittest.main()
