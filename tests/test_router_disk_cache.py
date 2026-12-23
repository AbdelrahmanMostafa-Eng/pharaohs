import contextlib
import io
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from test_cli import VALID_SKILL

from pharaohs.cli import main
from pharaohs.skilllib import router


class RouterDiskTests(unittest.TestCase):
    def test_disk_round_trip_change_and_damage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "skills/testing/example-skill/SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text(VALID_SKILL, encoding="utf-8")
            (root / ".pharaohs").mkdir()

            def run(*extra):
                stream = io.StringIO()
                with patch.object(router, "_CACHE", None), contextlib.redirect_stdout(stream):
                    self.assertEqual(main(["route", "testing example", "--root", directory, *extra]), 0)
                return json.loads(stream.getvalue())

            expected = run("--no-cache")
            self.assertEqual(run(), expected)
            file = root / ".pharaohs/router-index-v1.json"
            before = file.read_bytes()
            with patch.object(router._Index, "__init__", side_effect=AssertionError("rebuilt valid cache")):
                self.assertEqual(run(), expected)
            file.write_text("broken", encoding="utf-8")
            self.assertEqual(run(), expected)
            path.write_text(
                VALID_SKILL.replace("Perform an example testing task.", "Review an invoice."), encoding="utf-8"
            )
            self.assertEqual(run(), run("--no-cache"))
            self.assertNotEqual(before, file.read_bytes())

    def test_long_cli_input_fails_promptly(self):
        for text in ("a" * 150000, "word " * 30000, "'\\\"" * 50000):
            with self.subTest(prefix=text[:4]), contextlib.redirect_stderr(io.StringIO()):
                started = time.perf_counter()
                self.assertEqual(main(["assess", text]), 1)
                self.assertLess(time.perf_counter() - started, 1)
