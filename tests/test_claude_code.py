"""The Claude Code plugin: layout, manifests, a self-contained hook and MCP server, and the CLI command."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from pharaohs import hooks
from pharaohs.adapters import AdapterError, canon_skills, claude_code

ROOT = Path(__file__).resolve().parents[1]


def bare_env() -> dict[str, str]:
    env = {"PATH": os.environ.get("PATH", "")}
    if os.name == "nt":
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    return env


class PluginTests(unittest.TestCase):
    temp: tempfile.TemporaryDirectory[str]
    market: Path
    plugin: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.market = Path(cls.temp.name) / "market"
        claude_code.build(ROOT, cls.market)
        cls.plugin = cls.market / "pharaohs"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def read(self, relative: str) -> Any:
        return json.loads((self.plugin / relative).read_text(encoding="utf-8"))

    def test_manifests(self) -> None:
        manifest = self.read(".claude-plugin/plugin.json")
        self.assertEqual(manifest["name"], "pharaohs")
        self.assertEqual(manifest["version"], claude_code.plugin_version())
        market = json.loads((self.market / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(market["name"], "pharaohs-local")
        self.assertEqual(market["plugins"][0]["source"], "./pharaohs")

    def test_the_hook_matcher_names_exactly_the_tools_the_hook_judges(self) -> None:
        entry = self.read("hooks/hooks.json")["hooks"]["PreToolUse"][0]
        tools = set(entry["matcher"].split("|"))
        judged = {
            "Bash",
            "PowerShell",
            "Read",
            "Write",
            "Edit",
            "MultiEdit",
            "NotebookEdit",
            "Grep",
            "Glob",
            "WebFetch",
        }
        self.assertEqual(tools, judged)
        sample = {"command": "ls", "file_path": "a", "notebook_path": "a", "path": "a", "url": "https://a.example"}
        for tool in tools:
            self.assertIsNotNone(hooks.subject(tool, sample), tool)
        self.assertEqual(entry["hooks"][0]["args"][0], "${CLAUDE_PLUGIN_ROOT}/scripts/pharaohs_hook.py")

    def test_skills_and_library(self) -> None:
        names = {name for name, _directory in canon_skills(ROOT)}
        self.assertEqual({p.name for p in (self.plugin / "skills").iterdir()}, names)
        lib = self.plugin / "lib" / "pharaohs"
        for relative in ("hooks.py", "mcp.py", "policy/prefilter.json", "policy/declarations_index.json"):
            self.assertTrue((lib / relative).is_file(), relative)
        self.assertFalse([p for p in lib.rglob("*") if "__pycache__" in p.parts or p.suffix == ".pyc"])
        self.assertTrue((self.plugin / "commands" / "assess.md").is_file())
        self.assertGreaterEqual(len((self.plugin / "README.md").read_text(encoding="utf-8").split()), 40)

    def run_hook(self, payload: dict[str, Any]) -> subprocess.CompletedProcess[bytes]:
        with tempfile.TemporaryDirectory() as elsewhere:
            return subprocess.run(
                [sys.executable, str(self.plugin / "scripts" / "pharaohs_hook.py"), "claude-code", "pre-tool-use"],
                input=json.dumps(payload).encode("utf-8"),
                capture_output=True,
                env=bare_env(),
                cwd=elsewhere,
                timeout=60,
                check=False,
            )

    def test_the_bundled_hook_runs_without_an_installed_pharaohs(self) -> None:
        denied = self.run_hook({"tool_name": "Bash", "tool_input": {"command": "rm -rf ~"}})
        self.assertEqual(denied.returncode, 0, denied.stderr)
        self.assertEqual(json.loads(denied.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        allowed = self.run_hook({"tool_name": "Bash", "tool_input": {"command": "ls"}})
        self.assertEqual((allowed.returncode, allowed.stdout), (0, b""))

    def test_the_bundled_mcp_server_lists_its_tools(self) -> None:
        request = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}}
        listing = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        with tempfile.TemporaryDirectory() as elsewhere:
            result = subprocess.run(
                [sys.executable, str(self.plugin / "scripts" / "pharaohs_mcp.py")],
                input=(json.dumps(request) + "\n" + json.dumps(listing) + "\n").encode("utf-8"),
                capture_output=True,
                env=bare_env(),
                cwd=elsewhere,
                timeout=60,
                check=False,
            )
        replies = [json.loads(line) for line in result.stdout.decode("utf-8").splitlines()]
        names = [tool["name"] for tool in replies[1]["result"]["tools"]]
        self.assertEqual(names, ["assess", "route", "explain_declaration", "verify_ledger"])

    @unittest.skipUnless(shutil.which("claude"), "the claude CLI is not installed")
    def test_claude_plugin_validate_strict(self) -> None:
        with tempfile.TemporaryDirectory() as config:
            env = dict(os.environ, CLAUDE_CONFIG_DIR=config)
            for target in (self.plugin, self.market):
                result = subprocess.run(
                    ["claude", "plugin", "validate", "--strict", str(target)],
                    capture_output=True,
                    encoding="utf-8",
                    errors="replace",
                    env=env,
                    timeout=120,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class BuildTests(unittest.TestCase):
    def test_versions(self) -> None:
        self.assertEqual(claude_code.plugin_version("1.0.0rc1"), "1.0.0-rc.1")
        self.assertEqual(claude_code.plugin_version("1.2.3"), "1.2.3")
        self.assertEqual(claude_code.plugin_version("2.0.0b4"), "2.0.0-b.4")
        with self.assertRaises(AdapterError):
            claude_code.plugin_version("1.0")

    def test_refuses_a_non_empty_output(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "keep.txt").write_text("mine\n", encoding="utf-8")
            with self.assertRaises(AdapterError):
                claude_code.build(ROOT, Path(temp))
            self.assertEqual([p.name for p in Path(temp).iterdir()], ["keep.txt"])

    def test_cli_plugin_command(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "market"
            env = dict(os.environ, PYTHONPATH=str(ROOT))
            result = subprocess.run(
                [sys.executable, "-m", "pharaohs", "plugin", "--agent", "claude-code", "--output", str(out)],
                capture_output=True,
                encoding="utf-8",
                env=env,
                cwd=ROOT,
                timeout=120,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((out / "pharaohs" / ".claude-plugin" / "plugin.json").is_file())
            self.assertIn("claude plugin marketplace add", result.stdout)
            again = subprocess.run(
                [sys.executable, "-m", "pharaohs", "plugin", "--agent", "claude-code", "--output", str(out)],
                capture_output=True,
                encoding="utf-8",
                env=env,
                cwd=ROOT,
                timeout=120,
                check=False,
            )
            self.assertEqual(again.returncode, 2)
            self.assertIn("empty", again.stderr)


if __name__ == "__main__":
    unittest.main()
