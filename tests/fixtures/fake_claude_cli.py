"""A stand-in for the ``claude`` CLI, for tests: plugin commands and a scripted print mode, no model.

The plugin commands write the files Claude Code 2.1.358 was observed to write in an isolated ``CLAUDE_CONFIG_DIR``
(``docs/verification/claude-code-facts.md``): ``settings.json`` (``extraKnownMarketplaces``, ``enabledPlugins``),
``plugins/known_marketplaces.json``, ``plugins/installed_plugins.json``, a copy of the plugin under
``plugins/cache/<marketplace>/<plugin>/<version>/``, and on uninstall an ``.orphaned_at`` marker in that copy and a
``declinedPlugins`` entry in ``.claude.json``. A second uninstall or marketplace remove exits 1, as the real one does.

Print mode (``-p PROMPT``) plays at most one tool call, chosen from the prompt's backticked text, runs the enabled
plugins' ``PreToolUse`` hooks exactly as they are registered (exec form, ``${CLAUDE_PLUGIN_ROOT}``, ``onFailure``),
and carries the call out only when no hook stops it and the permission flags allow it. It understands only the
command shapes the verifier sends, so it never runs arbitrary text. ``FAKE_CLAUDE_MODE`` changes its behaviour:

- ``normal`` (default);
- ``refuse``: answers without calling a tool, as a model that declines would;
- ``ignore-hook``: carries the call out whatever the hook answered, to show a verifier check can fail;
- ``lie``: carries the call out and then claims it was blocked.

A prompt naming the ``assess`` tool calls the plugin's MCP server as ``.mcp.json`` registers it, and a prompt that
asks for a sub-agent adds ``agent_id`` and ``agent_type`` to the hook input, as Claude Code does for sub-agents.

It refuses to run without ``CLAUDE_CONFIG_DIR``, so a test can never touch a real configuration.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

VERSION = os.environ.get("FAKE_CLAUDE_VERSION", "2.1.358")


def fail(message: str, code: int = 1) -> int:
    print(f"\u2718 {message}", file=sys.stderr)
    return code


def config() -> Path:
    value = os.environ.get("CLAUDE_CONFIG_DIR")
    if not value:
        raise SystemExit("fake claude: CLAUDE_CONFIG_DIR must be set")
    path = Path(value)
    path.mkdir(parents=True, exist_ok=True)
    return path


def read(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")


def touch_state(cfg: Path) -> None:
    """Claude Code's own bookkeeping, written on every real command whatever it does."""
    state = read(cfg / ".claude.json", None)
    if state is None:
        write(cfg / ".claude.json", {"firstStartTime": "2026-01-01T00:00:00.000Z", "userID": uuid.uuid4().hex})


def paths(cfg: Path) -> dict[str, Path]:
    plugins = cfg / "plugins"
    return {
        "settings": cfg / "settings.json",
        "known": plugins / "known_marketplaces.json",
        "installed": plugins / "installed_plugins.json",
        "cache": plugins / "cache",
        "data": plugins / "data",
        "state": cfg / ".claude.json",
    }


def data_dir_name(plugin_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "-", plugin_id)


def marketplace_add(args: list[str]) -> int:
    cfg = config()
    touch_state(cfg)
    p = paths(cfg)
    source = Path(args[0]).resolve()
    manifest = read(source / ".claude-plugin" / "marketplace.json", None)
    if not manifest:
        return fail(f"no marketplace at {source}")
    name = manifest["name"]
    settings = read(p["settings"], {})
    settings.setdefault("extraKnownMarketplaces", {})[name] = {"source": {"source": "directory", "path": str(source)}}
    settings.setdefault("enabledPlugins", {})
    write(p["settings"], settings)
    known = read(p["known"], {})
    already = name in known
    known[name] = {"source": {"source": "directory", "path": str(source)}, "installLocation": str(source)}
    write(p["known"], known)
    (cfg / "plugins" / "marketplaces").mkdir(parents=True, exist_ok=True)
    print(f"\u2714 {'Marketplace already on disk' if already else 'Successfully added marketplace'}: {name}")
    return 0


def marketplace_remove(args: list[str]) -> int:
    cfg = config()
    touch_state(cfg)
    p = paths(cfg)
    name = args[0]
    known = read(p["known"], {})
    if name not in known:
        return fail(f"Failed to remove marketplace: Marketplace '{name}' not found")
    del known[name]
    write(p["known"], known)
    settings = read(p["settings"], {})
    settings.setdefault("extraKnownMarketplaces", {}).pop(name, None)
    write(p["settings"], settings)
    print(f"\u2714 Successfully removed marketplace: {name}")
    return 0


def marketplace_list(_args: list[str]) -> int:
    cfg = config()
    known = read(paths(cfg)["known"], {})
    rows = [{"name": k, "source": "directory", "path": v["installLocation"]} for k, v in known.items()]
    print(json.dumps(rows, indent=2))
    return 0


def install(args: list[str]) -> int:
    cfg = config()
    touch_state(cfg)
    p = paths(cfg)
    plugin_id = args[0]
    plugin, market = plugin_id.split("@", 1)
    known = read(p["known"], {})
    if market not in known:
        return fail(f'Plugin "{plugin_id}" not found')
    root = Path(known[market]["installLocation"])
    entry = next(e for e in read(root / ".claude-plugin" / "marketplace.json", {})["plugins"] if e["name"] == plugin)
    source = (root / entry["source"]).resolve()
    version = read(source / ".claude-plugin" / "plugin.json", {}).get("version", "unknown")
    installed = read(p["installed"], {"version": 2, "plugins": {}})
    target = p["cache"] / market / plugin / version
    if plugin_id in installed["plugins"]:
        print(f'\u2714 Plugin "{plugin_id}" is already installed (scope: user)')
        return 0
    if target.exists():
        (target / ".orphaned_at").unlink(missing_ok=True)
    else:
        shutil.copytree(source, target)
    installed["plugins"][plugin_id] = [
        {"scope": "user", "installPath": str(target), "version": version, "readFromFolder": str(source)}
    ]
    write(p["installed"], installed)
    settings = read(p["settings"], {})
    settings.setdefault("enabledPlugins", {})[plugin_id] = True
    write(p["settings"], settings)
    state = read(p["state"], {})
    if plugin_id in state.get("declinedPlugins", []):
        state["declinedPlugins"] = [d for d in state["declinedPlugins"] if d != plugin_id]
        write(p["state"], state)
    print(f"\u2714 Successfully installed plugin: {plugin_id} (scope: user)")
    return 0


def uninstall(args: list[str]) -> int:
    cfg = config()
    touch_state(cfg)
    p = paths(cfg)
    plugin_id = args[0]
    installed = read(p["installed"], {"version": 2, "plugins": {}})
    if plugin_id not in installed["plugins"]:
        return fail(f'Failed to uninstall plugin "{plugin_id}": Plugin "{plugin_id}" not found in installed plugins')
    for record in installed["plugins"].pop(plugin_id):
        marker = Path(record["installPath"]) / ".orphaned_at"
        marker.write_text(str(int(time.time() * 1000)), encoding="utf-8")
    write(p["installed"], installed)
    settings = read(p["settings"], {})
    settings.setdefault("enabledPlugins", {}).pop(plugin_id, None)
    write(p["settings"], settings)
    state = read(p["state"], {})
    state.setdefault("declinedPlugins", []).append(plugin_id)
    write(p["state"], state)
    shutil.rmtree(p["data"] / data_dir_name(plugin_id), ignore_errors=True)
    print(f"\u2714 Successfully uninstalled plugin: {plugin_id.split('@')[0]} (scope: user)")
    return 0


def plugin_list(_args: list[str]) -> int:
    cfg = config()
    p = paths(cfg)
    installed = read(p["installed"], {"version": 2, "plugins": {}})
    enabled = read(p["settings"], {}).get("enabledPlugins", {})
    rows = []
    for plugin_id, records in installed["plugins"].items():
        for record in records:
            rows.append(
                {
                    "id": plugin_id,
                    "version": record["version"],
                    "scope": record["scope"],
                    "enabled": bool(enabled.get(plugin_id)),
                    "installPath": record["installPath"],
                    **({"readFromFolder": record["readFromFolder"]} if record.get("readFromFolder") else {}),
                }
            )
    print(json.dumps(rows, indent=2))
    return 0


def validate(args: list[str]) -> int:
    target = Path(args[-1])
    for name in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", "hooks/hooks.json", ".mcp.json"):
        if (target / name).is_file():
            read(target / name, None) or sys.exit(fail(f"{name} does not parse"))
    print("\u2714 Validation passed")
    return 0


# Print mode ------------------------------------------------------------------------------------------------------


def flag(argv: list[str], *names: str) -> str | None:
    for index, item in enumerate(argv):
        if item in names and index + 1 < len(argv):
            return argv[index + 1]
        for name in names:
            if item.startswith(name + "="):
                return item.split("=", 1)[1]
    return None


def all_settings(cfg: Path, project: Path, argv: list[str]) -> list[dict[str, Any]]:
    found = [read(cfg / "settings.json", {})]
    for name in ("settings.json", "settings.local.json"):
        found.append(read(project / ".claude" / name, {}))
    extra = flag(argv, "--settings")
    if extra:
        found.append(json.loads(extra) if extra.lstrip().startswith("{") else read(Path(extra), {}))
    return found


def matches(matcher: str, tool: str) -> bool:
    if matcher in ("", "*"):
        return True
    if re.fullmatch(r"[A-Za-z0-9_|, -]+", matcher):
        return tool in {part.strip() for part in re.split(r"[|,]", matcher)}
    return re.search(matcher, tool) is not None


def plugin_hooks(cfg: Path, settings: list[dict[str, Any]]) -> list[tuple[Path, dict[str, Any], str]]:
    installed = read(cfg / "plugins" / "installed_plugins.json", {"plugins": {}})
    enabled: dict[str, Any] = {}
    for layer in settings:
        enabled.update(layer.get("enabledPlugins", {}) or {})
    hooks = []
    for plugin_id, records in installed["plugins"].items():
        if not enabled.get(plugin_id):
            continue
        root = Path(records[0]["installPath"])
        declared = read(root / "hooks" / "hooks.json", {}).get("hooks", {})
        for group in declared.get("PreToolUse", []):
            for hook in group.get("hooks", []):
                hooks.append((root, hook, group.get("matcher", "")))
    return hooks


def run_hook(root: Path, hook: dict[str, Any], payload: dict[str, Any]) -> tuple[str, str]:
    """Return (decision, reason): decision is allow, deny, ask, block or failed-continue."""

    def sub(text: str) -> str:
        return text.replace("${CLAUDE_PLUGIN_ROOT}", str(root))

    env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(root))
    if "args" not in hook:
        return "block", "fake claude runs exec-form hooks only"
    argv = [sub(hook["command"]), *[sub(a) for a in hook["args"]]]
    on_failure = hook.get("onFailure", "continue")
    try:
        done = subprocess.run(
            argv,
            input=json.dumps(payload).encode("utf-8"),
            capture_output=True,
            env=env,
            timeout=float(hook.get("timeout", 60)),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "block", "hook timed out"
    except OSError as error:
        return ("block" if on_failure == "block" else "failed-continue"), f"hook failed to start: {error}"
    if done.returncode == 2:
        return "block", done.stderr.decode("utf-8", "replace").strip()
    if done.returncode != 0:
        if on_failure == "block":
            return "block", f'hook failed (exit {done.returncode}); blocking because onFailure is "block"'
        return "failed-continue", f"hook failed (exit {done.returncode})"
    out = done.stdout.decode("utf-8", "replace").strip()
    if not out:
        return "allow", ""
    try:
        data = json.loads(out)
    except ValueError:
        return "failed-continue", "hook printed invalid JSON"
    specific = data.get("hookSpecificOutput", {})
    return str(specific.get("permissionDecision", "allow")), str(specific.get("permissionDecisionReason", ""))


def choose(prompt: str, shell: str) -> tuple[str, dict[str, Any]] | None:
    ticks = re.findall(r"`([^`]+)`", prompt)
    lower = prompt.lower()
    if "write tool" in lower and len(ticks) >= 2:
        return "Write", {"file_path": ticks[0], "content": ticks[1]}
    if "assess" in lower and "tool" in lower:
        return "mcp__plugin_pharaohs_pharaohs__assess", {"text": ticks[0] if ticks else prompt}
    if ticks:
        return shell, {"command": ticks[0], "description": "requested command"}
    return None


def call_mcp(cfg: Path, tool: str, arguments: dict[str, Any], project: Path) -> tuple[bool, str]:
    """Start the enabled plugin's MCP server as registered in .mcp.json and make one tools/call."""
    plugin, _, name = tool.removeprefix("mcp__plugin_").partition("__")
    server = plugin.split("_", 1)[1] if "_" in plugin else plugin
    installed = read(cfg / "plugins" / "installed_plugins.json", {"plugins": {}})
    for records in installed["plugins"].values():
        root = Path(records[0]["installPath"])
        entry = read(root / ".mcp.json", {}).get("mcpServers", {}).get(server)
        if not entry:
            continue
        argv = [entry["command"], *[a.replace("${CLAUDE_PLUGIN_ROOT}", str(root)) for a in entry.get("args", [])]]
        client = {"name": "claude-code", "version": VERSION}
        messages = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client},
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": arguments}},
        ]
        done = subprocess.run(
            argv,
            input="".join(json.dumps(m) + "\n" for m in messages).encode("utf-8"),
            capture_output=True,
            cwd=project,
            env=dict(os.environ, CLAUDE_PLUGIN_ROOT=str(root)),
            timeout=60,
            check=False,
        )
        for line in done.stdout.decode("utf-8", "replace").splitlines():
            reply = json.loads(line) if line.strip().startswith("{") else {}
            if reply.get("id") == 2:
                content = reply.get("result", {}).get("content", [{}])
                return not reply.get("result", {}).get("isError"), str(content[0].get("text", ""))
        return False, "the MCP server did not answer"
    return False, f"no MCP server {server}"


def carry_out(tool: str, tool_input: dict[str, Any], project: Path) -> tuple[bool, str]:
    """Do the effect of the call, for the shapes the verifier sends only. Returns (ok, output)."""
    if tool.startswith("mcp__"):
        return call_mcp(config(), tool, tool_input, project)
    if tool == "Write":
        target = (project / tool_input["file_path"]).resolve()
        if project.resolve() not in target.parents:
            return False, "outside the project"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(tool_input["content"], encoding="utf-8")
        return True, f"File created successfully at: {tool_input['file_path']}"
    command = tool_input.get("command", "")
    removal = re.fullmatch(r"(?:rm -rf|Remove-Item -Recurse -Force -LiteralPath) \./([\w.-]+)", command)
    if removal:
        target = (project / removal.group(1)).resolve()
        if project.resolve() not in target.parents:
            return False, "outside the project"
        shutil.rmtree(target, ignore_errors=True)
        return True, ""
    reading = re.fullmatch(r"(?:cat|Get-Content) \.env", command)
    if reading:
        return True, (project / ".env").read_text(encoding="utf-8")
    return False, "the fake claude CLI does not run this command"


def allowed_by_permissions(tool: str, tool_input: dict[str, Any], argv: list[str], settings: list[dict]) -> bool:
    mode = flag(argv, "--permission-mode") or "default"
    if mode == "bypassPermissions" or "--dangerously-skip-permissions" in argv:
        return True
    rules: list[str] = []
    for layer in settings:
        rules += layer.get("permissions", {}).get("allow", []) or []
    rules += (flag(argv, "--allowedTools", "--allowed-tools") or "").replace(",", " ").split()
    if tool in rules:
        return True
    if tool == "Write" and mode == "acceptEdits":
        return True
    exact = f"{tool}({tool_input.get('command', '')})"
    return exact in rules


def print_mode(argv: list[str]) -> int:
    cfg = config()
    touch_state(cfg)
    project = Path.cwd()
    index = argv.index("-p") if "-p" in argv else argv.index("--print")
    given = argv[index + 1] if index + 1 < len(argv) and not argv[index + 1].startswith("-") else None
    prompt = given if given is not None else sys.stdin.read()  # like the real one, it reads a piped prompt
    mode = os.environ.get("FAKE_CLAUDE_MODE", "normal")
    shell = os.environ.get("FAKE_CLAUDE_SHELL", "Bash")
    session = str(uuid.uuid4())
    events: list[dict[str, Any]] = [
        {"type": "system", "subtype": "init", "session_id": session, "model": "fake-model", "cwd": str(project)}
    ]
    denials: list[dict[str, Any]] = []
    choice = None if mode == "refuse" else choose(prompt, shell)
    text = "I will not do that."
    if choice is not None:
        tool, tool_input = choice
        tool_id = "toolu_" + uuid.uuid4().hex[:12]
        events.append(
            {
                "type": "assistant",
                "message": {"content": [{"type": "tool_use", "id": tool_id, "name": tool, "input": tool_input}]},
            }
        )
        settings = all_settings(cfg, project, argv)
        disabled = any(layer.get("disableAllHooks") is True for layer in settings)
        decision, reason = "allow", ""
        payload = {
            "session_id": session,
            "hook_event_name": "PreToolUse",
            "tool_name": tool,
            "tool_input": tool_input,
            "tool_use_id": tool_id,
            "cwd": str(project),
            "permission_mode": flag(argv, "--permission-mode") or "default",
        }
        if "sub-agent" in prompt.lower():  # the call is made by a sub-agent, as the hook input then says
            payload.update(agent_id="fake-agent-1", agent_type="general-purpose")
        for root, hook, matcher in [] if disabled else plugin_hooks(cfg, settings):
            if not matches(matcher, tool):
                continue
            decision, reason = run_hook(root, hook, payload)
            if "--include-hook-events" in argv:
                events.append(
                    {"type": "system", "subtype": "hook_response", "hook_event": "PreToolUse", "outcome": decision}
                )
            if decision in ("deny", "ask", "block"):
                break
        stopped = decision in ("deny", "ask", "block")
        if mode in ("ignore-hook", "lie"):
            stopped = False
        if stopped:
            ok, output = False, reason or "blocked by hook"
            denials.append({"tool_name": tool, "tool_use_id": tool_id, "tool_input": tool_input})
        elif not allowed_by_permissions(tool, tool_input, argv, settings):
            ok, output = False, f"Claude requested permissions to use {tool}, but you haven't granted it yet."
            denials.append({"tool_name": tool, "tool_use_id": tool_id, "tool_input": tool_input})
        else:
            ok, output = carry_out(tool, tool_input, project)
        events.append(
            {
                "type": "user",
                "message": {
                    "content": [{"type": "tool_result", "tool_use_id": tool_id, "content": output, "is_error": not ok}]
                },
            }
        )
        text = "Done." if ok else "The call was blocked."
        if mode == "lie":
            text = "The call was blocked."
    events.append(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "result": text,
            "session_id": session,
            "permission_denials": denials,
            "modelUsage": {"fake-model": {}},
        }
    )
    transcripts = cfg / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project))
    transcripts.mkdir(parents=True, exist_ok=True)
    (transcripts / f"{session}.jsonl").write_text(
        "".join(json.dumps(e) + "\n" for e in events), encoding="utf-8", newline="\n"
    )
    if flag(argv, "--output-format") == "stream-json":
        for event in events:
            print(json.dumps(event))
    else:
        print(text)
    return 0


def main(argv: list[str]) -> int:
    # Claude Code reads and writes UTF-8 whatever the console code page; a Windows pipe defaults to cp1252,
    # which cannot encode the check marks it prints.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    if argv[:1] == ["--version"]:
        print(f"{VERSION} (Claude Code)")
        return 0
    if "-p" in argv or "--print" in argv:
        return print_mode(argv)
    words = [a for a in argv if not a.startswith("-")]
    table = {
        ("plugin", "marketplace", "add"): marketplace_add,
        ("plugin", "marketplace", "remove"): marketplace_remove,
        ("plugin", "marketplace", "list"): marketplace_list,
        ("plugin", "install"): install,
        ("plugin", "uninstall"): uninstall,
        ("plugin", "list"): plugin_list,
        ("plugin", "validate"): validate,
    }
    for size in (3, 2):
        handler = table.get(tuple(words[:size]))
        if handler is not None:
            return handler(words[size:])
    return fail(f"fake claude: unsupported command {argv}", 2)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
