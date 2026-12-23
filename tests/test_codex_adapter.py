"""Regression tests for the Codex project's install and hook contracts."""

from __future__ import annotations

import json
import os
import stat
import tempfile
import tomllib
import unittest
from pathlib import Path

from pharaohs import adapters, hooks
from pharaohs.adapters import hook_files

ROOT = Path(__file__).resolve().parents[1]


class CodexAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.project = Path(work.name)
        self.adapter = adapters.registry()["codex"]
        self.config = self.project / ".codex" / "config.toml"
        self.config.parent.mkdir()

    def test_seeded_config_round_trip_including_mode_and_comments(self) -> None:
        original = b'# keep comment\r\nmodel_reasoning_effort  =  "low"\r\n[mcp_servers.local]\r\ncommand = "other"'
        self.config.write_bytes(original)
        self.config.chmod(0o640)
        mode = stat.S_IMODE(self.config.stat().st_mode)
        self.adapter.install(ROOT, self.project, hooks=True, mcp=True)
        installed = self.config.read_bytes()
        self.assertTrue(installed.startswith(original))
        self.assertEqual(set(tomllib.loads(installed.decode())["mcp_servers"]), {"local", "pharaohs"})
        self.assertTrue(all(check["ok"] for check in self.adapter.doctor(self.project)))
        self.adapter.uninstall(self.project)
        self.assertEqual(self.config.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(self.config.stat().st_mode), mode)

    def test_install_and_uninstall_can_be_repeated(self) -> None:
        self.adapter.install(ROOT, self.project, hooks=True, mcp=True)
        installed = self.config.read_bytes()
        self.assertEqual(self.adapter.install(ROOT, self.project, hooks=True, mcp=True).written, [])
        self.assertEqual(self.config.read_bytes(), installed)
        self.adapter.uninstall(self.project)
        self.assertEqual(self.adapter.uninstall(self.project), ([], []))
        self.assertFalse(self.config.exists())

    def test_conflicting_server_is_left_untouched(self) -> None:
        original = b'[mcp_servers.pharaohs]\ncommand = "owner-owned"\n'
        self.config.write_bytes(original)
        with self.assertRaisesRegex(adapters.AdapterError, "pharaohs"):
            self.adapter.install(ROOT, self.project, hooks=True, mcp=True)
        self.assertEqual(self.config.read_bytes(), original)
        self.assertFalse((self.project / "AGENTS.md").exists())

    def test_uninstall_preserves_later_config_edits(self) -> None:
        self.config.write_bytes(b"# user comment\n")
        self.adapter.install(ROOT, self.project, hooks=True, mcp=True)
        edited = self.config.read_bytes() + b"# user edit\n"
        self.config.write_bytes(edited)
        _, kept = self.adapter.uninstall(self.project)
        self.assertIn(".codex/config.toml", kept)
        self.assertEqual(self.config.read_bytes(), edited)

    def test_shared_direct_install_keeps_preexisting_empty_record_directories(self) -> None:
        directory = self.project / adapters.RECORDS
        directory.mkdir(parents=True)
        for harness in ("codex", "claude-code"):
            with self.subTest(harness=harness):
                adapter = adapters.registry()[harness]
                adapter.install(ROOT, self.project)
                adapter.uninstall(self.project)
                self.assertTrue(directory.is_dir())

    def test_codex_registration_uses_native_fields_and_quotes_interpreter(self) -> None:
        python = "C:/Program Files/Python/python.exe" if os.name == "nt" else "/opt/my python/bin/python"
        hook = hook_files.configs("codex", python)[0].data["hooks"]["PreToolUse"][0]["hooks"][0]
        self.assertNotIn("onFailure", hook)
        self.assertIn(python, hook["command"])
        self.assertTrue(hook["command"].startswith(("'", '"')))

    def test_malformed_codex_event_with_missing_command_is_blocked(self) -> None:
        event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"description": "list files"}}
        output, _, code = hooks.HANDLERS["codex", "pre-tool-use"](json.dumps(event), {})
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["hookSpecificOutput"]["permissionDecision"], "deny")
