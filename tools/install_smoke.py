"""Install a built wheel into a fresh virtual environment and run the installed commands.

Usage: python tools/install_smoke.py dist/pharaohs-*.whl

Runs from a temporary directory, so the checkout is not on the import path: the test proves the wheel
alone works, schemas included. Works on Windows, macOS and Linux.
"""

from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCHEMAS_SHIPPED = (
    "import importlib.resources as r; "
    "assert any(p.name.endswith('.json') for p in (r.files('pharaohs.resources') / 'schemas').iterdir())"
)


def _bin(environment: Path, name: str) -> Path:
    folder = environment / ("Scripts" if os.name == "nt" else "bin")
    return folder / (f"{name}.exe" if os.name == "nt" else name)


def _run(command: list[str], cwd: Path) -> str:
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    done = subprocess.run(command, cwd=cwd, capture_output=True, encoding="utf-8", env=env, check=False)
    if done.returncode != 0:
        raise SystemExit(f"failed ({done.returncode}): {' '.join(command)}\n{done.stdout}\n{done.stderr}")
    return done.stdout


def main(argv: list[str]) -> int:
    wheels = [Path(match) for pattern in argv for match in glob.glob(pattern)]
    if len(wheels) != 1:
        raise SystemExit(f"expected one wheel, got {len(wheels)}: {argv}")
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        environment = work / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        python = _bin(environment, "python")
        _run([str(python), "-m", "pip", "install", "--quiet", "--no-deps", str(wheels[0].resolve())], work)
        pharaohs = str(_bin(environment, "pharaohs"))
        version = _run([pharaohs, "--version"], work).strip()
        assessment = json.loads(_run([pharaohs, "assess", "--text", "rotate the production database password"], work))
        if assessment["risk_level"] not in {"high", "critical"}:
            raise SystemExit(f"unexpected risk level: {assessment['risk_level']}")
        _run([pharaohs, "validate", str(REPO)], work)
        _run([pharaohs, "doctor", str(REPO)], work)
        _run([str(python), "-c", SCHEMAS_SHIPPED], work)
        print(f"install smoke test passed: {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
