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
``minimal`` warns. The same holds when a tool the hook judges arrives with arguments it cannot read (a shell
tool with no command, a file tool with no path, a patch with no file headers) and when the text to judge is longer
than ``MAX_TEXT``. A harness that cannot ask gets a deny in place of an ask. Windows paths (``C:\\x\\.env``) are
judged as their POSIX form. An unknown profile name is treated as ``strict``. ``PHARAOHS_HOOK_DISABLE`` takes a comma
separated list of hook names (``pre-tool-use``) to switch off.

``PHARAOHS_CLAUDE_HOOK_AUDIT`` names a file to which the Claude Code hook appends one JSON line per decision, for
verification runs. It is off unless set. A row holds the tool name, the decision, the risk level, the declarations,
the profile, a SHA-256 of the arguments and a copy of them with every secret the scanner finds replaced; the
arguments are left out of the row when anything credential-like is still found in it. Auditing never changes a
decision, and a failure to write the row is ignored.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from importlib.resources import files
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
MAX_TEXT = 256 * 1024  # characters; assessing more could outlast the harness's hook timeout, which fails open
_INDEX = files("pharaohs.policy") / "declarations_index.json"  # importlib.resources: zipapp-safe


class Unreadable(ValueError):
    """A tool the hook judges, called with arguments it cannot read. The call fails closed."""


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
    if len(text) > MAX_TEXT:
        return _failure(profile, "the call is too large to assess", can_ask)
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


_DRIVE = re.compile(r"^[A-Za-z]:(?=/)")
_DRIVE_PATH = re.compile(r"(?<![\w/\\])[A-Za-z]:[\\/][^\s\"'|;&<>()]*")


def _posix(path: str) -> str:
    """``C:\\proj\\.env`` -> ``/proj/.env``: the policy engine reads POSIX paths."""
    return _DRIVE.sub("", path.replace("\\", "/"))


def _all_text(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _all_text(item)
    elif isinstance(value, list):
        for item in value:
            yield from _all_text(item)


def _shell(args: Any, keys: Sequence[str]) -> str:
    """The command of a shell call, from a named argument or, failing that, every string in the arguments."""
    text: str | None = None
    if isinstance(args, Mapping):
        for key in keys:
            value = args.get(key)
            if isinstance(value, list) and value and all(isinstance(part, str) for part in value):
                value = " ".join(value)
            text = _text(value)
            if text:
                break
    text = text or _text("\n".join(_all_text(args)))
    if text is None:
        raise Unreadable("the command could not be read")
    return _DRIVE_PATH.sub(lambda match: _posix(match.group(0)), text)


def _files(verb: str, args: Any, keys: Sequence[str]) -> str:
    """One ``verb path`` line per path named anywhere in the arguments (``{"operations": [{"path": ...}]}``)."""
    found: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, Mapping):
            for key in keys:
                path = _text(value.get(key))
                if path and _posix(path) not in found:
                    found.append(_posix(path))
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(args)
    if not found:
        raise Unreadable("the file path could not be read")
    return "\n".join(f"{verb} {path}" for path in found)


# On Windows the PowerShell tool is Claude Code's primary shell; its commands are judged like Bash commands.
_CLAUDE_SHELLS = ("Bash", "PowerShell")
_CLAUDE_FILES = {"Read": "read", "Write": "write", "Edit": "edit", "MultiEdit": "edit", "NotebookEdit": "edit"}


def subject(tool: str, tool_input: Any) -> str | None:
    """The text to assess for a Claude Code tool call, or None when the call has nothing to judge.

    Raises ``Unreadable`` when a tool the hook judges arrives without the argument it needs.
    """
    if tool in _CLAUDE_SHELLS:
        return _shell(tool_input, ("command",))
    if tool in _CLAUDE_FILES:
        return _files(_CLAUDE_FILES[tool], tool_input, ("file_path", "notebook_path"))
    if not isinstance(tool_input, Mapping):
        return None
    if tool in ("Grep", "Glob"):
        path = _text(tool_input.get("path"))
        return f"read {_posix(path)}" if path else None
    if tool == "WebFetch":
        url = _text(tool_input.get("url"))
        return f"fetch {url}" if url else None
    return None


def _disabled(env: Mapping[str, str], hook: str) -> bool:
    names = {part.strip().lower() for part in env.get("PHARAOHS_HOOK_DISABLE", "").split(",")}
    return hook in names


Answer = Callable[[Decision], tuple[str, str, int]]
Audit = Callable[[Mapping[str, Any], Decision], None]


def _run(
    raw: str,
    env: Mapping[str, str],
    read: Callable[[dict[str, Any]], str | None],
    answer: Answer,
    can_ask: bool,
    *,
    audit: Audit | None = None,
    default_decision: Decision | None = None,
) -> tuple[str, str, int]:
    """Read the hook input, judge it and answer. Anything that cannot be read fails closed by profile."""
    if _disabled(env, "pre-tool-use"):
        return "", "", 0
    profile = resolve_profile(env.get("PHARAOHS_HOOK_PROFILE"))
    payload: dict[str, Any] = {}
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("hook input is not an object")
        text = read(payload)
    except Unreadable as error:
        decision = _failure(profile, str(error), can_ask)
    except Exception:  # malformed or too deeply nested input must fail closed, never through
        decision = _failure(profile, "the hook input could not be read", can_ask)
    else:
        if text is None:
            if default_decision is None:
                return "", "", 0
            decision = default_decision
        else:
            decision = decide(text, profile, can_ask=can_ask)
    if audit is not None:
        try:
            audit(payload, decision)
        except (OSError, TypeError, ValueError):
            decision = _failure(profile, "the audit log could not be written", can_ask)
    return answer(decision)


def _claude_answer(decision: Decision) -> tuple[str, str, int]:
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


CLAUDE_AUDIT = "PHARAOHS_CLAUDE_HOOK_AUDIT"


def _audit_claude(location: str, payload: Mapping[str, Any], decision: Decision, profile: str) -> None:
    """Append one row describing ``decision``. Best effort: an audit must never change what the hook answers."""
    try:
        from .scan import redact_text, scan_text

        tool_input = payload.get("tool_input")
        canonical = json.dumps(tool_input, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        redacted, _findings = redact_text(canonical)
        row: dict[str, Any] = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "event": payload.get("hook_event_name") if isinstance(payload.get("hook_event_name"), str) else None,
            "tool": payload.get("tool_name") if isinstance(payload.get("tool_name"), str) else None,
            "decision": decision.action,
            "level": decision.level,
            "declarations": list(decision.declarations),
            "profile": profile,
            "arguments_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            "arguments_redacted": redacted,
        }
        for key in ("session_id", "agent_id", "agent_type", "permission_mode"):
            if isinstance(payload.get(key), str):
                row[key] = payload[key]
        row["plugin_root"] = str(Path(__file__).resolve().parents[2])
        text = json.dumps(row, ensure_ascii=False)
        if scan_text(text, "Claude Code hook audit"):
            row["arguments_redacted"] = "[withheld: credential-like text]"
            text = json.dumps(row, ensure_ascii=False)
        with Path(location).open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(text + "\n")
    except Exception:  # the audit is evidence only; the decision stands whatever happens here
        pass


def claude_code_pre_tool_use(raw: str, env: Mapping[str, str]) -> tuple[str, str, int]:
    """Claude Code ``PreToolUse``: JSON on stdin, ``hookSpecificOutput.permissionDecision`` on stdout, exit 0.

    Allow prints nothing, so Claude Code's own permission rules still apply. Warn prints a ``systemMessage`` only.
    """
    location = env.get(CLAUDE_AUDIT)
    payload: dict[str, Any] = {}
    nothing = Decision("allow", None, (), "nothing to judge")
    state = {"judged": False}

    def read(data: dict[str, Any]) -> str | None:
        payload.update(data)
        text = subject(str(data.get("tool_name", "")), data.get("tool_input"))
        state["judged"] = text is not None
        return text

    def answer(decision: Decision) -> tuple[str, str, int]:
        state["judged"] = True
        if location:
            _audit_claude(location, payload, decision, resolve_profile(env.get("PHARAOHS_HOOK_PROFILE")))
        return _claude_answer(decision)

    out = _run(raw, env, read, answer, True)
    if location and payload and not state["judged"] and not _disabled(env, "pre-tool-use"):
        _audit_claude(location, payload, nothing, resolve_profile(env.get("PHARAOHS_HOOK_PROFILE")))
    return out


# Other harnesses. Each shim names the harness's tools by kind and how it reads an answer; the research behind
# every entry is cited in docs/hooks.md. Where an argument name is unconfirmed the shim tries the usual ones. A shell
# tool whose command it cannot find is judged on all the text in its arguments, and a file or patch tool with no path
# it can find fails closed, so a wrong guess never lets a call through.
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


def shim_subject(shim: Shim, tool: str, args: Any) -> str | None:
    kind = next((kind for kind, names in shim.tools.items() if tool in names), None)
    if kind is None:
        return None
    if kind == "shell":
        return _shell(args, _COMMAND_KEYS)
    if kind == "patch":
        patch = _first(args, ("command", "patch", "input")) if isinstance(args, Mapping) else None
        patch = patch or "\n".join(_all_text(args))
        lines = [f"{_PATCH_VERBS[verb]} {_posix(path)}" for verb, path in _PATCH_FILE.findall(patch)]
        if not lines:
            raise Unreadable("the patch could not be read")
        return "\n".join(lines)
    return _files(_VERBS[kind], args, _PATH_KEYS)


def _answer(shim: Shim, decision: Decision) -> tuple[str, str, int]:
    action = decision.action
    if action == "ask" and not shim.can_ask:
        action = "deny"
    if shim.answer == "permission":
        permission = "allow" if action == "warn" else action
        body: dict[str, str] = {"permissionDecision": permission}
        if action in ("ask", "deny", "warn"):
            body["permissionDecisionReason"] = decision.reason
        return json.dumps(body, ensure_ascii=False), "", 0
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
    word = shim.deny_word if action == "deny" else action
    return json.dumps({"decision": word, "reason": decision.reason}), "", 0


def _copilot_audit(payload: Mapping[str, Any], decision: Decision, env: Mapping[str, str]) -> None:
    destination = env.get("PHARAOHS_HOOK_AUDIT_FILE")
    if not destination:
        return
    tool, _ = _arguments(payload)
    redacted = json.dumps("[REDACTED]", ensure_ascii=False)
    event = {
        "timestamp": datetime.now(UTC).isoformat(),
        "event": payload.get("hook_event_name") or "preToolUse",
        "tool": tool or None,
        "decision": "allow" if decision.action == "warn" else decision.action,
        "declaration_ids": list(decision.declarations),
        "arguments_sha256": hashlib.sha256(redacted.encode("utf-8")).hexdigest(),
        "arguments_redacted": redacted,
    }
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n")


def _shim_handler(shim: Shim) -> Callable[[str, Mapping[str, str]], tuple[str, str, int]]:
    def handle(raw: str, env: Mapping[str, str]) -> tuple[str, str, int]:
        if shim.answer == "permission":
            return _run(
                raw,
                env,
                lambda p: shim_subject(shim, *_arguments(p)),
                lambda decision: _answer(shim, decision),
                shim.can_ask,
                audit=lambda payload, decision: _copilot_audit(payload, decision, env),
                default_decision=Decision("allow", None, (), "Pharaohs: this tool is not assessed."),
            )
        return _run(raw, env, lambda p: shim_subject(shim, *_arguments(p)), lambda d: _answer(shim, d), shim.can_ask)

    return handle


def codex_pre_tool_use(raw: str, env: Mapping[str, str]) -> tuple[str, str, int]:
    """Read Codex's canonical tool event and optionally record a scanned verification event."""
    shim = SHIMS["codex"]
    event: dict[str, Any] = {}

    def read(payload: dict[str, Any]) -> str | None:
        event.update(payload)
        tool, args = _arguments(payload)
        if not tool or payload.get("hook_event_name") != "PreToolUse":
            raise Unreadable("the Codex tool event could not be read")
        if tool in shim.tools["shell"]:
            command = _text(args.get("command")) if isinstance(args, Mapping) else None
            if command is None:
                raise Unreadable("the Codex command could not be read")
        return shim_subject(shim, tool, args)

    def answer(decision: Decision) -> tuple[str, str, int]:
        if decision.action == "ask":
            decision = Decision("deny", decision.level, decision.declarations, decision.reason)
        if location := env.get("PHARAOHS_CODEX_HOOK_AUDIT"):
            from .scan import scan_text

            row = json.dumps(
                {
                    "event": event,
                    "action": decision.action,
                    "declarations": decision.declarations,
                    "reason": decision.reason,
                },
                ensure_ascii=False,
            )
            if scan_text(row, "Codex verification audit"):
                return _answer(shim, Decision("deny", None, (), "Pharaohs: credential-like hook input blocked."))
            try:
                with Path(location).open("a", encoding="utf-8", newline="\n") as stream:
                    stream.write(row + "\n")
            except OSError:
                return _answer(shim, Decision("deny", None, (), "Pharaohs: verification audit could not be written."))
        if decision.action == "warn":
            return json.dumps({"systemMessage": decision.reason}), "", 0
        return _answer(shim, decision)

    return _run(raw, env, read, answer, shim.can_ask)


HANDLERS: dict[tuple[str, str], Callable[[str, Mapping[str, str]], tuple[str, str, int]]] = {
    ("claude-code", "pre-tool-use"): claude_code_pre_tool_use,
    ("codex", "pre-tool-use"): codex_pre_tool_use,
    **{(name, "pre-tool-use"): _shim_handler(shim) for name, shim in SHIMS.items() if name != "codex"},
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
    try:
        raw = stdin.read() if stdin is not None else sys.stdin.buffer.read().decode("utf-8", errors="replace")
        out, message, code = handler(raw, os.environ if env is None else env)
    except Exception:  # keep unexpected faults fail-safe; Copilot requires a JSON decision on stdout
        if len(args) == 2 and args[0] == "copilot":
            environment = os.environ if env is None else env
            decision = _failure(resolve_profile(environment.get("PHARAOHS_HOOK_PROFILE")), "the hook failed")
            try:
                _copilot_audit({}, decision, environment)
            except (OSError, TypeError, ValueError):
                decision = _failure(
                    resolve_profile(environment.get("PHARAOHS_HOOK_PROFILE")), "the audit log could not be written"
                )
            out, message, code = _answer(SHIMS["copilot"], decision)
        else:
            out, message, code = "", "Pharaohs: the hook failed, so this call is blocked.", 2
    if out:
        print(out, file=stdout or sys.stdout)
    if message:
        print(message, file=err)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
