"""Smoke-test a local wheel with pip and pipx, and run the zipapp outside the checkout."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path
from typing import Any


def smoke(dist: Path) -> dict[str, Any]:
    wheels = list(dist.glob("pharaohs-*.whl"))
    if len(wheels) != 1:
        raise ValueError("expected exactly one Pharaohs wheel")
    wheel = wheels[0].resolve()
    archive = (dist / "pharaohs.pyz").resolve()
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env.update(
            UV_OFFLINE="1",
            PIP_NO_INDEX="1",
            PIP_DISABLE_PIP_VERSION_CHECK="1",
            PIPX_HOME=str(root / "pipx"),
            PIPX_BIN_DIR=str(root / "bin"),
            PIPX_MAN_DIR=str(root / "man"),
        )

        def run(args: list[str]) -> str:
            return subprocess.run(args, cwd=root, env=env, check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout

        directory = root / "venv"
        venv.EnvBuilder(with_pip=True).create(directory)
        scripts = directory / ("Scripts" if os.name == "nt" else "bin")
        exe = "pharaohs.exe" if os.name == "nt" else "pharaohs"
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        run([str(python), "-m", "pip", "install", "--no-deps", str(wheel)])
        run(
            [
                sys.executable,
                "-m",
                "pipx",
                "install",
                "--backend",
                "uv",
                "--skip-maintenance",
                "--python",
                sys.executable,
                "--pip-args=--no-deps",
                str(wheel),
            ]
        )
        for name, cmd in (
            ("pip", [str(scripts / exe)]),
            ("pipx", [str(root / "bin" / exe)]),
            ("zipapp", [sys.executable, str(archive)]),
        ):
            version = run([*cmd, "--version"]).strip()
            report = json.loads(run([*cmd, "selftest", "--json"]))
            if not report["ok"]:
                raise ValueError(f"{name} selftest failed")
            result[name] = {"version": version, "selftest": True}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    data = json.dumps(smoke(args.dist), indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.write_text(data, encoding="utf-8", newline="\n")
    print(data, end="")
