"""Hook registrations for harnesses other than Claude Code (whose hooks ship in its plugin).

Each entry says where the harness reads a pre-tool hook and what to put there. ``scope`` decides what Pharaohs may
do with it:

* ``file``: a file the harness reads only for hooks, so ``install --hooks`` may create it when it is absent. An
  existing file is left alone and reported, never edited.
* ``merge``: the harness reads hooks from its general settings file. Pharaohs never edits another tool's settings;
  ``hook-config`` prints the block for you to merge.
* ``user``: the harness ignores project hooks, so the block belongs in your user configuration, by hand.

Every command is ``<python> -m pharaohs.hooks <agent> pre-tool-use`` (the hook module alone, not the CLI), so the
``pharaohs`` package must be importable by that interpreter. The default is the interpreter running Pharaohs
(``sys.executable``). Where the harness offers a fail-closed switch (Qwen Code
``onFailure``, goose ``on_failure``, Junie ``blockOnError``) it is set, so a hook that cannot
start blocks the call instead of letting it through. Sources for each format are listed in docs/hooks.md.
"""

from __future__ import annotations

import os
import shlex
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .. import _resources

DEFAULT_PYTHON = sys.executable
WINDOWS = os.name == "nt"
TIMEOUT = 30  # seconds; Gemini CLI takes milliseconds


@dataclass(frozen=True)
class HookConfig:
    path: str  # POSIX path, relative to the project ("file", "merge") or to the user's config directory ("user")
    data: dict[str, Any]
    scope: str


def _command(agent: str, python: str) -> str:
    return f"{python} -m pharaohs.hooks {agent} pre-tool-use"


def _quote(python: str) -> str:
    """The interpreter as a shell reads it. The executable lives under the user's profile, which may hold a space."""
    if WINDOWS:  # cmd and sh both read double quotes; a Windows path cannot contain one
        return f'"{python}"' if any(ch in python for ch in " &()^;,=") else python
    return shlex.quote(python)


def _nested(event: str, matcher: str, command: str, **extra: Any) -> dict[str, Any]:
    """The ``{event: [{matcher, hooks: [{type, command, timeout}]}]}`` shape most harnesses share."""
    return {event: [{"matcher": matcher, "hooks": [{"type": "command", "command": command, **extra}]}]}


def _codex(cmd: str) -> list[HookConfig]:
    python, _, args = cmd.rpartition(" -m ")
    windows = f"& '{python.replace(chr(39), chr(39) * 2)}' -m {args}" if not python.isidentifier() else cmd
    data = {
        "hooks": _nested(
            "PreToolUse",
            "^(Bash|apply_patch)$",
            f"{shlex.quote(python)} -m {args}",
            timeout=TIMEOUT,
            commandWindows=windows,
        )
    }
    return [HookConfig(".codex/hooks.json", data, "file")]


def _gemini(cmd: str) -> list[HookConfig]:
    matcher = "^(run_shell_command|read_file|write_file|replace)$"
    hooks = _nested("BeforeTool", matcher, cmd, name="pharaohs", timeout=TIMEOUT * 1000)
    return [HookConfig(".gemini/settings.json", {"hooks": hooks}, "merge")]


def _qwen(cmd: str) -> list[HookConfig]:
    matcher = "^(run_shell_command|read_file|write_file|edit)$"
    hooks = _nested("PreToolUse", matcher, cmd, timeout=TIMEOUT, onFailure="block")
    return [HookConfig(".qwen/settings.json", {"hooks": hooks}, "merge")]


def _copilot(python: str) -> list[HookConfig]:
    powershell_python = "'" + python.replace("'", "''") + "'"
    entry = {
        "type": "command",
        "matcher": "bash|powershell|Bash|view|create|edit|str_replace_editor|apply_patch",
        "bash": f"{shlex.quote(python)} -m pharaohs.hooks copilot pre-tool-use",
        "powershell": f"& {powershell_python} -m pharaohs.hooks copilot pre-tool-use",
        "timeoutSec": TIMEOUT,
    }
    return [HookConfig(".github/hooks/pharaohs.json", {"version": 1, "hooks": {"preToolUse": [entry]}}, "file")]


def _goose(cmd: str) -> list[HookConfig]:
    hooks = _nested("PreToolUse", "^(shell|write|edit)$", cmd, timeout=TIMEOUT, on_failure="block")
    return [
        HookConfig(".agents/plugins/pharaohs/plugin.json", {"name": "pharaohs"}, "file"),
        HookConfig(".agents/plugins/pharaohs/hooks/hooks.json", {"hooks": hooks}, "file"),
    ]


def _windsurf(cmd: str) -> list[HookConfig]:
    data = _nested("PreToolUse", "^(exec|read|write|edit|apply_patch)$", cmd, timeout=TIMEOUT)
    return [HookConfig(".devin/hooks.v1.json", data, "file")]


def _kiro(cmd: str) -> list[HookConfig]:
    hook = {
        "name": "pharaohs-pre-tool-use",
        "trigger": "PreToolUse",
        "matcher": "^(execute_bash|execute_pwsh|read_file|fs_write|fs_append|str_replace|delete_file)$",
        "action": {"type": "command", "command": cmd},
        "timeout": TIMEOUT,
    }
    return [HookConfig(".kiro/hooks/pharaohs.json", {"version": "v1", "hooks": [hook]}, "file")]


def _junie(cmd: str) -> list[HookConfig]:
    hooks = _nested("PreToolUse", "^(Bash|Read|Write|Edit|apply_patch)$", cmd, timeout=TIMEOUT, blockOnError=True)
    return [HookConfig("config.json", {"hooks": hooks}, "user")]


CONFIGS: dict[str, Callable[[str], list[HookConfig]]] = {
    "codex": _codex,
    "gemini-cli": _gemini,
    "qwen-code": _qwen,
    "copilot": _copilot,
    "goose": _goose,
    "windsurf": _windsurf,
    "kiro": _kiro,
    "junie": _junie,
}


def configs(agent: str, python: str = DEFAULT_PYTHON) -> list[HookConfig]:
    """The hook registrations for ``agent``. Raises KeyError for a harness without a shim."""
    if python == DEFAULT_PYTHON:
        _resources.require_importable("a hook command")
    if agent == "copilot":
        return _copilot(python)  # quotes the path for bash and for PowerShell itself
    # Codex gets the bare path: it writes a POSIX and a PowerShell form and quotes each itself.
    return CONFIGS[agent](_command(agent, python if agent == "codex" else _quote(python)))
