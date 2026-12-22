"""Adapters render one source into each harness's native files, and install and remove them without residue."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from pharaohs import adapters
from pharaohs.cli import main
from pharaohs.schema import load_schema, validate_payload

ROOT = Path(__file__).resolve().parents[1]
CANON = json.loads((ROOT / "hieroglyphics" / "canon" / "canon.json").read_text(encoding="utf-8"))


def snapshot(directory: Path) -> dict[str, bytes]:
    return {
        path.relative_to(directory).as_posix(): (path.read_bytes() if path.is_file() else b"<dir>")
        for path in sorted(directory.rglob("*"))
    }


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as exit_:
            code = exit_.code if isinstance(exit_.code, int) else 1
    return code, out.getvalue(), err.getvalue()


class CapabilityDataTests(unittest.TestCase):
    def test_the_data_meets_its_schema_and_the_packaged_copy_matches(self) -> None:
        data = json.loads((ROOT / "hieroglyphics" / "rosetta" / "capabilities.json").read_text(encoding="utf-8"))
        schema = load_schema(ROOT / "schemas" / "harness-capabilities.schema.json")
        self.assertEqual(validate_payload(data, schema), [])
        self.assertEqual(data, json.loads(adapters.DATA.read_text(encoding="utf-8")))

    def test_every_harness_declares_all_ten_capabilities(self) -> None:
        harnesses = adapters.load_harnesses()
        self.assertGreaterEqual(len(harnesses), 20)
        for harness in harnesses.values():
            with self.subTest(harness=harness.id):
                self.assertEqual(tuple(harness.capabilities), adapters.CAPABILITY_FIELDS)
                self.assertTrue(set(harness.unverified) <= set(adapters.CAPABILITY_FIELDS) | {"config_env", "binary"})

    def test_the_four_original_targets_are_still_there(self) -> None:
        self.assertTrue({"claude-code", "cursor", "codex", "generic"} <= set(adapters.registry()))

    def test_a_snippet_sourced_harness_lists_what_is_unverified(self) -> None:
        for harness in adapters.load_harnesses().values():
            with self.subTest(harness=harness.id):
                if harness.evidence == "snippet":
                    self.assertTrue(harness.unverified)


class RenderTests(unittest.TestCase):
    def test_canon_skills_land_in_the_harness_skills_dir_byte_for_byte(self) -> None:
        adapter = adapters.registry()["claude-code"]
        files = {item.path: item.content for item in adapter.render(ROOT)}
        skill_files = [p for p in files if p.startswith(".claude/skills/") and p.endswith("/SKILL.md")]
        self.assertEqual(len({p.split("/")[2] for p in skill_files}), len(CANON["skills"]))
        sample = next(p for p in files if p.endswith("/human-approval/SKILL.md"))
        self.assertEqual(files[sample], (ROOT / "skills" / "core" / "human-approval" / "SKILL.md").read_bytes())

    def test_a_harness_without_a_skills_dir_renders_no_skills(self) -> None:
        aider = adapters.registry()["aider"]
        self.assertFalse([item for item in aider.render(ROOT) if item.path.endswith("SKILL.md")])


class InstallTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name)
        (self.project / "README.md").write_text("mine\n", encoding="utf-8")
        self.before = snapshot(self.project)
        self.adapter = adapters.registry()["claude-code"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_install_then_uninstall_leaves_nothing_behind(self) -> None:
        written = self.adapter.install(ROOT, self.project).written
        self.assertTrue(written)
        self.assertTrue((self.project / ".claude" / "skills").is_dir())
        self.assertTrue(all(check["ok"] for check in self.adapter.doctor(self.project)))
        removed, kept = self.adapter.uninstall(self.project)
        self.assertEqual(kept, [])
        self.assertEqual(sorted(removed), sorted(written))
        self.assertEqual(snapshot(self.project), self.before)

    def test_a_file_it_did_not_write_is_never_changed(self) -> None:
        target = self.project / ".claude" / "skills" / "human-approval" / "SKILL.md"
        target.parent.mkdir(parents=True)
        target.write_text("someone else's\n", encoding="utf-8")
        with self.assertRaisesRegex(adapters.AdapterError, "not written by Pharaohs"):
            self.adapter.install(ROOT, self.project)
        self.assertEqual(target.read_text(encoding="utf-8"), "someone else's\n")
        self.assertFalse((self.project / ".pharaohs").exists())

    def test_an_edited_file_is_kept_and_reported_on_uninstall(self) -> None:
        written = self.adapter.install(ROOT, self.project).written
        edited = self.project / written[0]
        edited.write_text("edited\n", encoding="utf-8")
        self.assertFalse(all(check["ok"] for check in self.adapter.doctor(self.project)))
        _removed, kept = self.adapter.uninstall(self.project)
        self.assertEqual(kept, [written[0]])
        self.assertEqual(edited.read_text(encoding="utf-8"), "edited\n")

    @unittest.skipIf(os.name == "nt", "creating symlinks needs extra rights on Windows")
    def test_a_symlink_out_of_the_project_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as elsewhere:
            (self.project / ".claude").symlink_to(elsewhere, target_is_directory=True)
            with self.assertRaisesRegex(adapters.AdapterError, "outside the project"):
                self.adapter.install(ROOT, self.project)
            self.assertEqual(list(Path(elsewhere).iterdir()), [])

    @unittest.skipIf(os.name == "nt", "creating symlinks needs extra rights on Windows")
    def test_an_install_record_that_is_a_link_out_of_the_project_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as elsewhere:
            records = self.project / ".pharaohs" / "installs"
            records.mkdir(parents=True)
            (records / f"{self.adapter.id}.json").symlink_to(Path(elsewhere) / "rec.json")
            with self.assertRaisesRegex(adapters.AdapterError, "link"):
                self.adapter.install(ROOT, self.project)
            self.assertEqual(list(Path(elsewhere).iterdir()), [])

    def test_a_corrupt_install_record_is_an_adapter_error(self) -> None:
        self.adapter.install(ROOT, self.project)
        record = self.project / ".pharaohs" / "installs" / f"{self.adapter.id}.json"
        record.write_text('{"format": "pharaohs.install', encoding="utf-8")
        with self.assertRaisesRegex(adapters.AdapterError, "not a readable install record"):
            self.adapter.uninstall(self.project)
        other = adapters.registry()["codex"]
        with self.assertRaisesRegex(adapters.AdapterError, "not a readable install record"):
            other.install(ROOT, self.project)

    def test_the_record_is_written_whole_or_not_at_all(self) -> None:
        real_replace = os.replace
        calls: list[tuple[str, str]] = []

        def spy(src: str, dst: str) -> None:
            calls.append((str(src), str(dst)))
            real_replace(src, dst)

        with unittest.mock.patch("pharaohs.adapters.os.replace", spy):
            self.adapter.install(ROOT, self.project)
        self.assertTrue(any(dst.endswith(f"{self.adapter.id}.json") for _src, dst in calls))
        self.assertEqual(
            [p.name for p in (self.project / ".pharaohs" / "installs").iterdir()], [f"{self.adapter.id}.json"]
        )

    def test_a_failed_record_write_leaves_the_old_record_and_no_temporary_file(self) -> None:
        self.adapter.install(ROOT, self.project)
        records = self.project / ".pharaohs" / "installs"
        before = (records / f"{self.adapter.id}.json").read_bytes()
        record = json.loads(before)
        with (
            unittest.mock.patch("pharaohs.adapters.os.replace", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            adapters._write_record(self.project, records / f"{self.adapter.id}.json", {**record, "files": []})
        self.assertEqual((records / f"{self.adapter.id}.json").read_bytes(), before)
        self.assertEqual([p.name for p in records.iterdir()], [f"{self.adapter.id}.json"])

    def test_a_record_without_a_dirs_list_is_an_adapter_error(self) -> None:
        self.adapter.install(ROOT, self.project)
        path = self.project / ".pharaohs" / "installs" / f"{self.adapter.id}.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        del record["dirs"]
        path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(adapters.AdapterError, "not a readable install record"):
            self.adapter.uninstall(self.project)

    def test_an_interrupted_install_can_be_uninstalled(self) -> None:
        failing = unittest.mock.patch("pathlib.Path.write_bytes", side_effect=OSError("disk full"))
        with failing, self.assertRaises(OSError):
            self.adapter.install(ROOT, self.project)
        self.adapter.uninstall(self.project)
        self.assertEqual(sorted(p.name for p in self.project.iterdir()), ["README.md"])

    def test_uninstall_keeps_a_record_of_edited_files(self) -> None:
        written = self.adapter.install(ROOT, self.project).written
        (self.project / written[0]).write_text("edited\n", encoding="utf-8")
        _removed, kept = self.adapter.uninstall(self.project)
        self.assertEqual(kept, [written[0]])
        record = self.adapter._record(self.project)
        self.assertEqual([entry["path"] for entry in record["files"]], [written[0]])
        checks = {check["name"]: check for check in self.adapter.doctor(self.project)}
        self.assertTrue(checks["installed"]["ok"])
        (self.project / written[0]).unlink()
        _removed, kept = self.adapter.uninstall(self.project)
        self.assertEqual(kept, [])
        self.assertFalse((self.project / written[0]).exists())
        self.assertFalse(self.adapter._record_path(self.project).exists())
        self.assertEqual(self.adapter.uninstall(self.project), ([], []))

    def test_a_skill_counts_as_loaded_elsewhere_only_when_every_file_matches(self) -> None:
        copilot = adapters.registry()["copilot"]
        files = [
            adapters.RenderedFile(".agents/skills/demo/SKILL.md", b"skill\n"),
            adapters.RenderedFile(".agents/skills/demo/notes.md", b"notes\n"),
        ]
        other = self.project / ".claude" / "skills" / "demo"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_bytes(b"skill\n")
        (other / "notes.md").write_bytes(b"edited\n")
        self.assertEqual(copilot._loaded_elsewhere(self.project, files), {})
        (other / "notes.md").write_bytes(b"notes\n")
        self.assertEqual(copilot._loaded_elsewhere(self.project, files), {"demo": ".claude/skills"})

    def test_uninstall_without_an_install_is_a_no_op(self) -> None:
        self.assertEqual(self.adapter.uninstall(self.project), ([], []))

    def test_a_second_install_is_a_no_op(self) -> None:
        written = self.adapter.install(ROOT, self.project).written
        before = snapshot(self.project)
        result = self.adapter.install(ROOT, self.project)
        self.assertEqual(result.written, [])
        self.assertEqual(set(result.already), set(written))
        self.assertEqual(snapshot(self.project), before)

    def test_detect_reports_project_markers_and_the_config_variable(self) -> None:
        (self.project / ".claude").mkdir()
        found = self.adapter.detect(self.project, environ={"CLAUDE_CONFIG_DIR": "/somewhere"})
        self.assertEqual(found["project"], [".claude"])
        self.assertEqual(found["config_dir"], "/somewhere")


class KiloCodeMergeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name)
        self.adapter = adapters.registry()["kilo-code"]
        self.seed_mcp = (
            "{\n"
            "  // the user's own setting\n"
            '  "autoApprove": true,\n'
            '  "mcp": {\n'
            '    "other": { "type": "local", "command": ["echo", "hi"] }\n'
            "  }\n"
            "}\n"
        )
        (self.project / ".kilo").mkdir()
        (self.project / ".kilo" / "kilo.jsonc").write_text(self.seed_mcp, encoding="utf-8", newline="\n")
        (self.project / "AGENTS.md").write_text("# Project\n\nkeep me\n", encoding="utf-8", newline="\n")
        self.before = snapshot(self.project)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_install_with_mcp_does_not_claim_the_project_file_is_unwritten(self) -> None:
        code, out, err = run(
            "install",
            "--agent",
            "kilo-code",
            "--mcp",
            "--root",
            str(ROOT),
            "--project",
            str(self.project),
        )
        self.assertEqual(code, 0, err)
        self.assertIn("Installed", out)
        self.assertTrue((self.project / ".kilo" / "kilo.jsonc").is_file())
        self.assertNotIn("not written: .kilo/kilo.jsonc", out)

    def test_install_with_mcp_and_uninstall_restore_the_seeded_files_byte_for_byte(self) -> None:
        result = self.adapter.install(ROOT, self.project, mcp=True)
        self.assertIn("AGENTS.md", result.written)
        self.assertIn(".kilo/kilo.jsonc", result.written)
        merged_mcp = (self.project / ".kilo" / "kilo.jsonc").read_text(encoding="utf-8")
        self.assertIn("pharaohs", merged_mcp)
        self.assertIn("autoApprove", merged_mcp)
        self.assertIn("// the user's own setting", merged_mcp)
        self.assertIn("keep me", (self.project / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertTrue(all(check["ok"] for check in self.adapter.doctor(self.project)))
        removed, kept = self.adapter.uninstall(self.project)
        self.assertEqual(kept, [])
        self.assertEqual(snapshot(self.project), self.before)
        self.assertIn(".kilo/kilo.jsonc", removed)
        self.assertIn("AGENTS.md", removed)

    def test_uninstall_removes_only_the_pharaohs_key_when_the_user_edited_the_file(self) -> None:
        self.adapter.install(ROOT, self.project, mcp=True)
        target = self.project / ".kilo" / "kilo.jsonc"
        text = target.read_text(encoding="utf-8")
        target.write_text(text.rstrip()[:-1] + ',\n  "extra": 1\n}\n', encoding="utf-8", newline="\n")
        removed, kept = self.adapter.uninstall(self.project)
        self.assertEqual(kept, [])
        self.assertIn(".kilo/kilo.jsonc", removed)
        after = target.read_text(encoding="utf-8")
        self.assertNotIn("pharaohs", after)
        self.assertIn("extra", after)
        self.assertIn("autoApprove", after)
        self.assertIsNotNone(adapters._jsonc_loads(after))
        self.assertEqual((self.project / "AGENTS.md").read_text(encoding="utf-8"), "# Project\n\nkeep me\n")

    def test_install_without_mcp_leaves_the_mcp_file_alone_and_uninstall_restores_it(self) -> None:
        self.adapter.install(ROOT, self.project)
        self.assertEqual((self.project / ".kilo" / "kilo.jsonc").read_text(encoding="utf-8"), self.seed_mcp)
        self.assertIn("keep me", (self.project / "AGENTS.md").read_text(encoding="utf-8"))
        self.adapter.uninstall(self.project)
        self.assertEqual(snapshot(self.project), self.before)

    def test_install_twice_does_not_duplicate_the_merged_entry(self) -> None:
        self.adapter.install(ROOT, self.project, mcp=True)
        before = snapshot(self.project)
        result = self.adapter.install(ROOT, self.project, mcp=True)
        self.assertEqual(result.written, [])
        self.assertEqual(snapshot(self.project), before)
        text = (self.project / ".kilo" / "kilo.jsonc").read_text(encoding="utf-8")
        self.assertEqual(text.count('"pharaohs":'), 1)


class CopilotMergeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name)
        self.adapter = adapters.registry()["copilot"]
        (self.project / ".github" / "hooks").mkdir(parents=True)
        (self.project / ".github" / "workflows").mkdir()
        (self.project / ".github" / "copilot-instructions.md").write_bytes(
            b"# Existing instructions\r\n\r\nKeep this text.\r\n"
        )
        (self.project / ".github" / "mcp.json").write_bytes(
            b'{\n  // User-owned config\n  "mcpServers": { "other": { "command": "other" } },\n'
            b'  "custom": true\n}\n'
        )
        (self.project / ".github" / "hooks" / "custom.json").write_text('{"custom": true}\n', encoding="utf-8")
        (self.project / ".github" / "workflows" / "ci.yml").write_text("name: keep\n", encoding="utf-8")
        (self.project / "AGENTS.md").write_text("# Existing agent guidance\n", encoding="utf-8")
        self.instructions = self.project / ".github" / "copilot-instructions.md"
        os.chmod(self.instructions, 0o640)
        self.before = self.full_snapshot()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def full_snapshot(self) -> dict[str, tuple[str, int, bytes | None]]:
        return {
            path.relative_to(self.project).as_posix(): (
                "file" if path.is_file() else "dir",
                path.stat().st_mode & 0o777,
                path.read_bytes() if path.is_file() else None,
            )
            for path in sorted(self.project.rglob("*"))
        }

    def test_install_merges_existing_files_and_uninstall_restores_exact_tree(self) -> None:
        result = self.adapter.install(ROOT, self.project, hooks=True, mcp=True)
        self.assertIn(".github/hooks/pharaohs.json", result.written)
        instructions = self.instructions.read_text(encoding="utf-8")
        self.assertIn("# Existing instructions", instructions)
        self.assertIn("BEGIN PHARAOHS MANAGED RULES", instructions)
        self.assertIn('"custom": true', (self.project / ".github" / "mcp.json").read_text(encoding="utf-8"))
        self.assertIn("// User-owned config", (self.project / ".github" / "mcp.json").read_text(encoding="utf-8"))
        merged_mcp = adapters._jsonc_loads((self.project / ".github" / "mcp.json").read_text(encoding="utf-8"))
        self.assertIn("other", merged_mcp["mcpServers"])
        self.assertIn("pharaohs", merged_mcp["mcpServers"])
        self.assertEqual(
            (self.project / ".github" / "hooks" / "custom.json").read_text(encoding="utf-8"), '{"custom": true}\n'
        )
        self.assertEqual((self.project / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"), "name: keep\n")
        self.assertTrue(all(check["ok"] for check in self.adapter.doctor(self.project)))

        removed, kept = self.adapter.uninstall(self.project)
        self.assertEqual(kept, [])
        self.assertEqual(sorted(removed), sorted(result.written))
        self.assertEqual(self.full_snapshot(), self.before)
        self.assertEqual(self.adapter.uninstall(self.project), ([], []))

    def test_repeated_install_does_not_duplicate_managed_entries(self) -> None:
        first = self.adapter.install(ROOT, self.project, hooks=True, mcp=True)
        after_first = self.full_snapshot()
        second = self.adapter.install(ROOT, self.project, hooks=True, mcp=True)
        self.assertEqual(second.written, [])
        self.assertEqual(set(second.already), set(first.written))
        self.assertEqual(self.full_snapshot(), after_first)
        self.assertEqual(
            (self.instructions.read_text(encoding="utf-8").count("BEGIN PHARAOHS MANAGED RULES")), 1
        )
        merged = adapters._jsonc_loads((self.project / ".github" / "mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(list(merged["mcpServers"]).count("pharaohs"), 1)


class RulesFileTests(unittest.TestCase):
    def test_an_existing_rules_file_is_left_alone_and_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "AGENTS.md").write_text("the project's own rules\n", encoding="utf-8")
            result = adapters.registry()["codex"].install(ROOT, project)
            self.assertEqual(result.skipped, ["AGENTS.md"])
            self.assertEqual((project / "AGENTS.md").read_text(encoding="utf-8"), "the project's own rules\n")
            adapters.registry()["codex"].uninstall(project)
            self.assertEqual(sorted(p.name for p in project.iterdir()), ["AGENTS.md"])

    def test_two_harnesses_share_identical_files_and_each_uninstall_keeps_the_others(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            codex, generic = adapters.registry()["codex"], adapters.registry()["generic"]
            codex.install(ROOT, project)
            self.assertEqual(generic.install(ROOT, project).written, [])  # same AGENTS.md and .agents/skills
            codex.uninstall(project)
            self.assertTrue((project / "AGENTS.md").is_file())
            self.assertTrue(all(check["ok"] for check in generic.doctor(project)))
            generic.uninstall(project)
            self.assertEqual(list(project.iterdir()), [])


class CliTests(unittest.TestCase):
    def test_export_still_writes_the_full_catalog_and_now_the_native_files(self) -> None:
        for agent in ("claude-code", "cursor", "codex", "generic"):
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as output:
                code, _out, _ = run("export", "--agent", agent, "--root", str(ROOT), "--output", output)
                self.assertEqual(code, 0)
                manifest = json.loads(Path(output, "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["agent"], agent)
                self.assertTrue(Path(output, "skills").is_dir())
                for path in manifest["native"]:
                    self.assertTrue(Path(output, path).is_file(), path)

    def test_install_doctor_and_uninstall_from_the_command_line(self) -> None:
        with tempfile.TemporaryDirectory() as project:
            code, out, _ = run("install", "--agent", "codex", "--root", str(ROOT), "--project", project)
            self.assertEqual(code, 0, out)
            self.assertTrue(Path(project, ".agents", "skills").is_dir())
            code, out, _ = run("doctor", project, "--agent", "codex", "--json")
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(out)["ok"])
            code, out, _ = run("uninstall", "--agent", "codex", "--project", project)
            self.assertEqual(code, 0)
            self.assertEqual(list(Path(project).iterdir()), [])
            code, out, _ = run("uninstall", "--agent", "codex", "--project", project)
            self.assertEqual(code, 0)
            self.assertEqual(list(Path(project).iterdir()), [])
            code, out, _ = run("uninstall", "--agent", "codex", "--project", project)
            self.assertEqual(code, 0)
            self.assertEqual(list(Path(project).iterdir()), [])

    def test_an_unknown_agent_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            self.assertNotEqual(run("export", "--agent", "nope", "--root", str(ROOT), "--output", output)[0], 0)


if __name__ == "__main__":
    unittest.main()
