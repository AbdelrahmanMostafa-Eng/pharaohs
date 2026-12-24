"""Build two independent wheels and a single-file zip application."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipapp
import zipfile
from pathlib import Path
from typing import Any


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(root: Path, out: Path) -> dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        wheels = []
        for i in (1, 2):
            stage = work / str(i)
            shutil.copytree(
                root / "pharaohs", stage / "pharaohs", ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
            )
            for name in ("LICENSE", "README.md", "pyproject.toml"):
                shutil.copyfile(root / name, stage / name)
            env = {**os.environ, "SOURCE_DATE_EPOCH": "946684800", "PYTHONHASHSEED": "0"}
            subprocess.run(
                [sys.executable, "-c", "from setuptools.build_meta import build_wheel; build_wheel('wheel')"],
                cwd=stage,
                check=True,
                env=env,
                stdout=sys.stderr,
            )
            wheels.append(next((stage / "wheel").glob("*.whl")))
        first, second = map(digest, wheels)
        differences = []
        if first != second:
            with zipfile.ZipFile(wheels[0]) as a, zipfile.ZipFile(wheels[1]) as b:
                for name in sorted(set(a.namelist()) | set(b.namelist())):
                    if name not in a.namelist() or name not in b.namelist() or a.read(name) != b.read(name):
                        differences.append(name)
                if not differences:
                    differences.append("ZIP metadata or member ordering")
        shutil.copy2(wheels[0], out / wheels[0].name)
        app = work / "app"
        shutil.copytree(work / "1" / "pharaohs", app / "pharaohs")
        (app / "__main__.py").write_text(
            "from pharaohs._entry import main\nraise SystemExit(main())\n", encoding="utf-8", newline="\n"
        )
        zipapp.create_archive(app, out / "pharaohs.pyz", interpreter="/usr/bin/env python3", compressed=True)
        return {
            "schema_version": 1,
            "wheel": wheels[0].name,
            "first_sha256": first,
            "second_sha256": second,
            "identical": first == second,
            "differing_members": differences,
            "zipapp_sha256": digest(out / "pharaohs.pyz"),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("dist"))
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = build(Path(__file__).resolve().parents[1], args.output.resolve())
    text = json.dumps(report, sort_keys=True, indent=2) + "\n"
    if args.report:
        args.report.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    raise SystemExit(int(not report["identical"]))
