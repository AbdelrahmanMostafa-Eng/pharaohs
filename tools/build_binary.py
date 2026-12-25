"""Build the standalone ``pharaohs`` executable for this machine, and smoke-test one.

Usage:
  python tools/build_binary.py --output dist           # needs requirements/binary.txt installed
  python tools/build_binary.py --smoke dist/pharaohs-linux-x86_64

The executable carries Python, the package and its data, so the user needs nothing else. It is named for the
platform only (``pharaohs-macos-arm64``, ``pharaohs-windows-x86_64.exe``): the installers download
``releases/latest/download/<name>`` and check it against ``SHA256SUMS``. Works on Windows, macOS and Linux.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ARCH = {"x86_64": "x86_64", "amd64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}


def asset_name() -> str:
    system = {"darwin": "macos", "win32": "windows"}.get(sys.platform, "linux")
    machine = ARCH.get(platform.machine().lower(), platform.machine().lower())
    return f"pharaohs-{system}-{machine}" + (".exe" if system == "windows" else "")


def build(output: Path) -> Path:
    output = output.resolve()  # PyInstaller runs in a temporary folder
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        launcher = work / "pharaohs_main.py"
        launcher.write_text(
            "from pharaohs._entry import main\n\nraise SystemExit(main())\n", encoding="utf-8", newline="\n"
        )
        name = asset_name().removesuffix(".exe")
        command = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onefile",
            "--noconfirm",
            "--clean",
            "--name",
            name,
            "--paths",
            str(REPO),
            "--collect-submodules",
            "pharaohs",
            "--collect-data",
            "pharaohs",
            "--distpath",
            str(output),
            "--workpath",
            str(work / "build"),
            "--specpath",
            str(work),
            str(launcher),
        ]
        # The package must be importable while PyInstaller collects its data; --paths alone is not enough for that.
        env = {**os.environ, "PYTHONPATH": str(REPO)}
        subprocess.run(command, check=True, cwd=work, env=env)
    binary = output / asset_name()
    if not binary.is_file():
        raise SystemExit(f"PyInstaller did not write {binary}")
    return binary


def _run(binary: Path, cwd: Path, *args: str, stdin: str | None = None) -> str:
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}}
    env["PHARAOHS_CACHE_DIR"] = str(cwd.parent / "cache")
    done = subprocess.run(
        [str(binary), *args], cwd=cwd, input=stdin, capture_output=True, encoding="utf-8", env=env, check=False
    )
    if done.returncode != 0:
        raise SystemExit(f"{binary.name} {' '.join(args)} exited {done.returncode}\n{done.stdout}\n{done.stderr}")
    return done.stdout


def smoke(binary: Path) -> dict[str, object]:
    """Run the executable from an empty project, the way a user would, and check what it answers."""
    binary = binary.resolve()
    with tempfile.TemporaryDirectory() as directory:
        project = Path(directory) / "project"
        project.mkdir()
        version = _run(binary, project, "--version").strip()
        sys.path.insert(0, str(REPO))
        from pharaohs import __version__

        if version != f"pharaohs {__version__}":
            raise SystemExit(f"version mismatch: {version!r}")
        risk = json.loads(_run(binary, project, "assess", "--text", "drop the production users table"))["risk_level"]
        if risk not in {"high", "critical"}:
            raise SystemExit(f"unexpected risk level {risk}")
        call = json.dumps({"tool_name": "Bash", "tool_input": {"command": "rm -rf ~"}})
        if '"deny"' not in _run(binary, project, "hook", "claude-code", "pre-tool-use", stdin=call):
            raise SystemExit("the hook did not deny `rm -rf ~`")
        # Agents' hook files call `<executable> -m pharaohs.hooks AGENT EVENT`: the form install writes must run.
        written = _run(binary, project, "hook-config", "--agent", "gemini-cli")
        if "-m pharaohs.hooks gemini-cli pre-tool-use" not in written or binary.name not in written:
            raise SystemExit(f"hook-config wrote an unexpected command: {written[:300]}")
        if '"deny"' not in _run(binary, project, "-m", "pharaohs.hooks", "claude-code", "pre-tool-use", stdin=call):
            raise SystemExit("the written hook command did not deny `rm -rf ~`")
        if _run(binary, project, "-m", "pharaohs", "--version").strip() != version:
            raise SystemExit("the written MCP command form does not reach the command line")
        _run(binary, project, "install", "--agent", "claude-code", "--project", ".")
        skills = len(list((project / ".claude" / "skills").glob("*/SKILL.md")))
        if not (project / "AGENTS.md").is_file() or skills < 10:
            raise SystemExit(f"install wrote AGENTS.md={(project / 'AGENTS.md').is_file()} and {skills} skills")
        _run(binary, project, "selftest")
    return {
        "binary": binary.name,
        "version": version,
        "bytes": binary.stat().st_size,
        "sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "canon_skills_installed": skills,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--output", type=Path, help="build into this directory, then smoke-test the result")
    group.add_argument("--smoke", type=Path, help="smoke-test an existing executable")
    args = parser.parse_args(argv)
    binary = build(args.output) if args.output else args.smoke
    if shutil.which(str(binary)) is None and not binary.is_file():
        raise SystemExit(f"no executable at {binary}")
    print(json.dumps(smoke(binary), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
