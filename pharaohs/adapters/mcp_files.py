"""MCP server registrations for harnesses other than Claude Code (whose plugin carries its own ``.mcp.json``).

Scopes as in :mod:`.hook_files`: ``file`` (a file the harness reads for MCP servers alone, which ``install --mcp``
may create when absent), ``merge`` (a general settings file, printed by ``mcp-config`` for you to merge) and
``user`` (only from your user configuration), or ``append`` (an opt-in addition to project TOML). Every server is
``<python> -m pharaohs mcp``, run in the project, so the ``pharaohs`` package must be importable by that interpreter.
The default is the interpreter running Pharaohs (``sys.executable``). Sources for each format are recorded in
``hieroglyphics/rosetta/capabilities.json`` and docs/hooks.md.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .. import _resources

DEFAULT_PYTHON = sys.executable
ARGS = ["-m", "pharaohs", "mcp"]


@dataclass(frozen=True)
class McpConfig:
    path: str  # POSIX path, relative to the project ("file", "merge") or to the user's config directory ("user")
    text: str
    scope: str


def _json(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2) + "\n"


def _servers(key: str, python: str, **extra: Any) -> str:
    return _json({key: {"pharaohs": {"command": python, "args": ARGS, **extra}}})


def _toml(python: str) -> str:
    args = ", ".join(json.dumps(arg) for arg in ARGS)
    return f"[mcp_servers.pharaohs]\ncommand = {json.dumps(python, ensure_ascii=False)}\nargs = [{args}]\n"


def _goose(python: str) -> str:
    args = ", ".join(json.dumps(arg) for arg in ARGS)
    return (
        "extensions:\n  pharaohs:\n    type: stdio\n    name: pharaohs\n    enabled: true\n"
        f"    cmd: {json.dumps(python)}\n    args: [{args}]\n    envs: {{}}\n    timeout: 300\n"
    )


def _continue(python: str) -> str:
    args = "".join(f"      - {json.dumps(arg)}\n" for arg in ARGS)
    return (
        "name: Pharaohs\nversion: 0.0.1\nschema: v1\nmcpServers:\n  - name: pharaohs\n    type: stdio\n"
        f"    command: {json.dumps(python)}\n    args:\n{args}"
    )


def _one(path: str, scope: str, render: Callable[[str], str]) -> Callable[[str], list[McpConfig]]:
    return lambda python: [McpConfig(path, render(python), scope)]


CONFIGS: dict[str, Callable[[str], list[McpConfig]]] = {
    "codex": _one(".codex/config.toml", "append", _toml),
    "gemini-cli": _one(".gemini/settings.json", "merge", lambda py: _servers("mcpServers", py)),
    "qwen-code": _one(".qwen/settings.json", "merge", lambda py: _servers("mcpServers", py)),
    "copilot": _one(".github/mcp.json", "merge", lambda py: _servers("mcpServers", py, type="local", tools=["*"])),
    "goose": _one("config.yaml", "user", _goose),
    "windsurf": _one(".devin/mcp_config.json", "file", lambda py: _servers("mcpServers", py, env={})),
    "kiro": _one(".kiro/settings/mcp.json", "file", lambda py: _servers("mcpServers", py, env={}, disabled=False)),
    "junie": _one(".junie/mcp/mcp.json", "file", lambda py: _servers("mcpServers", py)),
    "amp": _one(".amp/settings.json", "merge", lambda py: _servers("amp.mcpServers", py)),
    "warp": _one(".warp/.mcp.json", "file", lambda py: _servers("mcpServers", py)),
    "opencode": _one(
        "opencode.json",
        "merge",
        lambda py: _json({"mcp": {"servers": {"pharaohs": {"type": "local", "command": [py, *ARGS]}}}}),
    ),
    "zed": _one(".zed/settings.json", "merge", lambda py: _servers("context_servers", py, env={})),
    "continue": _one(".continue/mcpServers/pharaohs.yaml", "file", _continue),
    "roo-code": _one(".roo/mcp.json", "file", lambda py: _servers("mcpServers", py, disabled=False, alwaysAllow=[])),
    "kilo-code": _one(
        ".kilo/kilo.jsonc",
        "merge",
        lambda py: _json({"mcp": {"pharaohs": {"type": "local", "command": [py, *ARGS], "enabled": True}}}),
    ),
    "cline": _one(
        "cline_mcp_settings.json", "user", lambda py: _servers("mcpServers", py, disabled=False, autoApprove=[])
    ),
}


def configs(agent: str, python: str = DEFAULT_PYTHON) -> list[McpConfig]:
    """The MCP registrations for ``agent``. Raises KeyError for a harness without one."""
    if python == DEFAULT_PYTHON:
        _resources.require_importable("an MCP server command")
    return CONFIGS[agent](python)
