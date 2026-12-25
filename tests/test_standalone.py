"""Pharaohs works away from its own checkout: as an installed package and as the single-file zipapp.

Each test runs the CLI from an empty directory with only the package on the path, the way a user who
installed Pharaohs (or downloaded ``pharaohs.pyz``) runs it in their own project.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipapp
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _copy_package(target: Path) -> None:
    shutil.copytree(
        REPO / "pharaohs",
        target / "pharaohs",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )


class _Standalone:
    """Shared checks; subclasses say how the command is started."""

    work: Path
    project: Path

    def command(self) -> list[str]:
        raise NotImplementedError

    def env(self) -> dict[str, str]:
        env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
        env["PHARAOHS_CACHE_DIR"] = str(self.work / "cache")
        return env

    def run_cli(self, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [*self.command(), *args],
            cwd=self.project,
            input=stdin,
            capture_output=True,
            encoding="utf-8",
            env=self.env(),
            check=False,
            timeout=120,
        )

    def ok(self, *args: str, stdin: str | None = None) -> str:
        done = self.run_cli(*args, stdin=stdin)
        assert done.returncode == 0, f"{args} exited {done.returncode}\n{done.stdout}\n{done.stderr}"
        return done.stdout

    def test_assess(self) -> None:
        payload = json.loads(self.ok("assess", "--text", "drop the production users table"))
        assert payload["risk_level"] in {"high", "critical"}, payload["risk_level"]

    def test_install_writes_the_canon_and_rules(self) -> None:
        self.ok("install", "--agent", "claude-code", "--project", ".")
        assert (self.project / "AGENTS.md").is_file()
        skills = list((self.project / ".claude" / "skills").glob("*/SKILL.md"))
        assert len(skills) >= 10, skills
        self.ok("uninstall", "--agent", "claude-code", "--project", ".")
        assert not (self.project / "AGENTS.md").exists()

    def test_search_finds_canon_skills(self) -> None:
        results = json.loads(self.ok("search", "review a change independently", "--json"))
        assert results, "search found nothing"

    def test_hook_denies_a_home_wipe(self) -> None:
        call = json.dumps({"tool_name": "Bash", "tool_input": {"command": "rm -rf ~"}})
        out = self.ok("hook", "claude-code", "pre-tool-use", stdin=call)
        assert '"deny"' in out, out

    def test_mcp_lists_tools(self) -> None:
        messages = "\n".join(
            json.dumps(message)
            for message in (
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t"}},
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            )
        )
        out = self.ok("mcp", stdin=messages + "\n")
        replies = [json.loads(line) for line in out.splitlines() if line.strip()]
        tools = next(reply for reply in replies if reply.get("id") == 2)["result"]["tools"]
        assert {tool["name"] for tool in tools}, tools


class InstalledPackage(_Standalone, unittest.TestCase):
    """The package directory alone on the path, as after ``pip install``."""

    def setUp(self) -> None:
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.site = self.work / "site-packages"
        _copy_package(self.site)
        self.project = self.work / "project"
        self.project.mkdir()

    def command(self) -> list[str]:
        return [sys.executable, "-m", "pharaohs"]

    def env(self) -> dict[str, str]:
        env = super().env()
        env["PYTHONPATH"] = str(self.site)
        return env


class Zipapp(_Standalone, unittest.TestCase):
    """The single-file ``pharaohs.pyz``, built the way tools/build_distribution.py builds it."""

    archive: Path
    _work: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._work = Path(tempfile.mkdtemp())
        app = cls._work / "app"
        _copy_package(app)
        (app / "__main__.py").write_text(
            "from pharaohs._entry import main\nraise SystemExit(main())\n", encoding="utf-8"
        )
        cls.archive = cls._work / "pharaohs.pyz"
        zipapp.create_archive(app, cls.archive, interpreter="/usr/bin/env python3", compressed=True)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls._work, ignore_errors=True)

    def setUp(self) -> None:
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.project = self.work / "project"
        self.project.mkdir()

    def command(self) -> list[str]:
        return [sys.executable, "-I", str(self.archive)]

    def test_refuses_to_write_a_hook_no_agent_could_run(self) -> None:
        done = self.run_cli("install", "--agent", "codex", "--hooks", "--project", ".")
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertIn("zipapp cannot write a hook command", done.stderr)
        self.assertNotIn("--python", done.stderr)  # install has no such option
        self.assertEqual(list(self.project.iterdir()), [])  # refused before anything was written

    def test_installs_for_an_agent_with_hooks_when_none_are_asked_for(self) -> None:
        for agent in ("codex", "gemini-cli", "kilo-code"):
            (self.project / agent).mkdir()
            done = self.run_cli("install", "--agent", agent, "--project", agent)
            self.assertEqual(done.returncode, 0, agent + ": " + done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
