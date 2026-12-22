"""Hook registration files for each harness: shape, scope, and an opt-in, reversible install."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pharaohs import adapters, cli, hooks
from pharaohs.adapters import hook_files

ROOT = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def test_every_shim_has_a_config_and_nothing_else_does(self) -> None:
        self.assertEqual(set(hook_files.CONFIGS), set(hooks.SHIMS))

    def test_each_command_runs_the_matching_shim(self) -> None:
        for agent in hook_files.CONFIGS:
            items = hook_files.configs(agent, python="py")
            if agent == "copilot":
                entry = items[0].data["hooks"]["preToolUse"][0]
                self.assertEqual(entry["bash"], "py -m pharaohs.hooks copilot pre-tool-use")
                self.assertEqual(entry["powershell"], "& 'py' -m pharaohs.hooks copilot pre-tool-use")
                continue
            commands = [
                text for item in items for key, text in _strings(item.data) if key in {"command", "bash", "powershell"}
            ]
            self.assertTrue(commands, agent)
            for command in commands:
                self.assertEqual(command, f"py -m pharaohs.hooks {agent} pre-tool-use")

    def test_copilot_quotes_windows_interpreter_as_one_literal(self) -> None:
        entry = hook_files.configs("copilot", python="C:\\Program Files\\Python\\python.exe")[0].data["hooks"][
            "preToolUse"
        ][0]
        self.assertEqual(
            entry["powershell"],
            "& 'C:\\Program Files\\Python\\python.exe' -m pharaohs.hooks copilot pre-tool-use",
        )
        injected = hook_files.configs("copilot", python="python'; Write-Output bad; '")[0].data["hooks"][
            "preToolUse"
        ][0]
        self.assertIn("''; Write-Output bad; ''", injected["powershell"])

    def test_the_matcher_covers_every_tool_the_shim_judges(self) -> None:
        import re

        for agent, shim in hooks.SHIMS.items():
            matchers = [
                text for item in hook_files.configs(agent) for key, text in _strings(item.data) if key == "matcher"
            ]
            self.assertEqual(len(matchers), 1, agent)
            for names in shim.tools.values():
                for name in names:
                    self.assertTrue(re.search(matchers[0], name), f"{agent}: {name}")

    def test_scopes(self) -> None:
        scopes = {agent: {item.scope for item in hook_files.configs(agent)} for agent in hook_files.CONFIGS}
        self.assertEqual(scopes["gemini-cli"], {"merge"})
        self.assertEqual(scopes["qwen-code"], {"merge"})
        self.assertEqual(scopes["junie"], {"user"})
        for agent in ("codex", "copilot", "goose", "windsurf", "kiro"):
            self.assertEqual(scopes[agent], {"file"}, agent)

    def test_paths(self) -> None:
        paths = {agent: [item.path for item in hook_files.configs(agent)] for agent in hook_files.CONFIGS}
        self.assertEqual(paths["codex"], [".codex/hooks.json"])
        self.assertEqual(paths["copilot"], [".github/hooks/pharaohs.json"])
        self.assertEqual(paths["windsurf"], [".devin/hooks.v1.json"])
        self.assertEqual(paths["kiro"], [".kiro/hooks/pharaohs.json"])
        self.assertEqual(
            paths["goose"], [".agents/plugins/pharaohs/plugin.json", ".agents/plugins/pharaohs/hooks/hooks.json"]
        )

    def test_unknown_agent(self) -> None:
        with self.assertRaises(KeyError):
            hook_files.configs("claude-code")


class InstallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_hooks_are_opt_in(self) -> None:
        adapter = adapters.registry()["kiro"]
        result = adapter.install(ROOT, self.project)
        self.assertNotIn(".kiro/hooks/pharaohs.json", result.written)

    def test_install_and_uninstall_with_hooks(self) -> None:
        adapter = adapters.registry()["goose"]
        result = adapter.install(ROOT, self.project, hooks=True)
        self.assertIn(".agents/plugins/pharaohs/hooks/hooks.json", result.written)
        data = json.loads((self.project / ".agents/plugins/pharaohs/hooks/hooks.json").read_text(encoding="utf-8"))
        self.assertIn("PreToolUse", data["hooks"])
        adapter.uninstall(self.project)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_an_existing_hooks_file_is_left_alone(self) -> None:
        target = self.project / ".codex" / "hooks.json"
        target.parent.mkdir()
        target.write_text("{}\n", encoding="utf-8", newline="\n")
        result = adapters.registry()["codex"].install(ROOT, self.project, hooks=True)
        self.assertIn(".codex/hooks.json", result.skipped)
        self.assertEqual(target.read_text(encoding="utf-8"), "{}\n")

    def test_merge_scoped_configs_are_never_written(self) -> None:
        result = adapters.registry()["gemini-cli"].install(ROOT, self.project, hooks=True)
        self.assertFalse((self.project / ".gemini" / "settings.json").exists())
        self.assertFalse(any(path.endswith("settings.json") for path in result.written))


class CliTests(unittest.TestCase):
    def test_hook_config_prints_paths_and_json(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli.main(["hook-config", "--agent", "gemini-cli", "--python", "python"])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["agent"], "gemini-cli")
        self.assertEqual(payload["files"][0]["path"], ".gemini/settings.json")
        self.assertEqual(payload["files"][0]["scope"], "merge")
        self.assertIn("BeforeTool", payload["files"][0]["content"]["hooks"])

    def test_install_says_which_hook_and_mcp_blocks_need_a_manual_merge(self) -> None:
        # Gate 3 spec re-review: a merge-scope hook was skipped without a word.
        for agent, needles in (
            (
                "gemini-cli",
                ("hook-config --agent gemini-cli", "mcp-config --agent gemini-cli", ".gemini/settings.json"),
            ),
            ("junie", ("hook-config --agent junie", "your user configuration")),
        ):
            with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
                code = cli.main(
                    ["install", "--agent", agent, "--project", tmp, "--root", str(ROOT), "--hooks", "--mcp"]
                )
            self.assertEqual(code, 0, agent)
            for needle in needles:
                self.assertIn(needle, out.getvalue(), agent)
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            cli.main(["install", "--agent", "codex", "--project", tmp, "--root", str(ROOT), "--hooks"])
        self.assertNotIn("hook-config", out.getvalue())

    def test_install_with_hooks_and_mcp_succeeds_for_every_harness(self) -> None:
        # Gate 3 spec pass 4: the manual-merge note raised KeyError for harnesses with no hook or MCP entry.
        for agent in adapters.registry():
            for flags in (["--hooks"], ["--mcp"], ["--hooks", "--mcp"]):
                with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
                    code = cli.main(["install", "--agent", agent, "--project", tmp, "--root", str(ROOT), *flags])
                self.assertEqual(code, 0, (agent, flags))


def _strings(value: object, key: str = "") -> list[tuple[str, str]]:
    if isinstance(value, dict):
        return [pair for name, item in value.items() for pair in _strings(item, str(name))]
    if isinstance(value, list):
        return [pair for item in value for pair in _strings(item, key)]
    return [(key, value)] if isinstance(value, str) else []


if __name__ == "__main__":
    unittest.main()
