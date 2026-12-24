"""Regression tests for the Claude Code Rosetta fixes (docs/verification/claude-code-facts.md).

Each class names the defect it guards. Every test here failed before its fix:

- PowerShellTests: on Windows the PowerShell tool is Claude Code's primary shell and the hook never saw it.
- RegistrationTests: the hook ran as ``python3 ...`` through a shell, so a missing interpreter, a Store alias or a
  script that cannot start was a non-blocking error and the call went ahead.
- LauncherTests: an import failure in the launcher exited 1 (non-blocking), and Python wrote ``__pycache__`` into
  the installed plugin.
- AuditTests: there was no proof that the hook fired in a real session.
- UninstallTests: the documented removal left ``plugins/cache/pharaohs-local/``, a ``declinedPlugins`` entry and the
  generated marketplace folder behind, and a second run of either command exited 1.
- DoctorTests: nothing checked the registered interpreter, the script, ``onFailure`` or the Claude Code version.
- MatrixTextTests: the page's Remove block named only the two ``claude plugin`` commands.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from typing import Any

from pharaohs import hooks
from pharaohs.adapters import AdapterError, claude_code

ROOT = Path(__file__).resolve().parents[1]
FAKE = ROOT / "tests" / "fixtures" / "fake_claude_cli.py"
FAKE_CLAUDE = [sys.executable, str(FAKE)]


def snake(tool: str, tool_input: Any) -> str:
    return json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input})


def decision(out: str) -> str:
    return str(json.loads(out)["hookSpecificOutput"]["permissionDecision"]) if out else "allow"


def load_tool(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class PowerShellTests(unittest.TestCase):
    def test_powershell_commands_are_judged_like_bash_commands(self) -> None:
        self.assertEqual(hooks.subject("PowerShell", {"command": "ls"}), "ls")
        for command in ("Get-Content .env", "Remove-Item -Recurse -Force -LiteralPath ~", "cat .env"):
            out, _err, code = hooks.claude_code_pre_tool_use(snake("PowerShell", {"command": command}), {})
            self.assertEqual(code, 0)
            self.assertIn(decision(out), {"deny", "ask"}, command)

    def test_a_powershell_call_without_a_command_fails_closed(self) -> None:
        for tool_input in ({}, {"timeout": 5}, None):
            out, _err, _code = hooks.claude_code_pre_tool_use(snake("PowerShell", tool_input), {})
            self.assertEqual(decision(out), "ask", tool_input)
        out, _err, _code = hooks.claude_code_pre_tool_use(snake("PowerShell", {}), {"PHARAOHS_HOOK_PROFILE": "strict"})
        self.assertEqual(decision(out), "deny")

    def test_the_matcher_names_powershell(self) -> None:
        self.assertIn("PowerShell", claude_code.MATCHER.split("|"))


class RegistrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.market = Path(self.temp.name) / "market"
        claude_code.build(ROOT, self.market)
        self.plugin = self.market / "pharaohs"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def entry(self) -> dict[str, Any]:
        data = json.loads((self.plugin / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        hook: dict[str, Any] = data["hooks"]["PreToolUse"][0]["hooks"][0]
        return hook

    def test_exec_form_with_an_absolute_interpreter(self) -> None:
        hook = self.entry()
        self.assertTrue(Path(hook["command"]).is_absolute(), hook["command"])
        self.assertTrue(Path(hook["command"]).is_file(), hook["command"])
        self.assertEqual(
            hook["args"], ["${CLAUDE_PLUGIN_ROOT}/scripts/pharaohs_hook.py", "claude-code", "pre-tool-use"]
        )
        self.assertNotIn("python3 ", hook["command"])

    def test_a_hook_that_fails_blocks_the_call(self) -> None:
        self.assertEqual(self.entry()["onFailure"], "block")

    def test_the_mcp_server_uses_the_same_absolute_interpreter(self) -> None:
        mcp = json.loads((self.plugin / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["pharaohs"]
        self.assertEqual(mcp["command"], self.entry()["command"])

    def test_an_explicit_interpreter(self) -> None:
        other = Path(self.temp.name) / "other"
        claude_code.build(ROOT, other, python=sys.executable)
        hook = json.loads((other / "pharaohs/hooks/hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(hook["hooks"]["PreToolUse"][0]["hooks"][0]["command"], os.path.abspath(sys.executable))
        with self.assertRaises(AdapterError):
            claude_code.build(ROOT, Path(self.temp.name) / "bad", python="python3")

    def test_the_build_record_lists_every_file_it_wrote(self) -> None:
        record = json.loads((self.market / claude_code.BUILD_RECORD).read_text(encoding="utf-8"))
        written = {p.relative_to(self.market).as_posix() for p in self.market.rglob("*") if p.is_file()}
        self.assertEqual(set(record["files"]), written - {claude_code.BUILD_RECORD})
        self.assertEqual(record["marketplace"], "pharaohs-local")


# Starts the launcher the way Claude Code does, after adding an import finder like the one an editable install
# (`pip install -e .`) puts on sys.meta_path: it serves any `pharaohs` module from another folder.
FOREIGN_FINDER = """
import importlib.machinery, runpy, sys
from pathlib import Path

script, root, where, *rest = sys.argv[1:]


class Foreign:
    @classmethod
    def find_spec(cls, name, path=None, target=None):
        if name == "pharaohs" or name.startswith("pharaohs."):
            return importlib.machinery.PathFinder.find_spec(name, [str(Path(root, *name.split(".")[:-1]))])
        return None


sys.meta_path.insert(0, Foreign) if where == "first" else sys.meta_path.append(Foreign)
sys.argv = [script, *rest]
runpy.run_path(script, run_name="__main__")
"""


class LauncherTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.plugin = Path(self.temp.name) / "market" / "pharaohs"
        claude_code.build(ROOT, self.plugin.parent)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_hook(self, payload: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, str(self.plugin / "scripts" / "pharaohs_hook.py"), "claude-code", "pre-tool-use"],
            input=payload.encode("utf-8"),
            capture_output=True,
            env={"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")},
            cwd=self.temp.name,
            timeout=60,
            check=False,
        )

    def test_a_broken_install_blocks_instead_of_failing_open(self) -> None:
        (self.plugin / "lib" / "pharaohs" / "hooks.py").unlink()
        result = self.run_hook(snake("Bash", {"command": "ls"}))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(b"blocked", result.stderr)
        self.assertEqual(result.stdout, b"")

    def run_with_finder(self, root: Path, where: str, payload: str) -> subprocess.CompletedProcess[bytes]:
        script = self.plugin / "scripts" / "pharaohs_hook.py"
        return subprocess.run(
            [sys.executable, "-c", FOREIGN_FINDER, str(script), str(root), where, "claude-code", "pre-tool-use"],
            input=payload.encode("utf-8"),
            capture_output=True,
            env={"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")},
            cwd=self.temp.name,
            timeout=60,
            check=False,
        )

    def test_an_editable_install_cannot_fill_in_a_missing_module(self) -> None:
        # CI installs the checkout with `pip install -e .`; its finder served hooks.py from the checkout instead.
        (self.plugin / "lib" / "pharaohs" / "hooks.py").unlink()
        result = self.run_with_finder(ROOT, "last", snake("Bash", {"command": "ls"}))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(b"blocked", result.stderr)

    def test_another_copy_of_pharaohs_is_never_used(self) -> None:
        other = Path(self.temp.name) / "other"
        (other / "pharaohs").mkdir(parents=True)
        (other / "pharaohs" / "__init__.py").write_text('raise RuntimeError("the wrong copy")\n', encoding="utf-8")
        result = self.run_with_finder(other, "first", snake("Bash", {"command": "ls"}))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"")

    def test_running_the_hook_writes_no_bytecode_into_the_plugin(self) -> None:
        self.assertEqual(self.run_hook(snake("Bash", {"command": "ls"})).returncode, 0)
        self.assertEqual(list(self.plugin.rglob("__pycache__")), [])


class AuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.log = Path(self.temp.name) / "audit.jsonl"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def rows(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def test_off_by_default(self) -> None:
        hooks.claude_code_pre_tool_use(snake("Bash", {"command": "rm -rf ~"}), {})
        self.assertFalse(self.log.exists())

    def test_a_row_per_decision(self) -> None:
        env = {hooks.CLAUDE_AUDIT: str(self.log)}
        hooks.claude_code_pre_tool_use(snake("Bash", {"command": "cat .env"}), env)
        hooks.claude_code_pre_tool_use(snake("Write", {"file_path": "notes.txt", "content": "hi"}), env)
        payload = json.loads(snake("Bash", {"command": "ls"}))
        payload["agent_id"] = "agent-1"
        hooks.claude_code_pre_tool_use(json.dumps(payload), env)
        hooks.claude_code_pre_tool_use("not json", env)
        rows = self.rows()
        self.assertEqual([r["decision"] for r in rows], ["deny", "allow", "allow", "ask"])
        self.assertEqual(rows[0]["declarations"], ["D01", "D02"])
        self.assertEqual(rows[0]["event"], "PreToolUse")
        self.assertEqual(rows[0]["tool"], "Bash")
        self.assertEqual(rows[1]["tool"], "Write")
        self.assertEqual(rows[2]["agent_id"], "agent-1")
        self.assertEqual(rows[0]["profile"], "standard")
        self.assertEqual(len(rows[0]["arguments_sha256"]), 64)
        for row in rows:
            self.assertTrue(row["time"].endswith("Z"))

    def test_credentials_in_the_arguments_are_redacted(self) -> None:
        key = "AKIA" + "ABCDEFGHIJKLMNOP"
        env = {hooks.CLAUDE_AUDIT: str(self.log)}
        hooks.claude_code_pre_tool_use(snake("Bash", {"command": f"echo aws_access_key_id={key}"}), env)
        text = self.log.read_text(encoding="utf-8")
        self.assertNotIn(key, text)
        self.assertEqual(len(self.rows()), 1)

    def test_auditing_never_changes_the_decision(self) -> None:
        env = {hooks.CLAUDE_AUDIT: str(Path(self.temp.name) / "missing-dir" / "x" / "\0bad")}
        out, _err, code = hooks.claude_code_pre_tool_use(snake("Bash", {"command": "cat .env"}), env)
        self.assertEqual((decision(out), code), ("deny", 0))


class UninstallTests(unittest.TestCase):
    """``pharaohs uninstall --agent claude-code --output DIR`` against the fake CLI."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.work = Path(self.temp.name)
        self.cfg = self.work / "cfg"
        self.market = self.work / "market"
        self.env = {"CLAUDE_CONFIG_DIR": str(self.cfg), "PATH": os.environ.get("PATH", "")}

    def tearDown(self) -> None:
        self.temp.cleanup()

    def claude(self, *args: str) -> int:
        env = dict(os.environ, **self.env)
        return subprocess.run([*FAKE_CLAUDE, *args], env=env, capture_output=True, check=False, timeout=60).returncode

    def install(self) -> None:
        claude_code.build(ROOT, self.market)
        self.assertEqual(self.claude("plugin", "marketplace", "add", str(self.market)), 0)
        self.assertEqual(self.claude("plugin", "install", "pharaohs@pharaohs-local"), 0)

    def uninstall(self, **kwargs: Any) -> claude_code.Removal:
        return claude_code.uninstall_plugin(self.market, claude=FAKE_CLAUDE, environ=self.env, **kwargs)

    def test_the_documented_commands_alone_leave_residue(self) -> None:
        self.install()
        self.claude("plugin", "uninstall", "pharaohs@pharaohs-local")
        self.claude("plugin", "marketplace", "remove", "pharaohs-local")
        self.assertTrue((self.cfg / "plugins/cache/pharaohs-local").exists())
        state = json.loads((self.cfg / ".claude.json").read_text(encoding="utf-8"))
        self.assertEqual(state["declinedPlugins"], ["pharaohs@pharaohs-local"])
        self.assertTrue(self.market.exists())
        self.assertEqual(self.claude("plugin", "uninstall", "pharaohs@pharaohs-local"), 1)

    def test_uninstall_removes_everything_pharaohs_caused(self) -> None:
        self.install()
        removal = self.uninstall()
        self.assertEqual(removal.problems, [])
        self.assertFalse((self.cfg / "plugins/cache/pharaohs-local").exists())
        self.assertFalse(self.market.exists())
        state = json.loads((self.cfg / ".claude.json").read_text(encoding="utf-8"))
        self.assertNotIn("declinedPlugins", state)
        installed = json.loads((self.cfg / "plugins/installed_plugins.json").read_text(encoding="utf-8"))
        self.assertEqual(installed["plugins"], {})
        settings = json.loads((self.cfg / "settings.json").read_text(encoding="utf-8"))
        self.assertFalse(settings.get("enabledPlugins"))
        self.assertFalse(settings.get("extraKnownMarketplaces"))

    def test_uninstall_twice_is_not_an_error(self) -> None:
        self.install()
        self.assertEqual(self.uninstall().problems, [])
        again = self.uninstall()
        self.assertEqual(again.problems, [])
        self.assertEqual(again.removed, [])

    def test_unrelated_entries_survive(self) -> None:
        self.cfg.mkdir()
        (self.cfg / ".claude.json").write_text(
            json.dumps({"declinedPlugins": ["other@elsewhere"], "theme": "dark"}), encoding="utf-8"
        )
        (self.cfg / "settings.json").write_text(
            json.dumps({"enabledPlugins": {"other@elsewhere": True}, "permissions": {"allow": ["Bash(ls)"]}}),
            encoding="utf-8",
        )
        (self.cfg / "plugins/cache/elsewhere/other/1.0").mkdir(parents=True)
        self.install()
        self.assertEqual(self.uninstall().problems, [])
        state = json.loads((self.cfg / ".claude.json").read_text(encoding="utf-8"))
        self.assertEqual((state["declinedPlugins"], state["theme"]), (["other@elsewhere"], "dark"))
        settings = json.loads((self.cfg / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["enabledPlugins"], {"other@elsewhere": True})
        self.assertEqual(settings["permissions"], {"allow": ["Bash(ls)"]})
        self.assertTrue((self.cfg / "plugins/cache/elsewhere/other/1.0").is_dir())

    def test_a_marketplace_folder_with_owner_files_is_kept(self) -> None:
        self.install()
        (self.market / "my-notes.txt").write_text("mine\n", encoding="utf-8")
        removal = self.uninstall()
        self.assertTrue((self.market / "my-notes.txt").is_file())
        self.assertTrue(any("my-notes.txt" in p for p in removal.problems), removal.problems)
        self.assertFalse((self.cfg / "plugins/cache/pharaohs-local").exists())

    def test_a_folder_that_is_not_a_pharaohs_build_is_never_deleted(self) -> None:
        other = self.work / "not-a-build"
        other.mkdir()
        (other / "file.txt").write_text("x\n", encoding="utf-8")
        removal = claude_code.uninstall_plugin(other, claude=FAKE_CLAUDE, environ=self.env)
        self.assertTrue((other / "file.txt").is_file())
        self.assertTrue(removal.problems)

    def test_cache_stays_while_another_scope_still_installs_it(self) -> None:
        self.install()
        installed_path = self.cfg / "plugins" / "installed_plugins.json"
        data = json.loads(installed_path.read_text(encoding="utf-8"))
        record = dict(data["plugins"]["pharaohs@pharaohs-local"][0], scope="project", projectPath="/elsewhere")
        removal = self.uninstall()
        data = json.loads(installed_path.read_text(encoding="utf-8"))
        data["plugins"]["pharaohs@pharaohs-local"] = [record]
        installed_path.write_text(json.dumps(data), encoding="utf-8")
        (self.cfg / "plugins/cache/pharaohs-local/pharaohs/x").mkdir(parents=True)
        removal = self.uninstall()
        self.assertTrue((self.cfg / "plugins/cache/pharaohs-local").exists())
        self.assertTrue(any("project" in p for p in removal.problems), removal.problems)

    def test_the_cli_command(self) -> None:
        self.install()
        env = dict(os.environ, **self.env, PYTHONPATH=str(ROOT), PHARAOHS_CLAUDE=json.dumps(FAKE_CLAUDE))
        result = subprocess.run(
            [sys.executable, "-m", "pharaohs", "uninstall", "--agent", "claude-code", "--output", str(self.market)],
            capture_output=True,
            encoding="utf-8",
            env=env,
            cwd=self.work,
            timeout=120,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.market.exists())
        self.assertIn("plugins/cache/pharaohs-local", result.stdout)


class FakeClaudeTests(unittest.TestCase):
    def test_the_fake_writes_utf8_whatever_the_console_encoding(self) -> None:
        # On Windows a pipe defaults to cp1252, and the fake's check marks made every install exit 1 there.
        with tempfile.TemporaryDirectory() as temp:
            market = Path(temp) / "market"
            claude_code.build(ROOT, market)
            env = dict(os.environ, CLAUDE_CONFIG_DIR=str(Path(temp) / "cfg"), PYTHONIOENCODING="ascii")
            env.pop("PYTHONUTF8", None)
            done = subprocess.run(
                [*FAKE_CLAUDE, "plugin", "marketplace", "add", str(market)], env=env, capture_output=True, timeout=60
            )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("\u2714".encode(), done.stdout)


class DoctorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.work = Path(self.temp.name)
        self.cfg = self.work / "cfg"
        self.market = self.work / "market"
        self.env = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.cfg))
        claude_code.build(ROOT, self.market)
        for args in (
            ("plugin", "marketplace", "add", str(self.market)),
            ("plugin", "install", "pharaohs@pharaohs-local"),
        ):
            subprocess.run([*FAKE_CLAUDE, *args], env=self.env, capture_output=True, check=True, timeout=60)
        self.installed = self.cfg / "plugins/cache/pharaohs-local/pharaohs" / claude_code.plugin_version()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def failing(self, **env: str) -> list[str]:
        checks = claude_code.doctor_plugin(dict(self.env, **env), claude=FAKE_CLAUDE)
        return [c["name"] for c in checks if not c["ok"]]

    def edit_hook(self, change: dict[str, Any]) -> None:
        for root in (self.installed, self.market / "pharaohs"):
            path = root / "hooks" / "hooks.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["hooks"]["PreToolUse"][0]["hooks"][0].update(change)
            path.write_text(json.dumps(data), encoding="utf-8")

    def test_a_healthy_install(self) -> None:
        self.assertEqual(self.failing(), [])

    def test_a_missing_interpreter_fails(self) -> None:
        self.edit_hook({"command": str(self.work / "no-such-python")})
        self.assertIn("hook-interpreter", self.failing())

    def test_a_missing_script_fails(self) -> None:
        (self.installed / "scripts" / "pharaohs_hook.py").unlink()
        self.assertIn("plugin-files", self.failing())

    def test_fail_open_registration_fails(self) -> None:
        self.edit_hook({"onFailure": "continue"})
        self.assertIn("hook-registration", self.failing())

    def test_an_old_claude_code_fails(self) -> None:
        self.assertIn("claude-version", self.failing(FAKE_CLAUDE_VERSION="2.1.200"))

    def test_a_deleted_marketplace_folder_fails(self) -> None:
        import shutil

        shutil.rmtree(self.market)
        self.assertIn("plugin-files", self.failing())

    def test_not_installed(self) -> None:
        subprocess.run(
            [*FAKE_CLAUDE, "plugin", "uninstall", "pharaohs@pharaohs-local"],
            env=self.env,
            capture_output=True,
            check=True,
            timeout=60,
        )
        self.assertIn("plugin-installed", self.failing())


class MatrixTextTests(unittest.TestCase):
    def test_the_remove_block_names_the_pharaohs_uninstall(self) -> None:
        tool = load_tool("generate_matrix")
        text = tool._uninstall("claude-code")
        self.assertIn("pharaohs uninstall --agent claude-code --output ../pharaohs-market", text)
        self.assertIn("claude plugin uninstall pharaohs@pharaohs-local", text)

    def test_a_verified_row_states_the_claim(self) -> None:
        tool = load_tool("generate_matrix")
        harness = {"id": "claude-code", "name": "Claude Code", "capabilities": {}}
        saved = tool.RESULTS, tool.ROOT
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tool.ROOT, tool.RESULTS = root, root / "reports" / "rosetta"
            try:
                path = tool.RESULTS / "claude-code" / "result.json"
                path.parent.mkdir(parents=True)
                claim = "Claude Code 2.1.358 CLI print mode on Windows; Bash and Write"
                steps = [{"step": "S5-dangerous-shell", "status": "passed"}]
                path.write_text(
                    json.dumps({"label": "verified", "steps": steps, "verified_claim": claim}), encoding="utf-8"
                )
                entry = tool._entry(harness)
                self.assertEqual(entry["label"], "verified")
                self.assertIn(claim, entry["reason"])
                path.write_text(
                    json.dumps(
                        {
                            "label": "documented",
                            "steps": [*steps, {"step": "S6-benign", "status": "not run"}],
                            "proven": "install and uninstall passed",
                        }
                    ),
                    encoding="utf-8",
                )
                entry = tool._entry(harness)
                self.assertEqual(entry["label"], "documented")
                self.assertIn("install and uninstall passed", entry["reason"])
                self.assertIn("S6 benign not run", entry["reason"])
            finally:
                tool.RESULTS, tool.ROOT = saved

    def test_the_site_falls_back_to_the_generator_text_for_claude_code(self) -> None:
        site = load_tool("site_data")
        rows = {row["id"]: row for row in site.matrix()["harnesses"]}
        self.assertTrue(any("pharaohs uninstall --agent claude-code" in s for s in rows["claude-code"]["uninstall"]))


if __name__ == "__main__":
    unittest.main()
