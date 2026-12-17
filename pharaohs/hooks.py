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
import sys
from collections.abc import Callable, Mapping, Sequence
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


def _failure(profile: str, what: str) -> Decision:
    action = ON_ERROR[profile]
    return Decision(action, None, (), f"Pharaohs ({profile}): {what}, so this call is treated as {action}.")


def decide(text: str, profile: str = DEFAULT_PROFILE, *, assessor: Callable[[str], Any] = assess) -> Decision:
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
        return _failure(profile, "the risk assessment failed")
    cited = f"; declarations {', '.join(declarations)}" if declarations else ""
    hint = f" Run `pharaohs explain {declarations[0]}` for the rule." if declarations else ""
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


HANDLERS: dict[tuple[str, str], Callable[[str, Mapping[str, str]], tuple[str, str, int]]] = {
    ("claude-code", "pre-tool-use"): claude_code_pre_tool_use,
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
