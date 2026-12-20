"""Run published shell examples in an isolated repository and compare stable output."""

import contextlib
import hashlib
import io
import json
import platform
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_cli import VALID_SKILL

from pharaohs.cli import main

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


def replay():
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
        with contextlib.redirect_stdout(io.StringIO()):
            assert main(["index", "."]) == 0
        for command in documented_cli():
            args = list(command[1:])
            if ">" in args:
                args = args[: args.index(">")]
            if "/tmp/pharaohs-codex" in args:
                args[args.index("/tmp/pharaohs-codex")] = str(root / "export")
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                try:
                    status = main(args)
                except SystemExit as exc:
                    status = exc.code
            if status not in (0, None):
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
                shutil.rmtree(root / "skills/software-engineering/contract-testing")
    return samples


class DocumentedCliTests(unittest.TestCase):
    def test_shell_examples(self):
        expected = json.loads((ROOT / "tests/golden/documented-cli.json").read_text(encoding="utf-8"))
        self.assertEqual({shlex.join(command) for command in documented_cli()}, set(expected))
        self.assertEqual(replay(), expected)
