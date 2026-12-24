"""Rerun the slow claims commands and fail when ``docs/claims.md`` disagrees with their output.

Usage: python tools/check_claims.py --coverage

The fast checks run in every site build (``site/scripts/check-data.mjs`` against data from
``tools/site_data.py``). This script covers what needs a full instrumented test run:

- C-002: every test passes, and the run counts the number of tests the ledger gives.
- C-003: the coverage TOTAL row equals the ledger's percentage.

It needs the development tools from ``requirements/dev.txt`` (coverage).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.site_data import claims  # noqa: E402


def ledger() -> dict[str, str]:
    """Claim id to value, parsed by the same reader the site data uses."""
    return {row["id"]: row["value"] for row in claims()}


def _coverage_for_platform(value: str, platform_name: str) -> str | None:
    match = re.search(rf"(?:^|;\s*){re.escape(platform_name)}:\s*(\d+)%", value)
    return match.group(1) if match else None


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    return subprocess.run(
        [sys.executable, *args], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", check=False
    )


def check_coverage(rows: dict[str, str]) -> list[str]:
    problems = []
    run = _run("-m", "coverage", "run", "-m", "unittest", "discover", "-s", "tests", "-q")
    ran = re.search(r"^Ran (\d+) tests?", run.stderr, re.M)
    if run.returncode != 0 or not re.search(r"^OK\b", run.stderr, re.M):
        problems.append(f"C-002: the test run did not pass (exit {run.returncode})")
    if not ran:
        problems.append("C-002: no 'Ran N tests' line in the test output")
    elif not rows.get("C-002", "").startswith(f"{int(ran.group(1)):,} "):
        problems.append(f"C-002: claims.md says {rows.get('C-002')!r} but the run counted {ran.group(1)} tests")
    report = _run("-m", "coverage", "report")
    total = re.search(r"^TOTAL\s.*?(\d+)%\s*$", report.stdout, re.M)
    if report.returncode != 0 or not total:
        problems.append(f"C-003: coverage report failed (exit {report.returncode})")
    else:
        platform_name = "Windows" if os.name == "nt" else "Linux" if sys.platform.startswith("linux") else sys.platform
        expected = _coverage_for_platform(rows.get("C-003", ""), platform_name)
        if expected is None:
            problems.append(f"C-003: claims.md has no coverage value for {platform_name}")
        elif expected != total.group(1):
            problems.append(
                f"C-003: claims.md says {expected}% for {platform_name} but coverage reports {total.group(1)}%"
            )
    return problems


def update_claims(*, rosetta: bool, unittest_log: Path | None) -> None:
    """Refresh the measured values directly from generated evidence and a passing test log."""
    replacements: dict[str, tuple[str, str | None, str | None]] = {}
    if rosetta:
        matrix = json.loads((ROOT / "hieroglyphics/rosetta/matrix.json").read_text(encoding="utf-8"))
        counts = matrix["counts"]
        harnesses, floor, levels = counts["harnesses"], counts["floor"], counts["levels"]
        floor_value = f"documented {floor['documented']}, generic {floor['generic']}"
        if floor["verified"]:
            floor_value += f", verified {floor['verified']}"
        value = (
            f"verified {harnesses['verified']}, documented {harnesses['documented']}, generic {harnesses['generic']}; "
            f"floor: {floor_value}; " + ", ".join(f"level {level}: {levels[level]}" for level in ("3", "2", "1"))
        )
        revisions = []
        for row in matrix["harnesses"]:
            if row["label"] != "verified":
                continue
            proof = json.loads((ROOT / row["evidence"]["result"]).read_text(encoding="utf-8"))
            commit = proof.get("commit", "")
            if re.fullmatch(r"[0-9a-f]{40,64}", commit):
                revisions.append(f"{row['name']} `{commit[:7]}`")
        replacements["C-029"] = (value, None, ", ".join(revisions) or None)
    if unittest_log is not None:
        report = unittest_log.read_text(encoding="utf-8-sig")
        count = re.search(r"^Ran (\d+) tests? in ", report, re.M)
        summary = re.search(
            r"^(?:OK|FAILED)(?: \(((?:[a-z ]+=\d+)(?:, [a-z ]+=\d+)*)\))?\s*$",
            report[count.end() :] if count else "",
            re.M,
        )
        if count is None or summary is None:
            raise SystemExit("check-claims: a completed full unittest report is required")
        details = ", ".join(
            f"{number} {label.strip()}" for label, number in re.findall(r"([a-z ]+)=(\d+)", summary[1] or "")
        )
        status = f"{details} in the local coverage run" if details else "local coverage run"
        value = f"{int(count.group(1)):,} ({status})"
        head = subprocess.run(
            ["git", "log", "-1", "--format=%h"],
            cwd=ROOT,
            capture_output=True,
            encoding="ascii",
            check=True,
        ).stdout.strip()
        replacements["C-002"] = (
            value,
            f"`python -m coverage run -m unittest discover -s tests -q` (`Ran {count.group(1)} tests`)",
            f"`{head}`",
        )
    path = ROOT / "docs" / "claims.md"
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if not line.startswith("| C-"):
            continue
        fields = line.split(" | ", maxsplit=6)
        claim = fields[0].removeprefix("| ")
        if claim not in replacements:
            continue
        value, command, revision = replacements[claim]
        fields[2] = value
        if command is not None:
            fields[1] = "Tests in the suite"
            fields[3] = command
        if revision is not None:
            fields[5] = revision
        lines[index] = " | ".join(fields)
    updated = "".join(lines)
    if updated != content:
        path.write_text(updated, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--coverage", action="store_true", help="run the tests under coverage; check C-002 and C-003")
    parser.add_argument("--update-rosetta", action="store_true", help="regenerate C-029 from the generated matrix")
    parser.add_argument("--unittest-log", type=Path, help="refresh C-002 from a completed full coverage test run")
    args = parser.parse_args(argv)
    if not (args.coverage or args.update_rosetta or args.unittest_log):
        parser.error("choose --coverage, --update-rosetta or --unittest-log")
    if args.update_rosetta or args.unittest_log:
        update_claims(rosetta=args.update_rosetta, unittest_log=args.unittest_log)
    if not args.coverage:
        return 0
    problems = check_coverage(ledger())
    for problem in problems:
        print(f"check-claims: {problem}", file=sys.stderr)
    if problems:
        return 1
    print("check-claims: C-002 and C-003 match a fresh coverage run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
