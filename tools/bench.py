"""Measure end-to-end CLI latency and traced peak Python memory on fixed offline tasks."""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

TASK = "Review the deployment rollback plan"


def measure(root: Path, samples: int) -> dict[str, object]:
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1]), "PYTHONDONTWRITEBYTECODE": "1"}
    commands = {"cold_start": ["--version"], "assess": ["assess", TASK], "route": ["route", TASK, "--root", str(root)]}
    reports = {}
    for name, args in commands.items():
        cmd = [sys.executable, "-m", "pharaohs", *args]
        subprocess.run(cmd, env=env, cwd=root, stdout=subprocess.DEVNULL, check=True)
        times = []
        for _ in range(samples):
            started = time.perf_counter_ns()
            subprocess.run(cmd, env=env, cwd=root, stdout=subprocess.DEVNULL, check=True)
            times.append((time.perf_counter_ns() - started) / 1_000_000)
        # argparse exits on --version, so use atexit for startup measurement.
        script = (
            "import atexit,sys,tracemalloc; tracemalloc.start(); "
            "atexit.register(lambda: print(tracemalloc.get_traced_memory()[1],file=sys.stderr)); "
            "from pharaohs.cli import main; sys.exit(main(sys.argv[1:]))"
        )
        memory = subprocess.run(
            [sys.executable, "-c", script, *args],
            env=env,
            cwd=root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            check=True,
        )
        reports[name] = {
            "p50_ms": round(statistics.median(times), 3),
            "p95_ms": round(sorted(times)[math.ceil(0.95 * samples) - 1], 3),
            "peak_python_bytes": int(memory.stderr.splitlines()[-1]),
            "samples_ms": times,
        }
    return {
        "schema_version": 1,
        "python": platform.python_version(),
        "platform": platform.system(),
        "samples": samples,
        "task": TASK,
        "commands": reports,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--samples", type=int, default=15)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.samples < 3:
        parser.error("--samples must be at least 3")
    result = json.dumps(measure(args.root.resolve(), args.samples), sort_keys=True, indent=2) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8", newline="\n")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
