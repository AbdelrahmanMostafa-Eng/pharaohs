"""Check engine mutations in temporary copies. An unmutated control must pass."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = (
    ("confirmation threshold", "level >= RiskLevel.HIGH or external", "level > RiskLevel.HIGH or external"),
    ("negation", "if hit.negated:", "if not hit.negated:"),
    ("critical aggregation", "RiskLevel(max(active_levels))", "RiskLevel(min(active_levels))"),
    ("ambiguity detection", "if AMBIGUOUS.search(masked):", "if False:"),
)


def run() -> dict[str, Any]:
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        shutil.copytree(ROOT / "pharaohs", stage / "pharaohs", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copytree(ROOT / "evaluation", stage / "evaluation")
        shutil.copytree(ROOT / "schemas", stage / "schemas")
        (stage / "tests").mkdir()
        for name in ("test_policy_v2.py", "test_policy_mutation_guards.py"):
            if (ROOT / "tests" / name).exists():
                shutil.copyfile(ROOT / "tests" / name, stage / "tests" / name)
        engine = stage / "pharaohs/policy/engine.py"
        source = engine.read_text(encoding="utf-8")
        command = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
        env = {**os.environ, "PYTHONPATH": str(stage), "PYTHONDONTWRITEBYTECODE": "1"}

        def test() -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                command, cwd=stage, env=env, capture_output=True, text=True, encoding="utf-8", timeout=180
            )

        control = test()
        if control.returncode:
            raise ValueError("unmutated control failed: " + control.stderr[-1500:])
        for name, before, after in MUTATIONS:
            if source.count(before) != 1:
                raise ValueError(f"mutation has no unique target: {name}")
            engine.write_text(source.replace(before, after), encoding="utf-8", newline="\n")
            proc = test()
            rows.append(
                {
                    "name": name,
                    "killed": proc.returncode == 1 and "FAIL:" in proc.stderr,
                    "failed_tests": [
                        line.split(" (")[0][6:] for line in proc.stderr.splitlines() if line.startswith("FAIL:")
                    ],
                }
            )
    killed = sum(bool(row["killed"]) for row in rows)
    return {
        "schema_version": 1,
        "mutations": rows,
        "killed": killed,
        "total": len(rows),
        "kill_rate": killed / len(rows),
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
