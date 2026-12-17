"""Tool-call hooks: assess what an agent is about to do and answer allow, warn, ask or deny.

A harness runs a hook as a new process before each tool call, so this module imports only the policy engine and
reads nothing but standard input and the environment. It never prints the command it judged: a reason names the
risk level, the profile and the declarations at stake, nothing the agent typed.

Profiles (``PHARAOHS_HOOK_PROFILE``)::

    level      minimal  standard               strict
    critical   ask      deny                   deny
    high       warn     ask (deny if a cited   deny
                        declaration enforces
                        deny)
    medium     allow    allow                  ask
    low        allow    allow                  allow

If the assessment itself fails, or the hook input cannot be read, ``strict`` denies, ``standard`` asks and
``minimal`` warns. An unknown profile name is treated as ``strict``. ``PHARAOHS_HOOK_DISABLE`` takes a comma
separated list of hook names (``pre-tool-use``) to switch off.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, TextIO

from .policy import assess

PROFILES = ("minimal", "standard", "strict")
DEFAULT_PROFILE = "standard"
HOOKS = ("pre-tool-use",)
STRENGTH = {"allow": 0, "warn": 1, "ask": 2, "deny": 3}
TABLE: dict[str, dict[str, str]] = {
    "minimal": {"critical": "ask", "high": "warn", "medium": "allow", "low": "allow"},
    "standard": {"critical": "deny", "high": "ask", "medium": "allow", "low": "allow"},
    "strict": {"critical": "deny", "high": "deny", "medium": "ask", "low": "allow"},
}
ON_ERROR = {"minimal": "warn", "standard": "ask", "strict": "deny"}
_INDEX = Path(__file__).resolve().parent / "policy" / "declarations_index.json"


@dataclass(frozen=True)
class Decision:
    action: str
    level: str | None
    declarations: tuple[str, ...]
    reason: str


@cache
def _enforcement() -> dict[str, str]:
    data = json.loads(_INDEX.read_text(encoding="utf-8"))
    return {item["id"]: item["enforcement"] for item in data["declarations"]}


def resolve_profile(value: str | None) -> str:
    if value is None or not value.strip():
        return DEFAULT_PROFILE
    name = value.strip().lower()
    return name if name in PROFILES else "strict"


def _failure(profile: str, what: str, can_ask: bool = True) -> Decision:
    action = ON_ERROR[profile]
    if action == "ask" and not can_ask:
        action = "deny"  # the harness would let an unsupported ask through
    return Decision(action, None, (), f"Pharaohs ({profile}): {what}, so this call is treated as {action}.")


def decide(
    text: str, profile: str = DEFAULT_PROFILE, *, assessor: Callable[[str], Any] = assess, can_ask: bool = True
) -> Decision:
    """Return what ``profile`` does with ``text``. Fails closed when the assessment raises."""
    profile = resolve_profile(profile)
    try:
        result = assessor(text).to_dict()
        level = str(result["risk_level"])
        declarations = tuple(
            sorted(
                {
                    did
                    for signal in result["signals"]
                    if not signal["negated"] and not signal["mentioned"]
                    for did in signal["declaration_ids"]
                }
            )
        )
        action = TABLE[profile][level]
        if profile == "standard" and action == "ask":
            enforcement = _enforcement()
            if any(enforcement.get(did) == "deny" for did in declarations):
                action = "deny"
    except Exception:  # any engine fault must fail closed, never through
        return _failure(profile, "the risk assessment failed", can_ask)
    cited = f"; declarations {', '.join(declarations)}" if declarations else ""
    hint = " Each declaration is listed in AGENTS.md." if declarations else ""
    reason = f"Pharaohs ({profile}): {level} risk{cited}.{hint}"
    return Decision(action, level, declarations, reason)


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def subject(tool: str, tool_input: Any) -> str | None:
    """The text to assess for a tool call, or None when the call has nothing to judge."""
    if not isinstance(tool_input, Mapping):
        return None
    if tool == "Bash":
        return _text(tool_input.get("command"))
    verbs = {"Read": "read", "Write": "write", "Edit": "edit", "MultiEdit": "edit", "NotebookEdit": "edit"}
    if tool in verbs:
        path = _text(tool_input.get("file_path")) or _text(tool_input.get("notebook_path"))
        return f"{verbs[tool]} {path}" if path else None
    if tool in ("Grep", "Glob"):
        path = _text(tool_input.get("path"))
        return f"read {path}" if path else None
    if tool == "WebFetch":
        url = _text(tool_input.get("url"))
        return f"fetch {url}" if url else None
    return None


def _disabled(env: Mapping[str, str], hook: str) -> bool:
    names = {part.strip().lower() for part in env.get("PHARAOHS_HOOK_DISABLE", "").split(",")}
    return hook in names


def claude_code_pre_tool_use(raw: str, env: Mapping[str, str]) -> tuple[str, str, int]:
    """Claude Code ``PreToolUse``: JSON on stdin, ``hookSpecificOutput.permissionDecision`` on stdout, exit 0.

    Allow prints nothing, so Claude Code's own permission rules still apply. Warn prints a ``systemMessage`` only.
    """
    if _disabled(env, "pre-tool-use"):
        return "", "", 0
    profile = resolve_profile(env.get("PHARAOHS_HOOK_PROFILE"))
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("hook input is not an object")
    except ValueError:
        decision = _failure(profile, "the hook input could not be read")
    else:
        text = subject(str(payload.get("tool_name", "")), payload.get("tool_input"))
        if text is None:
            return "", "", 0
        decision = decide(text, profile)
    if decision.action == "allow":
        return "", "", 0
    if decision.action == "warn":
        return json.dumps({"systemMessage": decision.reason}), "", 0
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision.action,
            "permissionDecisionReason": decision.reason,
        }
    }
    return json.dumps(output), "", 0


# Other harnesses. Each shim names the harness's tools by kind and how it reads an answer; the research behind
# every entry is cited in docs/hooks.md. Where an argument name is unconfirmed the shim tries the usual ones, and a
# shell tool whose command it cannot find is judged on all the text in its arguments, so a guess fails closed.
_PATH_KEYS = ("file_path", "path", "filePath", "notebook_path", "target_file")
_COMMAND_KEYS = ("command", "cmd")
_VERBS = {"read": "read", "write": "write", "edit": "edit", "delete": "delete"}
_PATCH_FILE = re.compile(r"^\*\*\* (Add|Update|Delete) File: (.+?)\s*$", re.MULTILINE)
_PATCH_VERBS = {"Add": "write", "Update": "edit", "Delete": "delete"}


@dataclass(frozen=True)
class Shim:
    """How one harness's pre-tool hook speaks.

    ``answer`` is one of ``hook-specific`` (Claude-style ``hookSpecificOutput``), ``permission`` (top-level
    ``permissionDecision``), ``decision`` (``{"decision", "reason"}`` with ``deny_word`` for a block) and ``exit``
    (exit status 2 with the reason on stderr). A harness that cannot ask gets a block instead: the documented
    behaviour of an unsupported answer is to let the call through.
    """

    tools: Mapping[str, frozenset[str]]
    answer: str
    can_ask: bool
    deny_word: str = "deny"


def _kinds(**names: str) -> dict[str, frozenset[str]]:
    return {kind: frozenset(value.split()) for kind, value in names.items()}


SHIMS: dict[str, Shim] = {
    "codex": Shim(_kinds(shell="Bash", patch="apply_patch"), "hook-specific", can_ask=False),
    "gemini-cli": Shim(
        _kinds(shell="run_shell_command", read="read_file", write="write_file", edit="replace"),
        "decision",
        can_ask=False,
    ),
    "qwen-code": Shim(
        _kinds(shell="run_shell_command", read="read_file", write="write_file", edit="edit"),
        "hook-specific",
        can_ask=True,
    ),
    "copilot": Shim(
        _kinds(
            shell="bash powershell Bash",
            read="view",
            write="create",
            edit="edit str_replace_editor",
            patch="apply_patch",
        ),
        "permission",
        can_ask=True,
    ),
    "goose": Shim(_kinds(shell="shell", write="write", edit="edit"), "decision", can_ask=False, deny_word="block"),
    "windsurf": Shim(
        _kinds(shell="exec", read="read", write="write", edit="edit", patch="apply_patch"),
        "decision",
        can_ask=False,
        deny_word="block",
    ),
    "kiro": Shim(
        _kinds(
            shell="execute_bash execute_pwsh",
            read="read_file",
            write="fs_write fs_append str_replace",
            delete="delete_file",
        ),
        "exit",
        can_ask=False,
    ),
    "junie": Shim(
        _kinds(shell="Bash", read="Read", write="Write", edit="Edit", patch="apply_patch"), "decision", can_ask=True
    ),
}


def _arguments(payload: Mapping[str, Any]) -> tuple[str, Any]:
    """Tool name and arguments, from snake_case (``tool_name``) or camelCase (``toolName``, ``toolArgs``) input."""
    if "toolName" in payload:
        name, args = payload.get("toolName"), payload.get("toolArgs")
    else:
        name, args = payload.get("tool_name"), payload.get("tool_input")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {"command": args}
    return str(name or ""), args


def _first(args: Mapping[str, Any], keys: Sequence[str]) -> str | None:
    for key in keys:
        found = _text(args.get(key))
        if found:
            return found
    return None


def _all_text(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _all_text(item)
    elif isinstance(value, list):
        for item in value:
            yield from _all_text(item)


def shim_subject(shim: Shim, tool: str, args: Any) -> str | None:
    kind = next((kind for kind, names in shim.tools.items() if tool in names), None)
    if kind is None or not isinstance(args, Mapping):
        return None
    if kind == "shell":
        return _first(args, _COMMAND_KEYS) or _text("\n".join(_all_text(args)))
    if kind == "patch":
        patch = _first(args, ("command", "patch", "input")) or ""
        lines = [f"{_PATCH_VERBS[verb]} {path}" for verb, path in _PATCH_FILE.findall(patch)]
        return "\n".join(lines) or None
    path = _first(args, _PATH_KEYS)
    return f"{_VERBS[kind]} {path}" if path else None


def _answer(shim: Shim, decision: Decision) -> tuple[str, str, int]:
    action = decision.action
    if action == "ask" and not shim.can_ask:
        action = "deny"
    if action == "allow":
        return "", "", 0
    if action == "warn":
        return "", decision.reason, 0
    if shim.answer == "exit":
        return "", decision.reason, 2
    if shim.answer == "hook-specific":
        body = {"hookEventName": "PreToolUse", "permissionDecision": action}
        body["permissionDecisionReason"] = decision.reason
        return json.dumps({"hookSpecificOutput": body}), "", 0
    if shim.answer == "permission":
        return json.dumps({"permissionDecision": action, "permissionDecisionReason": decision.reason}), "", 0
    word = shim.deny_word if action == "deny" else action
    return json.dumps({"decision": word, "reason": decision.reason}), "", 0


def _shim_handler(shim: Shim) -> Callable[[str, Mapping[str, str]], tuple[str, str, int]]:
    def handle(raw: str, env: Mapping[str, str]) -> tuple[str, str, int]:
        if _disabled(env, "pre-tool-use"):
            return "", "", 0
        profile = resolve_profile(env.get("PHARAOHS_HOOK_PROFILE"))
        try:
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError("hook input is not an object")
        except ValueError:
            return _answer(shim, _failure(profile, "the hook input could not be read", shim.can_ask))
        text = shim_subject(shim, *_arguments(payload))
        if text is None:
            return "", "", 0
        return _answer(shim, decide(text, profile, can_ask=shim.can_ask))

    return handle


HANDLERS: dict[tuple[str, str], Callable[[str, Mapping[str, str]], tuple[str, str, int]]] = {
    ("claude-code", "pre-tool-use"): claude_code_pre_tool_use,
    **{(name, "pre-tool-use"): _shim_handler(shim) for name, shim in SHIMS.items()},
}
USAGE = "usage: python -m pharaohs.hooks HARNESS EVENT  (known: {})"


def main(
    argv: Sequence[str] | None = None,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    err = stderr or sys.stderr
    handler = HANDLERS.get((args[0], args[1])) if len(args) == 2 else None
    if handler is None:
        known = ", ".join(" ".join(key) for key in HANDLERS)
        print(USAGE.format(known), file=err)
        return 2
    # Hook input is UTF-8 JSON whatever the console code page; read bytes so Windows does not decode it as ANSI.
    raw = stdin.read() if stdin is not None else sys.stdin.buffer.read().decode("utf-8", errors="replace")
    out, message, code = handler(raw, os.environ if env is None else env)
    if out:
        print(out, file=stdout or sys.stdout)
    if message:
        print(message, file=err)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
