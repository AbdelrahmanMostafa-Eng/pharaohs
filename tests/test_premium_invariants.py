import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pharaohs.cli import main
from pharaohs.cli_tools import initialize
from pharaohs.project_policy import builtin_packs, load_policy, local_path, read_document, set_pack, span, validate_pack
from pharaohs.skill_audit import inspect_text


class InvariantTests(unittest.TestCase):
    def test_generated_tasks(self):
        from tools.fuzz import run

        self.assertEqual(run(441, 50)["failures"], [])

    def test_normalized_columns(self):
        self.assertEqual(
            [(r["rule"], r["column"]) for r in inspect_text("é: \uff33\uff4b\uff49\uff50 the tests.", "SKILL.md")],
            [("conflict", 4)],
        )

    def test_pack_validation(self):
        for kind in ("duplicate", "unknown", "wrong", "uncovered", "no-negative", "version"):
            data = builtin_packs()["payments"]
            if kind == "duplicate":
                data["rules"] *= 2
            elif kind == "unknown":
                data["rules"][0]["declaration_ids"] = ["D98"]
            elif kind == "wrong":
                data["tests"][1]["signals"] = ["settlement"]
            elif kind == "uncovered":
                data["tests"] = data["tests"][1:]
            elif kind == "no-negative":
                data["tests"] = data["tests"][:1]
            else:
                data["schema_version"] = True
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate_pack(data)

    def test_bounds_and_paths(self):
        self.assertEqual(span(r"open docs\guide.md", "docs/*.md"), (5, 18))
        self.assertIsNone(span("open docs.txt", "docs/*.md"))
        for bad in ("", "//host/share", "https://example.invalid"):
            with self.assertRaises(ValueError):
                local_path(bad)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / "large"
            file.write_bytes(b"X" * 1_048_577)
            with self.assertRaises(ValueError):
                read_document(file)
            with self.assertRaises(FileNotFoundError):
                load_policy(root / "missing.toml", optional=False)

    def test_install_conflicts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            set_pack(root, "payments", True)
            set_pack(root, "payments", True)
            data = builtin_packs()["payments"]
            data["declarations"][0]["statement"] = "A different rule."
            file = root / "custom.json"
            file.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                set_pack(root, str(file), True)
            with self.assertRaises(ValueError):
                set_pack(root, "../wrong", False)
            config = root / "pharaohs.toml"
            config.write_text('packs=["payments"]', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_policy(config)
            set_pack(root, "payments", False)
            self.assertEqual(load_policy(config).packs, ("payments",))
            config.write_text(('[[rules]]\nid="same"\nlevel="low"\npattern="read"\n') * 2, encoding="utf-8")
            with self.assertRaises(ValueError):
                load_policy(config)

    def test_init_failures(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            private = root / ".pharaohs"
            private.write_text("reserved", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                initialize(root)
            private.unlink()
            private.mkdir()
            lock = private / "init.lock"
            lock.touch()
            with self.assertRaises(ValueError):
                initialize(root)
            lock.unlink()
            (root / "pharaohs.toml").write_text("# custom", encoding="utf-8")
            (root / ".gitignore").write_bytes(b"one\r\ntwo")
            initialize(root)
            self.assertEqual((root / "pharaohs.toml").read_bytes(), b"# custom")
            self.assertEqual((root / ".gitignore").read_bytes(), b"one\r\ntwo\r\n/.pharaohs/\r\n")

    def test_documented_commands(self):
        cases = [
            (["explain", "baseline.read"], "id", "baseline.read"),
            (["pack", "validate", "payments"], "command", "pack validate"),
            (["selftest"], "ok", True),
        ]
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            for args, key, value in cases:
                stream = io.StringIO()
                with contextlib.redirect_stdout(stream):
                    self.assertEqual(main([*args, "--json"]), 0)
                self.assertEqual(json.loads(stream.getvalue())[key], value)


@unittest.skipIf(os.name == "nt", "the top-level aliases are a POSIX layout")
class SystemAliasTests(unittest.TestCase):
    """macOS ships /var, /tmp and /etc as links into /private; its temporary folders live under /var."""

    def test_a_top_level_system_link_is_not_a_planted_link(self):
        top = Path(Path.cwd().anchor) / "var"
        real = Path.is_symlink
        with mock.patch.object(Path, "is_symlink", lambda self: self == top or real(self)):
            self.assertEqual(local_path(str(top / "folders" / "x")), top / "folders" / "x")

    def test_a_link_below_the_top_level_is_still_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            linked = Path(directory) / "inner"
            real = Path.is_symlink
            with (
                mock.patch.object(Path, "is_symlink", lambda self: self == linked or real(self)),
                self.assertRaisesRegex(ValueError, "linked path is unsupported"),
            ):
                local_path(str(linked / "x"))

    def test_a_top_level_link_someone_else_made_is_refused(self):
        top = Path(Path.cwd().anchor) / "var"
        real_link, real_lstat = Path.is_symlink, Path.lstat
        owned = mock.Mock(st_uid=1000)
        with (
            mock.patch.object(Path, "is_symlink", lambda self: self == top or real_link(self)),
            mock.patch.object(Path, "lstat", lambda self: owned if self == top else real_lstat(self)),
            self.assertRaisesRegex(ValueError, "linked path is unsupported"),
        ):
            local_path(str(top / "x"))


class WindowsLinkTests(unittest.TestCase):
    """On Windows every file reports owner 0, so no link or junction counts as a system alias there."""

    def refused(self, windows: bool) -> bool:
        """A top-level link whose owner reads as 0, as every file does on Windows, with the Windows rule on or off."""
        top = Path(Path.cwd().anchor) / "proj"
        real_link, real_lstat = Path.is_symlink, Path.lstat
        root_owned = os.stat_result((0o120777, 0, 0, 1, 0, 0, 0, 0, 0, 0))  # a link, owner 0
        with (
            mock.patch.object(Path, "is_symlink", lambda self: self == top or real_link(self)),
            mock.patch.object(Path, "lstat", lambda self: root_owned if self == top else real_lstat(self)),
            mock.patch("pharaohs.project_policy.WINDOWS", windows),
        ):
            try:
                local_path(str(top / "x"))
            except ValueError as error:
                return "linked path is unsupported" in str(error)
        return False

    def test_a_top_level_junction_on_windows_is_refused(self):
        self.assertTrue(self.refused(windows=True))

    @unittest.skipIf(os.name == "nt", "the system-alias rule is POSIX only")
    def test_the_same_link_off_windows_is_a_system_alias(self):
        # Shows the test above can fail: without the Windows rule, owner 0 is taken for macOS's /var.
        self.assertFalse(self.refused(windows=False))
