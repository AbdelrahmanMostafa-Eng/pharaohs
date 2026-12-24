"""Run published shell examples in an isolated repository and compare stable output."""

import contextlib
import hashlib
import io
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_cli import VALID_SKILL

from pharaohs.cli import main
from pharaohs.skilllib.frontmatter import read_skill_file, render_spec

ROOT = Path(__file__).resolve().parents[1]


def documented_cli():
    commands = set()
    for file in (ROOT / "docs").rglob("*.md"):
        for body in re.findall(
            r"^```(?:bash|sh|console|powershell)\n(.*?)^```", file.read_text(encoding="utf-8"), re.M | re.S
        ):
            for line in body.splitlines():
                line = line.strip().removeprefix("PYTHONPATH=. ")
                if line.startswith(
                    ("pharaohs ", "python -m pharaohs ", "python3 -m pharaohs ", "/tmp/pharaohs-clean/bin/pharaohs ")
                ):
                    args = shlex.split(line)
                    if args[0] in ("python", "python3"):
                        args = args[2:]
                    args[0] = "pharaohs"
                    commands.add(tuple(args))
    return sorted(commands)


def inline_cli():
    # Plans and generated help include command names as headings and future interfaces.
    omissions = {
        # Incomplete command names in prose and the owner-held weighing corpus.
        "pharaohs ledger append",
        "pharaohs uninstall",
        "pharaohs weighing score . --split test --key KEY",
        "pharaohs route",
        "pharaohs search",
        "pharaohs assess",
        "pharaohs assess ... --json",
        "pharaohs evaluate evaluation/policy/heldout-N.json --json",
    }
    commands = set()
    for file in (ROOT / "docs").rglob("*.md"):
        if "plans" in file.relative_to(ROOT / "docs").parts or file.name == "cli-generated.md":
            continue
        for snippet in re.findall(r"(?<!`)`(pharaohs [^`\n]+)`(?!`)", file.read_text(encoding="utf-8")):
            if snippet not in omissions:
                commands.add(tuple(shlex.split(snippet)))
    # The authoring guide creates the skill before checking its unfinished scenarios.
    return sorted(commands, key=lambda command: (command[1] == "skill", command[1:3] != ("skill", "new"), command))


def touches_claude_config(args):
    """Commands that run `claude` and read or change Claude Code's configuration."""
    return (args[0] == "uninstall" and "--output" in args) or (
        args[0] == "doctor" and "--agent" in args and args[args.index("--agent") + 1] == "claude-code"
    )


def replay(*, inline=False):
    samples = {}
    with tempfile.TemporaryDirectory() as temp, contextlib.chdir(temp):
        root = Path(temp).resolve()
        for name in ("AGENTS.md", "README.md", "LICENSE", "CONTRIBUTING.md", "pyproject.toml"):
            shutil.copyfile(ROOT / name, root / name)
        shutil.copytree(ROOT / "schemas", root / "schemas")
        (root / "evaluation").mkdir()
        shutil.copyfile(ROOT / "evaluation/scenarios.json", root / "evaluation/scenarios.json")
        path = root / "skills/software-engineering/systematic-debugging/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(
            VALID_SKILL.replace("testing.example-skill", "software-engineering.systematic-debugging").replace(
                "example-skill", "systematic-debugging"
            ),
            encoding="utf-8",
        )
        # The documented diff command uses the fixture's two commits.
        git = ["git", "-c", "user.name=Example", "-c", "user.email=example@example.invalid"]
        subprocess.run([*git, "init", "-q"], check=True)
        for word in ("first", "second"):
            (root / "history.txt").write_text(word, encoding="utf-8")
            subprocess.run([*git, "add", "history.txt"], check=True)
            subprocess.run([*git, "commit", "-qm", word], check=True)
        if inline:
            shutil.copytree(ROOT / path.parent.relative_to(root), path.parent, dirs_exist_ok=True)
            # The isolated catalog contains only this skill, so drop its outgoing relationships.
            metadata, body = read_skill_file(path)
            metadata.pop("related_skills", None)
            path.write_text(render_spec(metadata) + "\n" + body, encoding="utf-8")
            route_file = Path("evaluation/routing/dev.json")
            suite = json.loads((ROOT / route_file).read_bytes())
            skill = "software-engineering.systematic-debugging"
            cases = Path("evaluation/skills") / f"{skill}.json"
            cases.parent.mkdir()
            cases.write_text(
                json.dumps(
                    {
                        "format": "pharaohs.skill-scenarios/v1",
                        "skill": skill,
                        "positive": ["systematic debugging"],
                        "negative": ["banana smoothie"],
                    }
                ),
                encoding="utf-8",
            )
            suite["scenarios"] = [row for row in suite["scenarios"] if set(row["expected"]) <= {skill}]
            route_file.parent.mkdir()
            route_file.write_text(json.dumps(suite), encoding="utf-8")
            shutil.copytree(ROOT / "examples/policy", root / "samples")
            (root / "base.toml").write_text("", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            assert main(["index", "."]) == 0
        placeholders = {
            "DIR": ".",
            "NAME": "gemini-cli",
            "HARNESS": "claude-code",
            "OLD": "base.toml",
            "NEW": "samples/pharaohs.toml",
            "FILE": "samples/tasks.json",
            "PATH": "skills/software-engineering/systematic-debugging/SKILL.md",
            "<name>": "codex",
            "<directory>": "export",
        }
        for command in inline_cli() if inline else documented_cli():
            args = [placeholders.get(arg, arg) for arg in command[1:]]
            if ">" in args:
                args = args[: args.index(">")]
            if "/tmp/pharaohs-codex" in args:
                args[args.index("/tmp/pharaohs-codex")] = str(root / "export")
            if args[0] in {"canon", "plugin", "install"}:
                args.extend(["--root", str(ROOT)])
            if args[0] in {"weighing", "declarations"}:
                args[args.index(".")] = str(ROOT)
            if args[0] == "plugin" or (args[0] == "uninstall" and "--output" in args):
                args[args.index("--output") + 1] = "pharaohs-market"
            if args[0] in {"install", "uninstall"}:
                agent = args[args.index("--agent") + 1]
                project = root / "projects" / agent
                project.mkdir(exist_ok=True, parents=True)
                if "--project" in args:
                    args[args.index("--project") + 1] = str(project)
                else:
                    args.extend(["--project", str(project)])
            if args[0] in {"hook-config", "mcp-config"}:
                args.extend(["--python", "python"])
            stream = io.StringIO()
            with contextlib.ExitStack() as stack:
                stack.enter_context(contextlib.redirect_stdout(stream))
                if args[0] == "hook":
                    event = {"tool_name": "Read", "tool_input": {"file_path": "README.md"}}
                    stack.enter_context(
                        patch.object(
                            sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(event).encode()), encoding="utf-8")
                        )
                    )
                if "--harnesses" in args:
                    stack.enter_context(patch.object(os, "environ", {"CLAUDE_CONFIG_DIR": str(root), "PATH": ""}))
                if touches_claude_config(args):
                    # Never the real Claude Code: the fake CLI, in a configuration folder made for this replay.
                    claude_env = {
                        "CLAUDE_CONFIG_DIR": str(root / "claude-config"),
                        "PHARAOHS_CLAUDE": json.dumps(
                            [sys.executable, str(ROOT / "tests/fixtures/fake_claude_cli.py")]
                        ),
                        "PATH": os.environ.get("PATH", ""),
                        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
                    }
                    stack.enter_context(patch.object(os, "environ", claude_env))
                try:
                    status = main(args)
                except SystemExit as exc:
                    status = exc.code
            # In a configuration folder without the plugin, the plugin doctor reports it missing.
            expected_status = int(
                args[:2] in (["skill", "check"], ["skill", "promote"])
                or args[:3] == ["doctor", "--agent", "claude-code"]
            )
            if (status or 0) != expected_status:
                raise AssertionError((command, status, stream.getvalue()[-480:]))
            value = stream.getvalue().replace(str(root), "PROJECT").replace(root.as_posix(), "PROJECT")
            # Normalize only the values that legitimately depend on the host.
            value = value.replace(platform.python_version(), "PYTHON_VERSION").replace("PROJECT\\", "PROJECT/")
            try:
                obj = json.loads(value)
            except ValueError:
                stable = value.strip().replace("\\", "/")
            else:
                stable = json.dumps(obj, sort_keys=True, ensure_ascii=False)
            samples[shlex.join(command)] = hashlib.sha256(stable.encode()).hexdigest()
            if args[:1] == ["create-skill"]:
                shutil.rmtree(root / "skills" / Path(*args[1].split(".")))
    return samples


class DocumentedCliTests(unittest.TestCase):
    def test_shell_examples(self):
        expected = json.loads((ROOT / "tests/golden/documented-cli.json").read_text(encoding="utf-8"))
        self.assertEqual({shlex.join(command) for command in documented_cli()}, set(expected))
        self.assertEqual(replay(), expected)

    def test_inline_examples(self):
        expected = json.loads((ROOT / "tests/golden/documented-inline.json").read_text(encoding="utf-8"))
        self.assertEqual(replay(inline=True), expected)
