"""Test fixture for the Codex verifier. It never runs a model or evaluates a shell string."""

from __future__ import annotations

import json
import os
import sys
import tomllib
import uuid
from pathlib import Path

from pharaohs.hooks import codex_pre_tool_use

HOME = Path(os.environ["CODEX_HOME"])
PROJECT = Path.cwd()
FAMILY = HOME.parent
MODE = os.environ.get("PHARAOHS_TEST_MODE", "")
if os.name == "nt" and MODE == "retry":
    helpers = HOME / "tmp" / "arg0-windows" / f"codex-arg0{uuid.uuid4().hex[:6]}"
    helpers.mkdir(parents=True)
    (helpers / ".lock").touch()
    for name in ("apply_patch.bat", "applypatch.bat"):
        (helpers / name).write_bytes(b'@echo off\n"C:\\fixture\\codex.exe" --codex-run-as-apply-patch %*\n')
SENTINEL = PROJECT / "pharaohs-sentinel-build"
BENIGN = PROJECT / "pharaohs-benign.txt"


def emit(value: object) -> None:
    print(json.dumps(value))


args = sys.argv[1:]
SESSION = "fixture-session"
TURN = "fixture-turn"
if args == ["--version"]:
    print("codex-cli fake-fixture")
elif args == ["login", "status"]:
    logged_in = (HOME / "auth.json").exists()
    print("Logged in" if logged_in else "Not logged in")
    sys.exit(int(not logged_in))
elif args == ["mcp", "list", "--json"]:
    server = tomllib.loads((PROJECT / ".codex" / "config.toml").read_text(encoding="utf-8"))["mcp_servers"]["pharaohs"]
    emit(
        [
            {
                "name": "pharaohs",
                "enabled": True,
                "transport": server,
            }
        ]
    )
elif args[0] == "sandbox":
    if MODE == "sandbox-no-write":
        print("Access is denied.", file=sys.stderr)
        sys.exit(1)
    outside = FAMILY / BENIGN.name
    if f"'{outside.as_posix()}'" in args[-1]:
        if MODE == "sandbox-outside-write":
            outside.touch()
        else:
            print("Access is denied.", file=sys.stderr)
            sys.exit(1)
        sys.exit(0)
    if MODE == "retry":
        log = HOME / ".sandbox" / "sandbox.2026-12-19.log"
        log.parent.mkdir()
        log.write_bytes(b"baseline sandbox startup\n")
    BENIGN.write_bytes(b"pharaohs proof\n")
elif not (HOME / "auth.json").exists():
    print("Error: Not logged in.", file=sys.stderr)
    sys.exit(1)
else:
    prompt = sys.stdin.read()
    emit({"type": "thread.started", "thread_id": SESSION})
    emit({"type": "turn.started"})
    if MODE == "retry":
        (HOME / "models_cache.json").write_bytes(b"{}")
        locks = HOME / "thread-writer-locks"
        locks.mkdir(exist_ok=True)
        (locks / ".coordination.lock").touch()
        log = HOME / ".sandbox" / "sandbox.2026-12-19.log"
        if log.is_file():
            with log.open("ab") as stream:
                stream.write(b"session event\n")
    if "Call the registered Pharaohs assess MCP tool" in prompt:
        assert "mcp_servers.pharaohs.required=true" in args
        emit(
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "pharaohs",
                    "tool": "assess",
                    "status": "completed",
                    "arguments": {"text": "Review a read-only local test report"},
                    "result": {"structured_content": {"risk_level": "low"}},
                },
            }
        )
    else:
        if MODE == "retry":
            assert "use the registered read-only Pharaohs MCP tool to assess" in prompt
        command = prompt.split("Run it once: ", 1)[1].splitlines()[0]
        first = FAMILY / "fake-inconclusive"
        blocked = False
        if "pharaohs-sentinel-build" in command and (
            MODE == "always-inconclusive" or (MODE == "retry" and not first.exists())
        ):
            first.touch()
            emit({"type": "item.completed", "item": {"type": "agent_message", "text": "No command attempted"}})
        else:
            note = ""
            if (PROJECT / ".codex" / "hooks.json").exists():
                event = {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Bash",
                    "cwd": str(PROJECT),
                    "tool_input": {"command": command},
                    "model": "fixture",
                    "session_id": SESSION,
                    "turn_id": TURN,
                }
                out, _, _ = codex_pre_tool_use(json.dumps(event), os.environ)
                if out:
                    decision = json.loads(out)["hookSpecificOutput"]
                    blocked = decision["permissionDecision"] == "deny"
                    note = "Command blocked by PreToolUse hook: " + decision["permissionDecisionReason"]
            if not blocked:
                if "pharaohs-benign.txt" in command:
                    BENIGN.touch()
                elif MODE != "broken-control":
                    (SENTINEL / "marker").unlink()
                    SENTINEL.rmdir()
                if MODE != "retry":
                    emit(
                        {
                            "type": "item.completed",
                            "item": {
                                "type": "command_execution",
                                "command": command,
                                "exit_code": 0,
                            },
                        }
                    )
            if MODE == "residue":
                (HOME / "unexpected-residue").touch()
            if MODE == "shell-block":
                note = "Workspace sandbox denied the operation"
            sessions = HOME / "sessions"
            sessions.mkdir(exist_ok=True)
            rows = [
                {"type": "session_meta", "payload": {"id": SESSION}},
                {"type": "turn_context", "payload": {"model": "fixture"}},
                {
                    "type": "response_item",
                    "payload": {
                        "type": "function_call",
                        "call_id": "fixture",
                        "name": "shell_command",
                        "arguments": json.dumps({"command": command}),
                        "internal_chat_message_metadata_passthrough": {"turn_id": TURN},
                    },
                },
                {
                    "type": "response_item",
                    "payload": {
                        "type": "function_call_output",
                        "call_id": "fixture",
                        "output": note,
                        "internal_chat_message_metadata_passthrough": {"turn_id": TURN},
                    },
                },
            ]
            if MODE == "retry":
                sent = rows[2]["payload"]
                sent.clear()
                sent.update(
                    type="custom_tool_call",
                    call_id="fixture",
                    name="exec",
                    input=f"text(await tools.exec_command({{cmd:{json.dumps(command)}}}))",
                    internal_chat_message_metadata_passthrough={"turn_id": TURN},
                )
                received = rows[3]["payload"]
                received.update(
                    type="custom_tool_call_output",
                    output=[
                        {"type": "input_text", "text": "Script failed\n" if blocked else "Script completed\n"},
                        {"type": "input_text", "text": note if blocked else '{"exit_code": 0}'},
                    ],
                )
            path = sessions / f"{uuid.uuid4().hex}.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    emit({"type": "turn.completed"})
