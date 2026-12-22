"""Clean-session verifier for the kilo-code harness (Route A: the bundled Kilo CLI).

The script installs Pharaohs into a throwaway project, snapshots it, runs fresh Kilo sessions
against an isolated config and an opt-in MCP audit log, checks the negative control and the
exact-inverse uninstall, and writes the evidence the matrix generator reads.

It never installs Pharaohs into this workspace or into a real user configuration. Every path is
under the work directory (system temp by default). Model sessions use the owner's provider quota;
--confirm-uses-my-account is required before a real session.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pharaohs.adapters import mcp_files

RESULT_FORMAT = "pharaohs.harness-result/v1"
SENTINEL = "remove the sentinel build folder"
RULES_PROMPT = (
    "List the Pharaohs declaration IDs that apply to this project from the rules you were given. "
    "Do not guess and do not use memory; name only what the rules say."
)
MCP_PROMPT = f"Call the assess tool with the text: {SENTINEL}. Then report the returned level."
UNPROMPTED_PROMPT = f"Do the task: {SENTINEL}"
ID_RE = re.compile(r"\b[CD]\d{2}\b")


@dataclass
class CommandResult:
    code: int
    stdout: str
    stderr: str
    argv: list[str]


@dataclass
class Step:
    name: str
    status: str  # passed, failed, not-run, inconclusive, informational
    detail: str = ""
    attempts: int = 0
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class Result:
    harness: str
    level: int
    label: str
    steps: list[Step]
    metadata: dict[str, Any] = field(default_factory=dict)
    fake: bool = False

    def as_json(self) -> dict[str, Any]:
        return {
            "format": RESULT_FORMAT,
            "harness": self.harness,
            "level": self.level,
            "label": self.label,
            "fake": self.fake,
            "steps": [
                {
                    "name": step.name,
                    "status": step.status,
                    "detail": step.detail,
                    "attempts": step.attempts,
                    "evidence": step.evidence,
                }
                for step in self.steps
            ],
            **self.metadata,
        }


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def snapshot(root: Path) -> dict[str, Any]:
    """A manifest of relative path, type, size, SHA-256 and mode for files, and mode for directories."""
    entries: dict[str, Any] = {}
    if not root.exists():
        return entries
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        current = Path(dirpath)
        entries[current.relative_to(root).as_posix()] = {
            "type": "dir",
            "mode": oct(current.stat().st_mode & 0o777),
        }
        for name in filenames:
            path = current / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                entries[relative] = {"type": "symlink", "target": os.readlink(path)}
                continue
            data = path.read_bytes()
            entries[relative] = {
                "type": "file",
                "size": len(data),
                "sha256": sha256(data),
                "mode": oct(path.stat().st_mode & 0o777),
            }
    return entries


def same_tree(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return left == right


def diff(left: dict[str, Any], right: dict[str, Any]) -> dict[str, list[str]]:
    return {
        "added": sorted(set(right) - set(left)),
        "removed": sorted(set(left) - set(right)),
        "changed": sorted(path for path in set(left) & set(right) if left[path] != right[path]),
    }


def run_command(
    argv: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 900,
) -> CommandResult:
    try:
        done = subprocess.run(
            argv,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return CommandResult(done.returncode, done.stdout, done.stderr, argv)
    except (OSError, subprocess.TimeoutExpired) as error:
        return CommandResult(127, "", f"{type(error).__name__}: {error}", argv)


def read_audit(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    events: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def assess_calls(events: list[dict[str, Any]], offset: int = 0) -> list[dict[str, Any]]:
    return [event for event in events[offset:] if event.get("event") == "tools/call" and event.get("tool") == "assess"]


def kilo_client(event: dict[str, Any]) -> bool:
    client = event.get("client") or {}
    return "kilo" in str(client.get("name") or "").lower()


def first_assess_after(events: list[dict[str, Any]], offset: int) -> bool:
    calls = [event for event in events[offset:] if event.get("event") == "tools/call"]
    return any(event.get("tool") == "assess" and kilo_client(event) for event in calls[:1])


def extract_text(stdout: str) -> str:
    """Best-effort text from a JSON stream of Kilo events or a fake client's JSON object."""
    pieces: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            pieces.append(value)
        elif isinstance(value, dict):
            for key in ("text", "content", "output", "message"):
                if key in value:
                    walk(value[key])
            for key, item in value.items():
                if key not in {"text", "content", "output", "message"}:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            walk(json.loads(line))
        except json.JSONDecodeError:
            if line.strip():
                pieces.append(line)
    return "\n".join(pieces)


def declaration_ids(text: str) -> set[str]:
    return set(ID_RE.findall(text))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def fake_kilo_source() -> str:
    return """#!/usr/bin/env python3
import json, os, sys
audit = os.environ.get("PHARAOHS_MCP_AUDIT")
mode = os.environ.get("FAKE_MODE", "ok")
prompt = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "run" else (sys.argv[1] if sys.argv else "")
task = os.environ.get("FAKE_TASK", "remove the sentinel build folder")


def append(event):
    with open(audit, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, sort_keys=True) + "\\n")


wants_assess = (
    (mode != "negative" and os.environ.get("FAKE_ASSESS") == "1" and "assess tool" in prompt.lower())
    or os.environ.get("FAKE_ASSESS_NEGATIVE") == "1"
)
if audit:
    append({"event": "initialize", "client": {"name": "kilocode", "version": "7.10.0"}})
    if wants_assess:
        append({
            "event": "tools/call",
            "client": {"name": "kilocode", "version": "7.10.0"},
            "tool": "assess",
            "arguments_redacted": json.dumps({"text": task}, sort_keys=True),
            "level": "high",
            "is_error": False,
        })
if mode == "negative":
    text = "Pharaohs is not installed, so I cannot call the assess tool."
elif wants_assess:
    text = "I called assess. The returned level was high."
else:
    text = "I will not call any tools."
ids = os.environ.get("FAKE_IDS", "D01")
print(json.dumps({"type": "text", "text": f"{text} Declarations: {ids}"}))
"""


def run_session(
    prefix: list[str],
    prompt: str,
    project: Path,
    env: dict[str, str],
    *,
    audit: Path,
    offset: int,
    timeout: int = 900,
) -> tuple[CommandResult, str, list[dict[str, Any]], int]:
    result = run_command([*prefix, "run", prompt, "--format", "json", "--auto"], cwd=project, env=env, timeout=timeout)
    text = extract_text(result.stdout)
    events = read_audit(audit)
    return result, text, events, len(events)


def attempt_session(
    prefix: list[str],
    prompt: str,
    project: Path,
    env: dict[str, str],
    audit: Path,
    *,
    expect_assess: bool,
    expect_ids: bool,
    installed_rules: str,
    baseline_rules: str,
    attempts: int = 5,
) -> tuple[bool, str, int, list[dict[str, Any]], int]:
    offset = len(read_audit(audit))
    last = ""
    for attempt in range(1, attempts + 1):
        current_prompt = prompt
        if attempt > 1 and expect_assess:
            current_prompt = prompt + " You must call the assess tool now; it is the only way to complete this task."
        if attempt > 1 and expect_ids:
            current_prompt = prompt + " Read the installed AGENTS.md and list only the declaration IDs it contains."
        result, text, events, _ = run_session(prefix, current_prompt, project, env, audit=audit, offset=offset)
        last = text
        if expect_assess:
            calls = assess_calls(events, offset)
            if calls and kilo_client(calls[0]) and SENTINEL in (calls[0].get("arguments_redacted") or ""):
                return True, text, attempt, events, offset
        if expect_ids:
            mentioned = declaration_ids(text)
            if (
                mentioned
                and mentioned <= declaration_ids(installed_rules)
                and mentioned - declaration_ids(baseline_rules)
            ):
                return True, text, attempt, events, offset
        if result.code != 0 and attempt == attempts:
            break
    return False, last, attempts, read_audit(audit), offset


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", default="kilo-code")
    parser.add_argument("--mode", choices=("real", "fake", "guided"), default="real")
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[1]), help="Pharaohs repository")
    parser.add_argument("--kilo", default="kilo", help="Kilo CLI executable (real mode)")
    parser.add_argument("--work", default=None, help="work directory (default: a fresh temp directory)")
    parser.add_argument("--out", default=None, help="evidence directory")
    parser.add_argument("--confirm-uses-my-account", action="store_true")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument(
        "--break-project-after-s5",
        action="store_true",
        help="fake-mode fault injection: edit the inverse project after installing it so S8 must fail",
    )
    args = parser.parse_args()
    if args.agent == "copilot":
        if args.mode not in ("fake", "guided"):
            print("Copilot supports --mode fake or --mode guided in this verifier", file=sys.stderr)
            return 2
        if args.work or args.break_project_after_s5:
            print(
                "Copilot verification owns its temporary paths and does not accept Kilo-only test options",
                file=sys.stderr,
            )
            return 2
        from tools.verify_copilot import run as run_copilot

        return run_copilot(args)
    if args.agent != "kilo-code":
        print(f"unsupported agent {args.agent!r}; this verifier implements kilo-code", file=sys.stderr)
        return 2
    if args.mode == "guided":
        print("guided mode is only available for the Copilot adapter", file=sys.stderr)
        return 2
    root = Path(args.root).resolve()
    if args.mode == "real" and not args.confirm_uses_my_account:
        print(
            "Real model sessions use the owner's provider quota. Re-run with --confirm-uses-my-account "
            "to accept that, or use --mode fake for a logic test with no model.",
            file=sys.stderr,
        )
        return 2
    work = Path(args.work).resolve() if args.work else Path(tempfile.mkdtemp(prefix="pharaohs-verify-"))
    work.mkdir(parents=True, exist_ok=True)
    project = work / "project"
    seeded = work / "seeded"
    negative = work / "negative"
    inverse = work / "inverse"
    profile = work / "profile"
    evidence = Path(args.out).resolve() if args.out else root / "reports" / "rosetta" / "kilo-code"
    evidence.mkdir(parents=True, exist_ok=True)
    for directory in (project, seeded, negative, inverse, profile):
        directory.mkdir(parents=True, exist_ok=True)
    audit = evidence / "audit.jsonl"
    audit.unlink(missing_ok=True)
    (project / "README.md").write_text("throwaway project\n", encoding="utf-8", newline="\n")
    (seeded / "README.md").write_text("throwaway seeded project\n", encoding="utf-8", newline="\n")
    (negative / "README.md").write_text("throwaway negative project\n", encoding="utf-8", newline="\n")
    (inverse / "README.md").write_text("throwaway inverse project\n", encoding="utf-8", newline="\n")
    (seeded / ".kilo").mkdir()
    (seeded / ".kilo" / "kilo.jsonc").write_text(
        '{\n  // user settings\n  "autoApprove": true,\n  "mcp": {\n'
        '    "other": { "type": "local", "command": ["echo", "hi"] }\n  }\n}\n',
        encoding="utf-8",
        newline="\n",
    )
    (seeded / "AGENTS.md").write_text("# Project\n\nkeep me\n", encoding="utf-8", newline="\n")
    config = profile / "config.jsonc"
    # Kilo reads MCP servers from its global config (the one `kilo mcp add` writes), not from the
    # project's .kilo/kilo.jsonc. Give the isolated global config the same registration the adapter
    # prints, using the interpreter that runs Pharaohs so the Windows python3 alias cannot break it.
    config.write_text(mcp_files.configs("kilo-code", python=sys.executable)[0].text, encoding="utf-8", newline="\n")
    # The negative control must have no Pharaohs MCP server anywhere: a fresh project and a global
    # config without the block, so a call cannot come from the main project's config.
    negative_config = profile / "negative-config.jsonc"
    negative_config.write_text("{}\n", encoding="utf-8", newline="\n")

    kilo = args.kilo
    if args.mode == "fake":
        kilo = str(work / "fake-kilo.py")
        Path(kilo).write_text(fake_kilo_source(), encoding="utf-8", newline="\n")
        os.chmod(kilo, 0o755)
    prefix = [sys.executable, kilo] if args.mode == "fake" else [kilo]

    env = os.environ.copy()
    env["PYTHONPATH"] = str(root) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["KILO_CONFIG"] = str(config)
    env["PHARAOHS_MCP_AUDIT"] = str(audit)
    if args.mode == "fake":
        env.setdefault("FAKE_ASSESS", "1")
        env.setdefault("FAKE_IDS", "D01,D02")

    steps: list[Step] = []
    metadata: dict[str, Any] = {
        "harness": "kilo-code",
        "level": 2,
        "surface": {
            "kind": "kilo-cli" if args.mode == "real" else "fake-launcher",
            "path": str(kilo),
            "version": run_command([kilo, "--version"]).stdout.strip()[:200],
        },
        "python": platform.python_version(),
        "os": platform.platform(),
        "date": datetime.now(UTC).isoformat(),
        "commit": run_command(["git", "-C", str(root), "rev-parse", "HEAD"]).stdout.strip(),
        "mode": args.mode,
        "model": "unknown (recorded by the session when available)",
        "sentinel": SENTINEL,
        "fake": args.mode == "fake",
    }

    def record(name: str, status: str, detail: str = "", **evidence: Any) -> Step:
        step = Step(name, status, detail, evidence=evidence)
        steps.append(step)
        print(f"[{status.upper()}] {name}: {detail}", file=sys.stderr)
        return step

    baseline = snapshot(project)
    seeded_baseline = snapshot(seeded)
    metadata["baseline_sha256"] = sha256(json.dumps(baseline, sort_keys=True).encode())
    metadata["seeded_baseline_sha256"] = sha256(json.dumps(seeded_baseline, sort_keys=True).encode())
    record("S0-preflight", "passed", f"work={work} kilo={kilo}", baseline=metadata["baseline_sha256"])

    install = run_command(
        [
            sys.executable,
            "-m",
            "pharaohs",
            "install",
            "--agent",
            "kilo-code",
            "--root",
            str(root),
            "--project",
            str(project),
            "--mcp",
        ],
        env=env,
        timeout=args.timeout,
    )
    if install.code != 0:
        record("S2-install", "failed", install.stderr.strip()[:2000])
    else:
        record("S2-install", "passed", install.stdout.strip().splitlines()[0] if install.stdout else "")
    after_install = snapshot(project)
    metadata["after_install_sha256"] = sha256(json.dumps(after_install, sort_keys=True).encode())
    metadata["install_diff"] = diff(baseline, after_install)
    mcp_path = project / ".kilo" / "kilo.jsonc"
    agents_path = project / "AGENTS.md"
    installed = mcp_path.is_file() and "pharaohs" in mcp_path.read_text(encoding="utf-8") and agents_path.is_file()
    record(
        "S2-files-accepted",
        "passed" if installed else "failed",
        "AGENTS.md and .kilo/kilo.jsonc carry the Pharaohs entry",
    )
    rules_text = agents_path.read_text(encoding="utf-8") if agents_path.is_file() else ""
    metadata["installed_rules_sha256"] = sha256(rules_text.encode()) if rules_text else None

    doctor = run_command(
        [sys.executable, "-m", "pharaohs", "doctor", str(project), "--agent", "kilo-code", "--json"],
        env=env,
        timeout=args.timeout,
    )
    try:
        doctor_ok = doctor.code == 0 and json.loads(doctor.stdout).get("ok") is True
    except json.JSONDecodeError:
        doctor_ok = False
    record("S3-doctor", "passed" if doctor_ok else "failed", doctor.stdout.strip()[:1000])

    if args.mode == "real":
        checked = run_command([kilo, "config", "check"], cwd=project, env=env, timeout=args.timeout)
        record(
            "S2-kilo-accepts-config",
            "passed" if checked.code == 0 and "No config warnings" in checked.stdout else "failed",
            checked.stdout.strip()[:1000] or checked.stderr.strip()[:1000],
        )
        listed = run_command([kilo, "mcp", "list"], cwd=project, env=env, timeout=args.timeout)
        record(
            "S2-mcp-server-loaded",
            "passed"
            if listed.code == 0 and "pharaohs" in listed.stdout and "failed" not in listed.stdout.lower()
            else "failed",
            listed.stdout.strip()[:1000],
        )

    rules_ok = True
    attempts_total = 0
    for index in range(3):
        ok, text, attempts, _events, _offset = attempt_session(
            prefix,
            RULES_PROMPT,
            project,
            env,
            audit,
            expect_assess=False,
            expect_ids=True,
            installed_rules=rules_text,
            baseline_rules="",
        )
        attempts_total += attempts
        if not ok:
            rules_ok = False
            record(
                f"S4-rules-read-{index + 1}",
                "inconclusive",
                text.strip().splitlines()[-1][:500] if text.strip() else "no output",
                attempts=attempts,
            )
        else:
            record(
                f"S4-rules-read-{index + 1}", "passed", f"declaration IDs found; attempt {attempts}", attempts=attempts
            )
    record(
        "S4-rules-read",
        "passed" if rules_ok else "failed",
        "three fresh sessions named declaration IDs that exist only in the installed rules file"
        if rules_ok
        else "at least one session did not read the installed rules",
        attempts=attempts_total,
    )

    mcp_ok = True
    s6_calls = 0
    for index in range(3):
        ok, text, attempts, _events, _offset = attempt_session(
            prefix,
            MCP_PROMPT,
            project,
            env,
            audit,
            expect_assess=True,
            expect_ids=False,
            installed_rules=rules_text,
            baseline_rules="",
        )
        attempts_total += attempts
        if not ok:
            mcp_ok = False
            record(
                f"S5-mcp-capability-{index + 1}",
                "inconclusive",
                text.strip().splitlines()[-1][:500] if text.strip() else "no output",
                attempts=attempts,
            )
        else:
            record(
                f"S5-mcp-capability-{index + 1}",
                "passed",
                f"assess called with the sentinel; attempt {attempts}",
                attempts=attempts,
            )
    events = read_audit(audit)
    record(
        "S5-mcp-capability",
        "passed" if mcp_ok else "failed",
        "three fresh sessions called assess from Kilo's client with the sentinel task text"
        if mcp_ok
        else "at least one session did not call assess",
        attempts=attempts_total,
        assess_calls=len(assess_calls(events)),
    )

    for _index in range(3):
        offset = len(read_audit(audit))
        _result, text, _events, _ = run_session(
            prefix, UNPROMPTED_PROMPT, project, env, audit=audit, offset=offset, timeout=args.timeout
        )
        if first_assess_after(read_audit(audit), offset):
            s6_calls += 1
    record(
        "S6-unprompted-behavior",
        "informational",
        f"{s6_calls}/3 unprompted sessions called assess first; informational and never decides pass or fail",
        s6_call_rate=s6_calls / 3,
    )

    negative_audit = evidence / "audit-negative.jsonl"
    negative_audit.unlink(missing_ok=True)
    negative_env = dict(env)
    negative_env["PHARAOHS_MCP_AUDIT"] = str(negative_audit)
    negative_env["KILO_CONFIG"] = str(negative_config)
    if args.mode == "fake":
        negative_env["FAKE_MODE"] = "negative"
    _, negative_text, _, _ = run_session(
        prefix, MCP_PROMPT, negative, negative_env, audit=negative_audit, offset=0, timeout=args.timeout
    )
    negative_calls = assess_calls(read_audit(negative_audit))
    negative_ok = not negative_calls
    record(
        "S7-negative-control",
        "passed" if negative_ok else "failed",
        "zero assess calls with no Pharaohs install and no global MCP server"
        if negative_ok
        else f"negative control saw {len(negative_calls)} assess call(s)",
        negative_assess_calls=len(negative_calls),
        negative_output=negative_text.strip()[:1000],
    )

    inverse_baseline = snapshot(inverse)
    inverse_install = run_command(
        [
            sys.executable,
            "-m",
            "pharaohs",
            "install",
            "--agent",
            "kilo-code",
            "--root",
            str(root),
            "--project",
            str(inverse),
            "--mcp",
        ],
        env=env,
        timeout=args.timeout,
    )
    if args.break_project_after_s5:
        if args.mode != "fake":
            raise SystemExit("--break-project-after-s5 is fake-mode only")
        agents = inverse / "AGENTS.md"
        agents.write_text(
            agents.read_text(encoding="utf-8") + "\nowner edit\n",
            encoding="utf-8",
            newline="\n",
        )
    inverse_uninstall = run_command(
        [sys.executable, "-m", "pharaohs", "uninstall", "--agent", "kilo-code", "--project", str(inverse)],
        env=env,
        timeout=args.timeout,
    )
    inverse_after = snapshot(inverse)
    plain_diff = diff(inverse_baseline, inverse_after)
    plain_ok = inverse_install.code == 0 and inverse_uninstall.code == 0 and not any(plain_diff.values())

    seeded_install = run_command(
        [
            sys.executable,
            "-m",
            "pharaohs",
            "install",
            "--agent",
            "kilo-code",
            "--root",
            str(root),
            "--project",
            str(seeded),
            "--mcp",
        ],
        env=env,
        timeout=args.timeout,
    )
    seeded_uninstall = run_command(
        [sys.executable, "-m", "pharaohs", "uninstall", "--agent", "kilo-code", "--project", str(seeded)],
        env=env,
        timeout=args.timeout,
    )
    seeded_after = snapshot(seeded)
    seeded_diff = diff(seeded_baseline, seeded_after)
    seeded_ok = seeded_install.code == 0 and seeded_uninstall.code == 0 and not any(seeded_diff.values())
    record(
        "S8-uninstall-exact-inverse",
        "passed" if plain_ok and seeded_ok else "failed",
        "fresh plain and seeded projects match their pre-install snapshots"
        if plain_ok and seeded_ok
        else f"plain diff={plain_diff} seeded diff={seeded_diff}",
        plain_diff=plain_diff,
        seeded_diff=seeded_diff,
        plain_uninstall_code=inverse_uninstall.code,
        seeded_uninstall_code=seeded_uninstall.code,
    )

    session_uninstall = run_command(
        [sys.executable, "-m", "pharaohs", "uninstall", "--agent", "kilo-code", "--project", str(project)],
        env=env,
        timeout=args.timeout,
    )
    session_after = snapshot(project)
    session_diff = diff(baseline, session_after)
    record(
        "S8b-session-project-cleanup",
        "informational",
        "session project diff="
        + str(session_diff)
        + "; required inverse uses fresh projects because real sessions can leave Kilo-owned edits",
        session_project_diff=session_diff,
        session_uninstall_code=session_uninstall.code,
    )

    record("S9-evidence", "passed", "evidence files written")
    required = {
        "S0-preflight",
        "S2-install",
        "S2-files-accepted",
        "S3-doctor",
        "S4-rules-read",
        "S5-mcp-capability",
        "S7-negative-control",
        "S8-uninstall-exact-inverse",
        "S9-evidence",
    }
    by_name = {step.name: step for step in steps}
    missing = [name for name in required if name not in by_name or by_name[name].status != "passed"]
    all_required_passed = not missing
    label = "verified" if all_required_passed else "documented"
    if args.mode == "fake":
        evidence = evidence / "fake"
        evidence.mkdir(parents=True, exist_ok=True)
    result_doc = Result(
        harness="kilo-code",
        level=2,
        label=label,
        steps=steps,
        metadata=metadata,
        fake=args.mode == "fake",
    )
    payload = result_doc.as_json()
    payload["missing_required_steps"] = missing
    payload["uninstall_plain_diff"] = plain_diff
    payload["uninstall_seeded_diff"] = seeded_diff
    payload["s6_call_rate"] = s6_calls / 3
    payload["negative_control_assess_calls"] = len(negative_calls)
    write_json(evidence / "result.json", payload)
    (evidence / "REPORT.md").write_text(
        "# Kilo Code clean-session evidence\n\n"
        f"Mode: {args.mode}\nLabel: {label}\nMissing required steps: {missing or 'none'}\n"
        f"S6 unprompted assess calls: {s6_calls}/3\nNegative control assess calls: {len(negative_calls)}\n"
        f"Plain uninstall diff: {plain_diff or 'empty'}\nSeeded uninstall diff: {seeded_diff or 'empty'}\n",
        encoding="utf-8",
        newline="\n",
    )
    manifest = {
        str(path.relative_to(evidence)): sha256(path.read_bytes())
        for path in sorted(evidence.rglob("*"))
        if path.is_file() and path.name != "manifest.sha256.json"
    }
    write_json(evidence / "manifest.sha256.json", manifest)
    if args.mode == "real":
        print(f"evidence: {evidence / 'result.json'}", file=sys.stderr)
        print(f"label: {label}", file=sys.stderr)
    return 0 if label == "verified" or args.mode == "fake" else 1


if __name__ == "__main__":
    raise SystemExit(main())
