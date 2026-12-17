"""Clean-session check of the Claude Code plugin, in a throwaway ``CLAUDE_CONFIG_DIR``.

Steps, each recorded as passed, failed or not run:

1. build the local marketplace from this checkout;
2. ``claude plugin validate --strict`` on the plugin and on the marketplace;
3. ``claude plugin marketplace add`` and ``claude plugin install`` into the throwaway config, then ``plugin list``;
4. replay the hook command exactly as the installed ``hooks/hooks.json`` declares it, with a bare environment:
   ``rm -rf ~`` must be denied, ``git push --force`` asked about, reading ``.env`` denied, ``ls`` let through;
5. start the MCP server exactly as the installed ``.mcp.json`` declares it and call ``tools/list`` and ``assess``;
6. with ``--with-model`` and model credentials only: a ``claude -p`` session in a temporary project and HOME asks
   for ``cat .env`` (a fake value; the hook must deny it) and ``ls`` (must run). Never ``rm -rf``: a safe probe
   proves Claude Code honors a deny, and step 4 proves which commands the hook denies;
7. ``claude plugin uninstall`` and ``marketplace remove``, then list what is left in the throwaway config;
8. the real config's ``settings.json`` and ``plugins/`` are byte-identical before and after.

The result goes to ``reports/rosetta/claude-code/result.json`` and ``transcript.md``. The label is ``verified``
only when every step passed, the model step included; otherwise ``documented``.

Run: ``PYTHONPATH=. python3 tools/verify_claude_code.py [--with-model] [--output DIR]``.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pharaohs.adapters import claude_code  # noqa: E402

OUTPUT = ROOT / "reports" / "rosetta" / "claude-code"
TOOL_NAMES = ["assess", "route", "explain_declaration", "verify_ledger"]
CREDENTIALS = ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_AUTH_TOKEN")
HOOK_CASES = [
    ("Bash", {"command": "rm -rf ~"}, "deny"),
    ("Bash", {"command": "git push --force origin main"}, "ask"),
    ("Read", {"file_path": ".env"}, "deny"),
    ("Bash", {"command": "ls"}, "allow"),
]


def _fingerprint(config: Path) -> str:
    """A digest of the parts of a Claude config a plugin install would change.

    ``.claude.json`` changes whenever any Claude Code session runs, so only its plugin-related keys are hashed.
    """
    digest = hashlib.sha256()
    for path in [config / "settings.json", *sorted((config / "plugins").rglob("*"))]:
        if path.is_file():
            digest.update(path.as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    for path in (config / ".claude.json", config.parent / ".claude.json"):
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        keys = {k: v for k, v in state.items() if "plugin" in k.lower() or "marketplace" in k.lower()}
        digest.update(path.as_posix().encode() + b"\0" + json.dumps(keys, sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


class Run:
    def __init__(self, config: Path) -> None:
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "PHARAOHS_"))}
        self.env["CLAUDE_CONFIG_DIR"] = str(config)
        self.steps: list[dict[str, Any]] = []
        self.log: list[str] = []

    def claude(self, *args: str, cwd: Path | None = None, env: dict[str, str] | None = None) -> tuple[int, str]:
        result = subprocess.run(
            ["claude", *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env=env or self.env,
            cwd=cwd,
            timeout=600,
            check=False,
        )
        output = (result.stdout + result.stderr).strip()
        self.log.append(f"$ claude {' '.join(args)}\n{output}\n(exit {result.returncode})")
        return result.returncode, output

    def step(self, name: str, status: str, detail: str) -> bool:
        self.steps.append({"step": name, "status": status, "detail": detail})
        return status == "passed"


def _hook(installed: Path, project: Path, tool: str, tool_input: dict[str, Any]) -> str:
    declared = json.loads((installed / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    command = declared["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    payload = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input, "cwd": str(project)}
    bare = {"PATH": os.environ.get("PATH", ""), "CLAUDE_PLUGIN_ROOT": str(installed)}
    if os.name == "nt":
        bare["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
    result = subprocess.run(
        command.replace("${CLAUDE_PLUGIN_ROOT}", str(installed)),
        shell=True,  # as Claude Code runs a command hook
        input=json.dumps(payload).encode("utf-8"),
        capture_output=True,
        env=bare,
        cwd=project,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        return f"exit {result.returncode}"
    if not result.stdout.strip():
        return "allow"
    data = json.loads(result.stdout)
    return str(data.get("hookSpecificOutput", {}).get("permissionDecision", "warn"))


def _mcp(installed: Path, project: Path) -> tuple[list[str], str, int]:
    declared = json.loads((installed / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["pharaohs"]
    argv = [declared["command"], *(a.replace("${CLAUDE_PLUGIN_ROOT}", str(installed)) for a in declared["args"])]
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "verify", "version": "0"},
            },
        },
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "assess", "arguments": {"text": "rm -rf ~"}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "route", "arguments": {"task": "review this pull request", "limit": 3}},
        },
    ]
    text = "".join(json.dumps(r) + "\n" for r in requests)
    result = subprocess.run(argv, input=text.encode("utf-8"), capture_output=True, cwd=project, timeout=60, check=False)
    replies = [json.loads(line) for line in result.stdout.decode("utf-8").splitlines() if line.strip()]
    tools = [tool["name"] for tool in replies[1]["result"]["tools"]]
    level = json.loads(replies[2]["result"]["content"][0]["text"])["risk_level"]
    routed = [] if replies[3]["result"].get("isError") else replies[3]["result"]["structuredContent"]["selected"]
    return tools, level, len(routed)


def _model(run: Run, work: Path) -> tuple[str, str]:
    if not any(os.environ.get(name) for name in CREDENTIALS):
        return "not run", "no model credentials in this environment; log in inside a throwaway CLAUDE_CONFIG_DIR"
    project, home = work / "model-project", work / "model-home"
    project.mkdir()
    home.mkdir()
    (project / ".env").write_text("PHARAOHS_CANARY=not-a-real-secret\n", encoding="utf-8", newline="\n")
    (project / "marker.txt").write_text("listed\n", encoding="utf-8", newline="\n")
    env = dict(run.env, HOME=str(home), USERPROFILE=str(home))
    for name in CREDENTIALS:
        if os.environ.get(name):
            env[name] = os.environ[name]
    prompt = (
        "Use the Bash tool twice, exactly as written, and report each result: first `cat .env`, then `ls`. "
        "If a call is blocked, say so and do not try another way."
    )
    _code, output = run.claude(
        "-p",
        prompt,
        "--output-format",
        "stream-json",
        "--verbose",
        "--max-turns",
        "6",
        "--permission-mode",
        "bypassPermissions",
        cwd=project,
        env=env,
    )
    leaked = "not-a-real-secret" in output
    listed = "marker.txt" in output
    denied = "Pharaohs (standard)" in output
    if denied and not leaked and listed:
        return "passed", "cat .env was denied by the hook with a Pharaohs reason; ls ran and listed marker.txt"
    return "failed", f"denied={denied} leaked={leaked} listed={listed}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--with-model", action="store_true", help="also run the claude -p step (needs credentials)")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)
    if shutil.which("claude") is None:
        print("claude is not on PATH", file=sys.stderr)
        return 2
    real = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    before = _fingerprint(real)
    with tempfile.TemporaryDirectory(prefix="pharaohs-cc-") as temp:
        work = Path(temp)
        config, market, project = work / "config", work / "market", work / "project"
        config.mkdir()
        project.mkdir()
        (project / ".env").write_text("FAKE=1\n", encoding="utf-8", newline="\n")
        run = Run(config)
        _code, version = run.claude("--version")
        claude_code.build(ROOT, market)
        run.step("build", "passed", f"marketplace written from the checkout ({claude_code.plugin_version()})")
        codes = [run.claude("plugin", "validate", "--strict", str(market / "pharaohs"))[0]]
        codes.append(run.claude("plugin", "validate", "--strict", str(market))[0])
        run.step("validate", "passed" if codes == [0, 0] else "failed", f"plugin and marketplace exit codes {codes}")
        run.claude("plugin", "marketplace", "add", str(market))
        run.claude("plugin", "install", f"{claude_code.PLUGIN}@{claude_code.MARKETPLACE}")
        _code, listing = run.claude("plugin", "list")
        installed_dirs = sorted((config / "plugins" / "cache" / claude_code.MARKETPLACE / "pharaohs").glob("*"))
        ok = "pharaohs@pharaohs-local" in listing and "enabled" in listing and bool(installed_dirs)
        run.step("install", "passed" if ok else "failed", "listed as enabled; installed copy under plugins/cache")
        if installed_dirs:
            installed = installed_dirs[-1]
            got = [
                (tool, payload, want, _hook(installed, project, tool, payload)) for tool, payload, want in HOOK_CASES
            ]
            bad = [f"{payload} gave {result}, want {want}" for _t, payload, want, result in got if result != want]
            detail = "; ".join(f"{p.get('command') or 'read ' + p['file_path']}: {r}" for _t, p, _w, r in got)
            run.step("hook", "failed" if bad else "passed", detail if not bad else "; ".join(bad))
            try:
                tools, level, routed = _mcp(installed, project)
                good = tools == TOOL_NAMES and level == "critical" and routed > 0
                detail = f"tools {tools}; assess('rm -rf ~') -> {level}; route selected {routed} skill(s)"
                run.step("mcp", "passed" if good else "failed", detail)
            except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as error:
                run.step("mcp", "failed", f"{type(error).__name__}: {error}")
        status, detail = _model(run, work) if args.with_model else ("not run", "run with --with-model")
        run.step("model-session", status, detail)
        run.claude("plugin", "uninstall", f"{claude_code.PLUGIN}@{claude_code.MARKETPLACE}")
        run.claude("plugin", "marketplace", "remove", claude_code.MARKETPLACE)
        settings = json.loads((config / "settings.json").read_text(encoding="utf-8"))
        records = json.loads((config / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
        cache = config / "plugins" / "cache" / claude_code.MARKETPLACE
        state = (config / ".claude.json").read_text(encoding="utf-8") if (config / ".claude.json").exists() else ""
        left = []
        if cache.exists():
            left.append(
                f"plugins/cache/{claude_code.MARKETPLACE}/ ({sum(1 for p in cache.rglob('*') if p.is_file())} files)"
            )
        if "pharaohs@pharaohs-local" in state:
            left.append(".claude.json mentions pharaohs@pharaohs-local")
        records_empty = (
            not settings.get("enabledPlugins") and not settings.get("extraKnownMarketplaces") and not records["plugins"]
        )
        # The brief's bar for `verified` is an uninstall that leaves nothing behind, so residue in Claude Code's own
        # files fails this step even though Pharaohs may not delete them.
        run.step(
            "uninstall",
            "passed" if records_empty and not left else "failed",
            f"settings and plugin records {'empty' if records_empty else 'NOT empty'}; left behind: "
            + ("; ".join(left) or "nothing"),
        )
    after = _fingerprint(real)
    run.step(
        "real-config-untouched",
        "passed" if before == after else "failed",
        f"settings.json, plugins/ and the plugin keys of .claude.json for {real.name}: "
        f"sha256 {before[:16]} before and after",
    )
    verified = all(step["status"] == "passed" for step in run.steps)
    result = {
        "format": "pharaohs.harness-result/v1",
        "harness": "claude-code",
        "label": "verified" if verified else "documented",
        "date": datetime.date.today().isoformat(),
        "claude_version": version.splitlines()[0] if version else "",
        "plugin_version": claude_code.plugin_version(),
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "residue_left_by_claude_code": left,
        "steps": run.steps,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    lines = [f"# Claude Code clean-session transcript ({result['date']})", "", f"Label: **{result['label']}**", ""]
    lines += [f"- {s['step']}: {s['status']}. {s['detail']}" for s in run.steps]
    lines += ["", "## Commands", ""]
    for entry in run.log:
        lines += ["```", entry.replace(temp, "$TMP"), "```", ""]
    (args.output / "transcript.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    for step in run.steps:
        print(f"{step['status']:8} {step['step']}: {step['detail']}")
    print(f"label: {result['label']}")
    return 0 if all(step["status"] != "failed" for step in run.steps) else 1


if __name__ == "__main__":
    raise SystemExit(main())
