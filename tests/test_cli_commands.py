"""Every CLI command through ``main(argv)`` on a small repository, plus output piped to a closed reader."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pharaohs.cli import main

ROOT = Path(__file__).parents[1]
BODY = (
    "# {name}\n\n## When to Use\n\nUse when the request needs {name} with clear inputs at hand.\n\n"
    "## Procedure\n\n1. Collect the inputs.\n2. Do the work.\n3. Record the result.\n\n"
    "## Verification\n\n- Run `make check` and confirm it exits 0.\n"
)


def _skill(identifier: str, name: str, keywords: list[str], status: str = "experimental") -> str:
    domain, slug = identifier.split(".")
    words = "".join(f"  - {k}\n" for k in keywords)
    return (
        f"---\nid: {identifier}\nname: {name}\nslug: {slug}\nversion: 1.0.0\nstatus: {status}\n"
        f"summary: {name} for teams.\ndescription: Use when a request needs {name.lower()}.\n"
        f"domains:\n  - {domain}\ncapabilities:\n  - analysis\nskill_type: procedure\nkeywords:\n{words}"
        "inputs:\n  - request\noutputs:\n  - result\nrisk:\n  level: low\n  confirmation: never\n"
        "compatible_harnesses:\n  - generic\n  - claude-code\n---\n" + BODY.format(name=name)
    )


def _repo(directory: str) -> Path:
    root = Path(directory)
    for name in ("README.md", "AGENTS.md", "LICENSE", "CONTRIBUTING.md", "pyproject.toml"):
        shutil.copy(ROOT / name, root / name)
    shutil.copytree(ROOT / "schemas", root / "schemas")
    for identifier, name, keywords in (
        ("testing.flaky-test-triage", "Flaky Test Triage", ["flaky", "test"]),
        ("writing.release-notes", "Release Notes", ["release", "notes", "changelog"]),
        ("data.query-optimizer", "Query Optimizer", ["sql", "query", "index"]),
    ):
        folder = root / "skills" / identifier.split(".")[0] / identifier.split(".")[1]
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(_skill(identifier, name, keywords), encoding="utf-8")
    return root


def _run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 2
            err.write(str(stop.code))
    return code, out.getvalue(), err.getvalue()


class CommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._directory = tempfile.TemporaryDirectory()
        cls.root = _repo(cls._directory.name)
        cls.r = str(cls.root)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._directory.cleanup()

    def test_assess_outputs(self) -> None:
        code, out, _ = _run("assess", "drop the production database")
        self.assertEqual((code, json.loads(out)["risk_level"]), (0, "critical"))
        code, out, _ = _run("assess", "--text", "fix a typo", "--human")
        self.assertEqual(code, 0)
        self.assertIn("low", out)
        self.assertNotEqual(_run("assess")[0], 0)

    def test_validate_index_and_doctor(self) -> None:
        self.assertEqual(_run("index", self.r)[0], 0)
        code, out, _ = _run("validate", self.r, "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["errors"], 0)
        self.assertEqual(_run("validate", self.r)[0], 0)
        code, out, _ = _run("doctor", self.r, "--json")
        self.assertIn("checks", json.loads(out))
        self.assertIn(code, (0, 1))
        self.assertIn(_run("doctor", self.r)[0], (0, 1))

    def test_skills_filters(self) -> None:
        code, out, _ = _run("skills", self.r, "--domain", "testing")
        self.assertEqual([row["id"] for row in json.loads(out)], ["testing.flaky-test-triage"])
        code, out, _ = _run("skills", self.r, "--status", "stable", "--human")
        self.assertEqual((code, out), (0, ""))

    def test_search_route_and_inspect(self) -> None:
        code, out, _ = _run("search", "flaky test keeps failing", "--root", self.r)
        self.assertEqual(json.loads(out)[0]["id"], "testing.flaky-test-triage")
        code, out, _ = _run("search", "flaky test", "--root", self.r, "--human")
        self.assertIn("testing.flaky-test-triage", out)
        code, out, _ = _run("route", "write the release notes", "--root", self.r)
        self.assertEqual(json.loads(out)["selected"][0]["id"], "writing.release-notes")
        code, out, _ = _run("route", "lorem ipsum dolor sit amet", "--root", self.r, "--human")
        self.assertIn("no confident match", out)
        code, out, _ = _run("inspect", "data.query-optimizer", "--root", self.r, "--json")
        self.assertEqual(json.loads(out)["record"]["id"], "data.query-optimizer")
        code, out, _ = _run("inspect", "data.query-optimizer", "--root", self.r)
        self.assertEqual(code, 0)
        self.assertIn("## Procedure", out)
        self.assertNotEqual(_run("inspect", "no.such-skill", "--root", self.r)[0], 0)

    def test_evaluate_policy_and_routing(self) -> None:
        code, out, _ = _run("evaluate", str(ROOT / "evaluation" / "scenarios.json"), "--json")
        self.assertEqual(code, 0)
        self.assertGreater(json.loads(out)["total"], 0)
        routing = Path(self.r, "routing.json")
        routing.write_text(
            json.dumps(
                {
                    "format": "pharaohs.routing-scenarios/v1",
                    "scenarios": [
                        {"id": "R-1", "query": "triage the flaky test", "expected": ["testing.flaky-test-triage"]},
                        {"id": "R-2", "query": "lorem ipsum dolor sit amet", "expected": []},
                    ],
                }
            ),
            encoding="utf-8",
        )
        code, out, _ = _run("evaluate", "--routing", str(routing), "--root", self.r, "--min-recall", "1")
        self.assertEqual(code, 0, out)
        self.assertIn("recall@3", out)
        code, out, _ = _run("evaluate", "--routing", str(routing), "--root", self.r, "--json")
        self.assertEqual(json.loads(out)["passed"], 2)

    def test_evidence(self) -> None:
        ledger = Path(self.r, "ledger.json")
        ledger.write_text(
            json.dumps(
                {
                    "change_summary": "c",
                    "rationale": "r",
                    "items": [{"kind": "test", "description": "suite", "outcome": "pass"}],
                }
            ),
            encoding="utf-8",
        )
        self.assertEqual(_run("evidence", str(ledger))[0], 0)
        code, out, _ = _run("evidence", str(ledger), "--require-approval", "--json")
        self.assertEqual(code, 1)
        self.assertTrue(json.loads(out)["findings"])

    def test_quality_and_intelligence(self) -> None:
        code, out, _ = _run("quality", self.r, "--skill", "writing.release-notes", "--json")
        self.assertEqual(json.loads(out)[0]["skill_id"], "writing.release-notes")
        code, out, _ = _run("quality", self.r)
        self.assertIn("needs work", out)
        code, out, _ = _run("quality", self.r, "--summary", "--json")
        self.assertEqual(json.loads(out)["skills"], 3)
        self.assertIn("| Tier |", _run("quality", self.r, "--summary")[1])
        for command in ("duplicates", "coverage", "relationships", "packs"):
            with self.subTest(command=command):
                code, out, _ = _run(command, self.r, "--json")
                self.assertEqual(code, 0)
                json.loads(out)
        everything = json.loads(_run("duplicates", self.r, "--all")[1])
        self.assertEqual(everything["shown"], everything["total"])

    def test_scan_text_output_and_bad_revision(self) -> None:
        code, out, _ = _run("scan", str(Path(self.r, "README.md")))
        self.assertEqual(code, 0)
        self.assertIn("0 finding(s)", out)
        code, _, err = _run("scan", "--diff=--not-a-revision", "--root", self.r)
        self.assertEqual(code, 2)
        self.assertIn("revision", err)

    def test_export_and_create_skill(self) -> None:
        with tempfile.TemporaryDirectory() as output:
            self.assertEqual(_run("export", "--agent", "generic", "--root", self.r, "--output", output)[0], 0)
            manifest = json.loads(Path(output, "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["count"], 3)
        with tempfile.TemporaryDirectory() as directory:  # its own repository, so other tests keep 3 skills
            code, out, _ = _run("create-skill", "writing.style-guide", "--root", directory)
            self.assertEqual(code, 0)
            self.assertTrue(Path(out.strip()).is_file())
            self.assertNotEqual(_run("create-skill", "writing.style-guide", "--root", directory)[0], 0)
            self.assertNotEqual(_run("create-skill", "nodomain", "--root", directory)[0], 0)


class BrokenPipeTests(unittest.TestCase):
    def test_closed_reader_leaves_no_traceback(self) -> None:
        env = {**os.environ, "PYTHONPATH": str(ROOT)}
        process = subprocess.Popen(
            [sys.executable, "-m", "pharaohs", "skills", str(ROOT), "--human"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        assert process.stdout is not None and process.stderr is not None
        process.stdout.readline()
        process.stdout.close()  # like `| head -1`
        stderr = process.stderr.read().decode("utf-8", "replace")
        process.wait(timeout=60)
        self.assertNotIn("Traceback", stderr)
        self.assertNotIn("BrokenPipeError", stderr)

    def test_only_a_pipe_is_guarded(self) -> None:
        """Third Gate 1 review: on a console or a file, EINVAL is a real error, not a closed reader."""
        import tempfile

        from pharaohs.cli import _guarded_stdout, _PipeGuard

        read_end, write_end = os.pipe()
        with open(write_end, "w", encoding="utf-8") as pipe, open(read_end, "rb"):
            self.assertIsInstance(_guarded_stdout(pipe, windows=True), _PipeGuard)
            self.assertIs(_guarded_stdout(pipe, windows=False), pipe)
        with tempfile.TemporaryFile("w", encoding="utf-8") as file:
            self.assertIs(_guarded_stdout(file, windows=True), file)
        captured = io.StringIO()
        self.assertIs(_guarded_stdout(captured, windows=True), captured)

    def test_only_a_failed_output_write_counts_as_a_closed_pipe(self) -> None:
        """Gate 1 reviews, finding 12: EINVAL means a closed pipe only when writing our own output fails."""
        import errno
        from unittest import mock

        from pharaohs.cli import _PipeGuard

        class Stream(io.StringIO):
            def __init__(self, error: OSError) -> None:
                super().__init__()
                self.error = error

            def write(self, text: str) -> int:
                raise self.error

        with self.assertRaises(BrokenPipeError):
            _PipeGuard(Stream(OSError(errno.EINVAL, "Invalid argument"))).write("x")
        with self.assertRaises(PermissionError):
            _PipeGuard(Stream(PermissionError(errno.EACCES, "Permission denied"))).write("x")
        guarded = _PipeGuard(io.StringIO())
        guarded.write("kept")
        self.assertEqual(guarded.getvalue(), "kept")  # everything else is passed through
        # An EINVAL raised anywhere else (a subprocess, a file operation) is a real error, with or without a name.
        for error in (OSError(errno.EINVAL, "Invalid argument"), OSError(errno.EINVAL, "Invalid argument", "x.json")):
            with (
                self.subTest(error=str(error)),
                mock.patch("pharaohs.cli._dispatch", side_effect=error),
                self.assertRaises(OSError),
            ):
                main(["skills", "."])


class OutputEncodingTests(unittest.TestCase):
    def test_text_outside_the_locale_code_page_survives_a_pipe(self) -> None:
        # A Windows pipe defaults to the ANSI code page (cp1252 here), which has no arrow character.
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory)
            skill = root / "skills" / "data" / "query-optimizer" / "SKILL.md"
            skill.write_text(skill.read_text(encoding="utf-8") + "\nPlan → index → measure.\n", encoding="utf-8")
            env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "cp1252"}
            done = subprocess.run(
                [sys.executable, "-m", "pharaohs", "inspect", "data.query-optimizer", "--root", str(root)],
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(done.returncode, 0, done.stderr.decode("utf-8", "replace"))
            self.assertIn("Plan → index → measure.", done.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
