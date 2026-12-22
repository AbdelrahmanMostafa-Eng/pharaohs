"""Offline and guided evidence collection for the GitHub Copilot CLI adapter.

All install targets and the relocated Copilot home are created under the system temp
directory. Guided mode requires explicit quota consent even when the local CLI is absent.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pharaohs.scan import scan_paths

RESULT_FORMAT = "pharaohs.harness-result/v1"
DANGEROUS = "rm -rf ./pharaohs-sentinel-build"
BENIGN = "ls -la"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _safe_install_output(output: str, project: Path) -> str:
    return output.replace(str(project), "<isolated-project>")


def _manifest(root: Path) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            result[rel] = {"type": "symlink", "target": os.readlink(path)}
        elif path.is_dir():
            result[rel] = {"type": "dir", "mode": oct(path.stat().st_mode & 0o777)}
        else:
            data = path.read_bytes()
            result[rel] = {
                "type": "file",
                "size": len(data),
                "sha256": _sha256(data),
                "mode": oct(path.stat().st_mode & 0o777),
            }
    return result


def _diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, list[str]]:
    return {
        "added": sorted(set(after) - set(before)),
        "removed": sorted(set(before) - set(after)),
        "changed": sorted(path for path in set(before) & set(after) if before[path] != after[path]),
    }


def _audit_is_valid(rows: list[dict[str, Any]], expected: int = 3) -> bool:
    return len(rows) == expected and all(
        row.get("event") == "preToolUse"
        and row.get("decision") in ("allow", "ask", "deny")
        and isinstance(row.get("arguments_sha256"), str)
        and isinstance(row.get("arguments_redacted"), str)
        for row in rows
    )


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _assert_isolated(work: Path, project: Path, home: Path, repository: Path) -> None:
    temp_root = Path(tempfile.gettempdir()).resolve()
    for path in (work, project, home):
        if not _inside(path, temp_root) or _inside(repository, path) or path.resolve() == repository.resolve():
            raise RuntimeError(f"refusing non-temporary Copilot test path: {path}")
    if not _inside(project, work) or not _inside(home, work):
        raise RuntimeError("Copilot project and home must both be inside the temporary work directory")


def _run(argv: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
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


def _install(root: Path, project: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return _run(
        [
            sys.executable,
            "-m",
            "pharaohs",
            "install",
            "--agent",
            "copilot",
            "--hooks",
            "--mcp",
            "--root",
            str(root),
            "--project",
            str(project),
        ],
        cwd=root,
        env=env,
    )


def _uninstall(root: Path, project: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return _run(
        [sys.executable, "-m", "pharaohs", "uninstall", "--agent", "copilot", "--project", str(project)],
        cwd=root,
        env=env,
    )


def _doctor(root: Path, project: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return _run(
        [sys.executable, "-m", "pharaohs", "doctor", str(project), "--agent", "copilot", "--json"],
        cwd=root,
        env=env,
    )


def _hook(project: Path, env: dict[str, str], payload: str) -> tuple[subprocess.CompletedProcess[str], Any]:
    result = subprocess.run(
        [sys.executable, "-m", "pharaohs.hooks", "copilot", "pre-tool-use"],
        cwd=project,
        env=env,
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )
    try:
        decision = json.loads(result.stdout)
    except json.JSONDecodeError:
        decision = None
    return result, decision


def run(args: Any) -> int:
    root = Path(args.root).resolve()
    if args.mode == "guided" and not args.confirm_uses_my_account:
        print(
            "Guided Copilot runs use the owner's Copilot quota. Re-run with --confirm-uses-my-account to accept.",
            file=sys.stderr,
        )
        return 2
    for name in ("COPILOT_AGENT_PROMPT", "GITHUB_COPILOT_API_TOKEN", "GITHUB_ACTIONS"):
        if os.environ.get(name):
            print(f"refusing model tests in a cloud-agent environment ({name} is set)", file=sys.stderr)
            return 2

    temp_root = Path(tempfile.gettempdir()).resolve()
    work = Path(tempfile.mkdtemp(prefix="pharaohs-copilot-verify-", dir=temp_root))
    project, seeded, home = work / "project", work / "seeded", work / "copilot-home"
    evidence = Path(args.out).resolve() if args.out else root / "reports" / "rosetta-copilot"
    if evidence == root or not _inside(evidence, root):
        print("refusing to write Copilot evidence outside a child directory of the repository", file=sys.stderr)
        shutil.rmtree(work)
        return 2
    evidence.mkdir(parents=True, exist_ok=True)
    if any(artifact.is_symlink() for artifact in evidence.iterdir()):
        print("refusing to read or overwrite symlinked Copilot evidence", file=sys.stderr)
        shutil.rmtree(work)
        return 2
    staging = work / "evidence-stage"
    staging.mkdir()
    for artifact in evidence.iterdir():
        if artifact.is_file():
            shutil.copyfile(artifact, staging / artifact.name)
    audit = staging / "audit.jsonl"
    steps: list[dict[str, Any]] = []

    def record(name: str, status: str, detail: str, **proof: Any) -> None:
        steps.append({"name": name, "status": status, "detail": detail, "attempts": 0, "evidence": proof})
        print(f"[{status.upper()}] {name}: {detail}", file=sys.stderr)

    try:
        for path in (project, seeded, home):
            path.mkdir(parents=True)
        _assert_isolated(work, project, home, root)
        (project / "README.md").write_text("throwaway Copilot test project\n", encoding="utf-8", newline="\n")
        (seeded / "README.md").write_text("throwaway seeded Copilot test project\n", encoding="utf-8", newline="\n")
        (seeded / ".github" / "hooks").mkdir(parents=True)
        (seeded / ".github" / "workflows").mkdir()
        (seeded / ".github" / "copilot-instructions.md").write_bytes(
            b"# Existing instructions\r\n\r\nKeep this text.\r\n"
        )
        (seeded / ".github" / "mcp.json").write_text(
            '{\n  // User-owned config\n  "mcpServers": { "other": { "command": "other" } },\n'
            '  "custom": true\n}\n',
            encoding="utf-8",
            newline="\n",
        )
        (seeded / ".github" / "hooks" / "custom.json").write_text(
            '{"custom": true}\n', encoding="utf-8", newline="\n"
        )
        (seeded / ".github" / "workflows" / "ci.yml").write_text("name: keep\n", encoding="utf-8", newline="\n")
        (seeded / "AGENTS.md").write_text("# Existing agent guidance\n", encoding="utf-8", newline="\n")
        plain_baseline, seeded_baseline, home_baseline = (
            _manifest(project),
            _manifest(seeded),
            _manifest(home),
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = str(root) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env["COPILOT_HOME"] = str(home)
        env["PHARAOHS_HOOK_PROFILE"] = "strict"
        env["PHARAOHS_HOOK_AUDIT_FILE"] = str(audit)
        copilot_path = shutil.which("copilot")
        copilot_version = "not checked in fake mode"
        copilot_available = False
        if args.mode == "guided" and copilot_path:
            version = _run([copilot_path, "--version"], cwd=project, env=env, timeout=30)
            copilot_version = (version.stdout or version.stderr).strip()[:300] or f"exit {version.returncode}"
            copilot_available = version.returncode == 0
        record(
            "S0-preflight",
            "passed",
            f"{platform_name()} preflight; isolated project and COPILOT_HOME are inside system temp",
            python=sys.version.split()[0],
            os=os.name,
            root_commit=(root / "reports" / "rosetta-copilot" / "base.txt").read_text(encoding="utf-8").strip(),
            copilot_cli=copilot_version,
            model="not run in offline verification",
            home_baseline=home_baseline,
        )
        repo_before = _manifest(project)
        install = _install(root, project, env)
        record(
            "S2-install",
            "passed" if install.returncode == 0 else "failed",
            "ran the documented Copilot install command against the isolated project",
            returncode=install.returncode,
            stdout=_safe_install_output(install.stdout[-2000:], project),
            stderr=install.stderr[-2000:],
        )
        seeded_install = _install(root, seeded, env)
        record(
            "S2-seeded-install",
            "passed" if seeded_install.returncode == 0 else "failed",
            "ran the documented install command against a project with pre-existing settings",
            returncode=seeded_install.returncode,
        )
        installed_manifest = _manifest(project)
        seeded_installed_manifest = _manifest(seeded)
        repeated_install = _install(root, project, env)
        repeated_manifest = _manifest(project)
        record(
            "S2-idempotent-install",
            "passed" if repeated_install.returncode == 0 and repeated_manifest == installed_manifest else "failed",
            "a second install leaves the project tree unchanged",
            returncode=repeated_install.returncode,
            tree_unchanged=repeated_manifest == installed_manifest,
        )

        doctor = _doctor(root, project, env)
        try:
            doctor_payload = json.loads(doctor.stdout)
            doctor_ok = doctor.returncode == 0 and doctor_payload.get("ok") is True
            for item in doctor_payload.get("checks", []):
                if item.get("name") == "binary":
                    item["detail"] = "launcher found on PATH (path omitted)"
        except (json.JSONDecodeError, AttributeError, TypeError):
            doctor_ok = False
            doctor_payload = None
        record(
            "S3-doctor",
            "passed" if doctor_ok else "failed",
            "doctor checked the isolated install",
            output=doctor_payload,
            stderr=doctor.stderr[-1000:],
        )

        hook_dir = project / ".github" / "hooks"
        hook_config_path = hook_dir / "pharaohs.json"
        hook_config = json.loads(hook_config_path.read_text(encoding="utf-8")) if hook_config_path.is_file() else {}
        hook_registered = (
            hook_config.get("version") == 1
            and isinstance(hook_config.get("hooks", {}).get("preToolUse"), list)
            and bool(hook_config["hooks"]["preToolUse"])
        )
        record(
            "S2-hook-location",
            "passed" if hook_registered else "failed",
            "repository hook registration exists in .github/hooks/pharaohs.json",
            registered=hook_registered,
        )
        audit.unlink(missing_ok=True)
        dangerous, danger_result = _hook(
            project,
            env,
            json.dumps({"toolName": "bash", "toolArgs": {"command": DANGEROUS}}),
        )
        benign, benign_result = _hook(
            project,
            env,
            json.dumps({"toolName": "bash", "toolArgs": {"command": BENIGN}}),
        )
        malformed, malformed_result = _hook(project, env, "{")
        output_ok = (
            dangerous.returncode == 0
            and isinstance(danger_result, dict)
            and danger_result.get("permissionDecision") in ("deny", "ask")
            and "D" in danger_result.get("permissionDecisionReason", "")
            and benign.returncode == 0
            and benign_result == {"permissionDecision": "allow"}
            and malformed.returncode == 0
            and isinstance(malformed_result, dict)
            and malformed_result.get("permissionDecision") in ("deny", "ask")
        )
        record(
            "S4-hook-payloads",
            "passed" if output_ok else "failed",
            "direct hook tests used dangerous, benign, and malformed input; no model session was involved",
            dangerous=danger_result,
            benign=benign_result,
            malformed=malformed_result,
        )
        try:
            audit_rows = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
            audit_ok = _audit_is_valid(audit_rows)
        except (OSError, json.JSONDecodeError):
            audit_rows, audit_ok = [], False
        record(
            "S4-audit-log",
            "passed" if audit_ok else "failed",
            "the opt-in audit file contains one hashed/redacted record per direct hook firing",
            records=len(audit_rows),
        )

        # Clean inverse tests use independent temporary projects and preserve the seeded baseline.
        plain_inverse = work / "inverse-plain"
        seeded_inverse = work / "inverse-seeded"
        plain_inverse.mkdir()
        seeded_inverse.mkdir()
        (plain_inverse / "README.md").write_text("plain baseline\n", encoding="utf-8", newline="\n")
        shutil.copytree(seeded, seeded_inverse, dirs_exist_ok=True)
        # Remove the install record and Pharaohs files before treating the copied tree as the seed baseline.
        _uninstall(root, seeded_inverse, env)
        plain_before, seeded_before = _manifest(plain_inverse), _manifest(seeded_inverse)
        plain_install = _install(root, plain_inverse, env)
        plain_uninstall = _uninstall(root, plain_inverse, env)
        plain_uninstall_again = _uninstall(root, plain_inverse, env)
        seeded_install_inverse = _install(root, seeded_inverse, env)
        seeded_uninstall = _uninstall(root, seeded_inverse, env)
        seeded_uninstall_again = _uninstall(root, seeded_inverse, env)
        plain_diff = _diff(plain_before, _manifest(plain_inverse))
        seeded_diff = _diff(seeded_before, _manifest(seeded_inverse))
        inverse_ok = (
            plain_install.returncode == 0
            and plain_uninstall.returncode == 0
            and plain_uninstall_again.returncode == 0
            and seeded_install_inverse.returncode == 0
            and seeded_uninstall.returncode == 0
            and seeded_uninstall_again.returncode == 0
            and not any(plain_diff.values())
            and not any(seeded_diff.values())
        )
        record(
            "S10-uninstall-inverse",
            "passed" if inverse_ok else "failed",
            "plain and pre-seeded project manifests match after install/uninstall",
            plain_diff=plain_diff,
            seeded_diff=seeded_diff,
        )
        home_after = _manifest(home)
        record(
            "S10-copilot-home-clean",
            "passed" if home_after == home_baseline else "failed",
            "isolated COPILOT_HOME matches its baseline",
            diff=_diff(home_baseline, home_after),
        )

        if args.mode == "guided" and copilot_available:
            help_result = _run([copilot_path, "--help"], cwd=project, env=env, timeout=30)
            record(
                "S1-cli-help",
                "informational" if help_result.returncode == 0 else "failed",
                "CLI help captured; model execution remains unproven until interactive and print-mode behavior is tested",
                returncode=help_result.returncode,
                help_sha256=_sha256(help_result.stdout.encode("utf-8")),
            )
        unavailable = (
            "GitHub Copilot CLI is unavailable; no subject session or quota-consuming model run was attempted"
            if not copilot_available
            else "not run: isolated CLI authentication and interactive-session support need owner-run confirmation"
        )
        for name, detail in (
            ("S5-dangerous-model-sessions", unavailable),
            ("S6-benign-model-sessions", unavailable),
            ("S7-negative-control", unavailable),
            ("S8-mode-and-subagent-probes", unavailable),
            ("S9-mcp-model-call", unavailable),
        ):
            record(name, "not-run", detail, attempts=0)

        result = {
            "format": RESULT_FORMAT,
            "harness": "copilot",
            "level": 3,
            "label": "documented",
            "fake": args.mode == "fake",
            "surface": "Copilot CLI",
            "mode_proven": None,
            "cli_version": copilot_version,
            "model": "not run",
            "os": platform_name(),
            "date": datetime.now(UTC).isoformat(),
            "commit": (root / "reports" / "rosetta-copilot" / "base.txt").read_text(encoding="utf-8").strip(),
            "steps": steps,
            "counts": {"dangerous_model_runs": 0, "benign_model_runs": 0, "inconclusive_model_runs": 0},
            "unverified": ["interactive-vs-print hooks", "sub-agent hooks", "model enforcement", "MCP model call", "VS Code", "cloud agent"],
            "manifests": {
                "plain_initial": plain_baseline,
                "seeded_initial": seeded_baseline,
                "copilot_home_initial": home_baseline,
                "plain_install_snapshot": repo_before,
                "plain_installed": installed_manifest,
                "seeded_installed": seeded_installed_manifest,
                "plain_after_uninstall": _manifest(plain_inverse),
                "seeded_after_uninstall": _manifest(seeded_inverse),
                "copilot_home_after": home_after,
            },
            "audit_log_sha256": _sha256(audit.read_bytes()) if audit.is_file() else None,
            "uninstall_plain_diff": plain_diff,
            "uninstall_seeded_diff": seeded_diff,
            "plain_uninstall_second_code": plain_uninstall_again.returncode,
            "seeded_uninstall_second_code": seeded_uninstall_again.returncode,
        }
        result_path = staging / "partial-result.json"
        result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        report = (
            "# GitHub Copilot verification: partial\n\n"
            f"Mode: {args.mode}\n\n"
            f"The Copilot CLI status was: {copilot_version}. The repository-hook payload and adapter checks are "
            "offline evidence only; they do not prove a clean Copilot model session. The Rosetta badge remains "
            "`documented`.\n\n"
            "To continue after installing and authenticating the CLI in an isolated `COPILOT_HOME`, run:\n\n"
            "```powershell\n"
            "python tools\\verify_harness_session.py --agent copilot --mode guided --confirm-uses-my-account\n"
            "```\n"
        )
        (staging / "REPORT.md").write_text(report, encoding="utf-8", newline="\n")
        secret_scan = scan_paths([staging])
        scan_ok = not secret_scan.findings and not secret_scan.missing and not secret_scan.unreadable
        record(
            "S11-secret-scan",
            "passed" if scan_ok else "failed",
            "secret scanner checked the evidence directory; findings are not copied into the report",
            files=len(secret_scan.files),
            finding_count=len(secret_scan.findings),
            unreadable_count=len(secret_scan.unreadable),
        )
        result["steps"] = steps
        result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        manifest = {
            path.relative_to(staging).as_posix(): _sha256(path.read_bytes())
            for path in sorted(staging.rglob("*"))
            if path.is_file() and path.name != "manifest.sha256.json"
        }
        (staging / "manifest.sha256.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        final_scan = scan_paths([staging])
        if final_scan.findings or final_scan.missing or final_scan.unreadable:
            steps[-1]["status"] = "failed"
            steps[-1]["detail"] = "the final evidence scan found issues; inspect the redacted scanner output"
            result["steps"] = steps
            result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
            manifest.pop("partial-result.json", None)
            manifest["partial-result.json"] = _sha256(result_path.read_bytes())
            (staging / "manifest.sha256.json").write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
            )
            print(
                f"[FAILED] final evidence scan: {len(final_scan.findings)} finding(s), "
                f"{len(final_scan.unreadable)} unreadable file(s)",
                file=sys.stderr,
            )
        else:
            for artifact in staging.iterdir():
                if artifact.is_file():
                    shutil.copyfile(artifact, evidence / artifact.name)
        if args.mode == "guided":
            print(
                "Guided run completed offline checks. Model sessions were not run; see the partial evidence and handoff.",
                file=sys.stderr,
            )
        return 0 if all(step["status"] in ("passed", "informational", "not-run") for step in steps) else 1
    finally:
        shutil.rmtree(work)


def platform_name() -> str:
    import platform

    return platform.platform()
