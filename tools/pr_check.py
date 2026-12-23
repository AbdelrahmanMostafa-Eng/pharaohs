"""Mirror the composite action using the installed, trusted Pharaohs package."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    target = args.target.resolve()
    out = args.output.resolve()
    if not target.is_dir() or out.is_relative_to(target):
        parser.error("target must be a directory and output must be outside it")
    out.mkdir(parents=True, exist_ok=True)
    findings = False
    for command in ("scan", "audit-skill"):
        proc = subprocess.run(
            [sys.executable, "-I", "-m", "pharaohs", command, ".", "--format", "sarif"],
            cwd=target,
            stdout=subprocess.PIPE,
        )
        if proc.returncode not in (0, 1):
            return 2
        data = json.loads(proc.stdout)
        (out / (command + ".sarif")).write_text(
            json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        findings |= bool(proc.returncode)
    return int(findings)


if __name__ == "__main__":
    raise SystemExit(main())
