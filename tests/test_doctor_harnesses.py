"""`doctor --harnesses`: detected harnesses, installs, duplicated skills and overlapping Pharaohs hooks."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from pharaohs import doctor
from pharaohs.adapters import registry
from pharaohs.cli import main

ROOT = Path(__file__).resolve().parents[1]
HOOK = {"type": "command", "command": "python3 -m pharaohs.hooks claude-code pre-tool-use"}


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def skill(project: Path, directory: str, name: str) -> None:
    write(project / directory / name / "SKILL.md", f"---\nname: {name}\ndescription: x\n---\n")


def settings(*commands: dict[str, str]) -> str:
    return json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": list(commands)}]}})


class SurveyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.project = Path(self.temp.name)
        # Never read the real Claude Code configuration from a test.
        patcher = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.project / "no-config")})
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def survey(self) -> dict[str, object]:
        return doctor.survey(self.project)

    def test_an_empty_project_is_clean(self) -> None:
        report = doctor.survey(self.project, environ={"PATH": "", "CLAUDE_CONFIG_DIR": str(self.project / "none")})
        empty: dict[str, list[object]] = {"detected": [], "binaries": [], "plugins": [], "installs": []}
        self.assertEqual(report, {**empty, "duplicates": [], "hooks": []})
        self.assertTrue(all(check["ok"] for check in doctor.checks(report)))

    def test_installs_are_listed(self) -> None:
        adapter = registry()["claude-code"]
        adapter.install(ROOT, self.project)
        report = doctor.survey(self.project)
        self.assertEqual([item["agent"] for item in report["installs"]], ["claude-code"])
        self.assertIn("claude-code", [item["agent"] for item in report["detected"]])
        write(self.project / ".pharaohs/installs/codex.json", "{not json")
        problems = [c for c in doctor.checks(doctor.survey(self.project)) if not c["ok"]]
        self.assertEqual([c["name"] for c in problems], ["installs"])

    def test_a_skill_one_harness_reads_twice_is_a_duplicate(self) -> None:
        skill(self.project, ".claude/skills", "risk-assessment")
        skill(self.project, ".agents/skills", "risk-assessment")
        report = doctor.survey(self.project)
        agents = {d["agent"] for d in report["duplicates"]}
        self.assertEqual(agents, {"copilot"})  # Claude Code and Codex each read one of the two
        failing = [c["name"] for c in doctor.checks(report) if not c["ok"]]
        self.assertEqual(failing, ["duplicate-skills"])

    def test_one_copy_per_harness_is_fine(self) -> None:
        skill(self.project, ".claude/skills", "risk-assessment")
        skill(self.project, ".gemini/skills", "browser-qa")
        self.assertEqual(doctor.survey(self.project)["duplicates"], [])

    def test_one_pharaohs_hook_is_reported_two_overlap(self) -> None:
        write(self.project / ".claude/settings.json", settings(HOOK))
        report = doctor.survey(self.project)
        self.assertEqual(report["hooks"][0]["agent"], "claude-code")
        self.assertFalse(report["hooks"][0]["overlap"])
        write(self.project / ".claude/settings.local.json", settings(HOOK))
        report = doctor.survey(self.project)
        self.assertTrue(report["hooks"][0]["overlap"])
        self.assertEqual([c["name"] for c in doctor.checks(report) if not c["ok"]], ["pharaohs-hooks"])

    def test_files_that_install_hooks_writes_are_found_once_each(self) -> None:
        from pharaohs.adapters import hook_files

        for agent in ("codex", "copilot", "goose", "windsurf", "kiro"):
            for item in hook_files.configs(agent):
                write(self.project / item.path, json.dumps(item.data))
        found = {entry["agent"]: entry for entry in doctor.survey(self.project)["hooks"]}
        self.assertEqual(sorted(found), ["codex", "copilot", "goose", "kiro", "windsurf"])
        for agent, entry in found.items():
            self.assertFalse(entry["overlap"], agent)  # Copilot's bash and powershell keys are one hook

    def test_pharaohs_installs_do_not_duplicate_skills_among_themselves(self) -> None:
        adapters = registry()
        for agent in ("codex", "gemini-cli", "qwen-code", "goose", "copilot", "cursor"):
            adapters[agent].install(ROOT, self.project)
        self.assertEqual(doctor.survey(self.project)["duplicates"], [])
        for agent in ("gemini-cli", "goose", "copilot"):
            adapters[agent].uninstall(self.project)
        adapters["codex"].uninstall(self.project)

    def plugin_config(self) -> dict[str, str]:
        config = self.project / "claude-config"
        write(
            config / "plugins" / "installed_plugins.json",
            json.dumps({"version": 2, "plugins": {"pharaohs@pharaohs-local": [{"scope": "user"}]}}),
        )
        return {"CLAUDE_CONFIG_DIR": str(config), "PATH": ""}

    def test_the_claude_code_plugin_is_seen_read_only(self) -> None:
        environ = self.plugin_config()
        report = doctor.survey(self.project, environ=environ)
        self.assertEqual(report["plugins"], [{"agent": "claude-code", "plugin": "pharaohs@pharaohs-local"}])
        self.assertTrue(all(check["ok"] for check in doctor.checks(report)))

    def test_plugin_and_project_hook_overlap(self) -> None:
        environ = self.plugin_config()
        write(self.project / ".claude/settings.json", settings(HOOK))
        report = doctor.survey(self.project, environ=environ)
        self.assertTrue(report["hooks"][0]["overlap"])

    def test_plugin_and_project_install_load_the_canon_twice(self) -> None:
        environ = self.plugin_config()
        registry()["claude-code"].install(ROOT, self.project)
        failed = [c["name"] for c in doctor.checks(doctor.survey(self.project, environ=environ)) if not c["ok"]]
        self.assertEqual(failed, ["duplicate-skills"])

    def test_a_disabled_plugin_is_not_counted(self) -> None:
        environ = self.plugin_config()
        write(
            Path(environ["CLAUDE_CONFIG_DIR"]) / "settings.json",
            json.dumps({"enabledPlugins": {"pharaohs@pharaohs-local": False}}),
        )
        self.assertEqual(doctor.survey(self.project, environ=environ)["plugins"], [])

    def test_binaries_on_path_are_listed(self) -> None:
        bin_dir = self.project / "bin"
        name = "codex.exe" if os.name == "nt" else "codex"
        write(bin_dir / name, "")
        (bin_dir / name).chmod(0o755)
        environ = {"PATH": str(bin_dir), "CLAUDE_CONFIG_DIR": str(self.project / "none"), "PATHEXT": ".EXE"}
        report = doctor.survey(self.project, environ=environ)
        self.assertEqual([b["agent"] for b in report["binaries"]], ["codex"])

    def test_a_skill_the_harness_already_reads_elsewhere_is_not_written_again(self) -> None:
        adapters = registry()
        adapters["claude-code"].install(ROOT, self.project)
        for agent in ("copilot", "cline"):
            result = adapters[agent].install(ROOT, self.project)
            self.assertTrue(result.already, agent)
        self.assertEqual(doctor.survey(self.project)["duplicates"], [])
        for agent in ("cline", "copilot", "claude-code"):
            adapters[agent].uninstall(self.project)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_skills_shared_with_claude_code_survive_its_uninstall(self) -> None:
        # Gate 3 spec re-review: copilot skipped its copies, then lost them when claude-code was uninstalled.
        adapters = registry()
        adapters["claude-code"].install(ROOT, self.project)
        adapters["copilot"].install(ROOT, self.project)
        adapters["claude-code"].uninstall(self.project)
        self.assertTrue(list((self.project / ".claude" / "skills").rglob("SKILL.md")))
        self.assertTrue(all(check["ok"] for check in adapters["copilot"].doctor(self.project)))
        adapters["copilot"].uninstall(self.project)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_installing_claude_code_after_copilot_reports_the_double_load(self) -> None:
        adapters = registry()
        adapters["copilot"].install(ROOT, self.project)
        with redirect_stdout(io.StringIO()) as out:
            main(["install", "--agent", "claude-code", "--project", str(self.project), "--root", str(ROOT)])
        self.assertIn("copilot also reads these skills and now loads them twice", out.getvalue())
        self.assertNotEqual(doctor.survey(self.project)["duplicates"], [])
        adapters["claude-code"].uninstall(self.project)
        self.assertEqual(adapters["claude-code"].install(ROOT, self.project).doubled, ["copilot"])
        self.assertEqual(adapters["cline"].install(ROOT, self.project).doubled, [])

    def test_other_hooks_and_unreadable_files_are_ignored(self) -> None:
        write(self.project / ".claude/settings.json", settings({"type": "command", "command": "npm run lint"}))
        write(self.project / ".codex/hooks.json", "{broken")
        self.assertEqual(doctor.survey(self.project)["hooks"], [])

    def test_cli(self) -> None:
        write(self.project / ".claude/settings.json", settings(HOOK, HOOK))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["doctor", str(self.project), "--harnesses", "--json"]), 1)
        self.assertTrue(json.loads(out.getvalue())["survey"]["hooks"][0]["overlap"])
        (self.project / ".claude/settings.json").unlink()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["doctor", str(self.project), "--harnesses"]), 0)


if __name__ == "__main__":
    unittest.main()
