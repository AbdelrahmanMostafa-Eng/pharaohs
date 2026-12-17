"""`doctor --harnesses`: detected harnesses, installs, duplicated skills and overlapping Pharaohs hooks."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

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

    def tearDown(self) -> None:
        self.temp.cleanup()

    def survey(self) -> dict[str, object]:
        return doctor.survey(self.project)

    def test_an_empty_project_is_clean(self) -> None:
        report = doctor.survey(self.project)
        self.assertEqual(report, {"detected": [], "installs": [], "duplicates": [], "hooks": []})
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

    def test_other_hooks_and_unreadable_files_are_ignored(self) -> None:
        write(self.project / ".claude/settings.json", settings({"type": "command", "command": "npm run lint"}))
        write(self.project / ".codex/hooks.json", "{broken")
        self.assertEqual(doctor.survey(self.project)["hooks"], [])

    def test_cli(self) -> None:
        write(self.project / ".claude/settings.json", settings(HOOK, HOOK))
        self.assertEqual(main(["doctor", str(self.project), "--harnesses", "--json"]), 1)
        (self.project / ".claude/settings.json").unlink()
        self.assertEqual(main(["doctor", str(self.project), "--harnesses"]), 0)


if __name__ == "__main__":
    unittest.main()
