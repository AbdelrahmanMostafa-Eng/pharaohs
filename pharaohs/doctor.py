"""Survey a project for agent harnesses, Pharaohs installs, duplicated skills and overlapping hooks.

Read-only: nothing is written or fixed. A duplicate is a skill present in two directories that one harness reads
(Copilot reads ``.github/skills``, ``.agents/skills`` and ``.claude/skills``), so that harness loads it twice; the
same skill in ``.claude/skills`` and ``.agents/skills`` is fine for Claude Code plus Codex. An overlap is more than
one Pharaohs hook registered for the same harness, which judges every tool call twice.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from pathlib import Path, PurePosixPath
from typing import Any

from .adapters import RECORDS, Adapter, registry

# Skills directories each harness reads, from the official documentation summarized in
# docs/plans/pharaohs-v1-research.md section 3. A harness not listed reads only its capabilities skills_dir.
SKILLS_READ: dict[str, tuple[str, ...]] = {
    "gemini-cli": (".gemini/skills", ".agents/skills"),
    "qwen-code": (".qwen/skills", ".agents/skills"),
    "goose": (".agents/skills", ".goose/skills"),
    "copilot": (".github/skills", ".agents/skills", ".claude/skills"),
    "cline": (".cline/skills", ".claude/skills"),
    "cursor": (".cursor/skills", ".agents/skills"),
}

# Project-level files where a harness reads hook registrations (glob patterns, relative to the project).
HOOK_FILES: dict[str, tuple[str, ...]] = {
    "claude-code": (".claude/settings.json", ".claude/settings.local.json"),
    "codex": (".codex/hooks.json",),
    "gemini-cli": (".gemini/settings.json",),
    "qwen-code": (".qwen/settings.json",),
    "copilot": (".github/hooks/*.json",),
    "cursor": (".cursor/hooks.json",),
    "goose": (".agents/plugins/*/hooks/hooks.json",),
    "windsurf": (".devin/hooks.v1.json", ".devin/config.json", ".devin/config.local.json", ".windsurf/hooks.json"),
    "kiro": (".kiro/hooks/*.json",),
}
_COMMAND_KEYS = ("command", "bash", "powershell")


def _pharaohs_hooks(path: Path) -> int | None:
    """How many hook commands in ``path`` run Pharaohs; None when the file is not readable JSON."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return sum(1 for entry in _objects(data) if any("pharaohs" in str(entry.get(key, "")) for key in _COMMAND_KEYS))


def _objects(value: Any) -> Iterator[Mapping[str, Any]]:
    """Every JSON object in ``value`` that names a command: one hook, however many shells it gives a command for."""
    if isinstance(value, Mapping):
        if any(isinstance(value.get(key), str) for key in _COMMAND_KEYS):
            yield value
        for item in value.values():
            yield from _objects(item)
    elif isinstance(value, list):
        for item in value:
            yield from _objects(item)


def survey(project: Path, adapters: Mapping[str, Adapter] | None = None) -> dict[str, Any]:
    adapters = registry() if adapters is None else adapters
    detected = []
    for agent, adapter in adapters.items():
        markers = [m for m in adapter.harness.markers if m != "AGENTS.md" and (project / PurePosixPath(m)).exists()]
        if markers:
            detected.append({"agent": agent, "markers": markers})
    installs = []
    for record_path in sorted((project / RECORDS).glob("*.json")):
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
            installs.append({"agent": record_path.stem, "files": len(record["files"])})
        except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError):
            installs.append({"agent": record_path.stem, "files": None, "problem": "unreadable install record"})
    duplicates = []
    for agent, adapter in adapters.items():
        own = adapter.harness.capabilities.get("skills_dir")
        read = SKILLS_READ.get(agent, (own,) if own else ())
        where: dict[str, list[str]] = {}
        for directory in read:
            base = project / PurePosixPath(directory)
            if base.is_dir():
                for skill in sorted(p.parent.name for p in base.glob("*/SKILL.md")):
                    where.setdefault(skill, []).append(directory)
        for skill, dirs in sorted(where.items()):
            if len(dirs) > 1:
                duplicates.append({"agent": agent, "skill": skill, "directories": dirs})
    hooks = []
    for agent, patterns in HOOK_FILES.items():
        files: list[dict[str, Any]] = []
        total = 0
        for pattern in patterns:
            for path in sorted(project.glob(pattern)):
                count = _pharaohs_hooks(path)
                if count:
                    files.append({"file": path.relative_to(project).as_posix(), "registrations": count})
                    total += count
        if total:
            hooks.append({"agent": agent, "files": files, "overlap": total > 1})
    return {"detected": detected, "installs": installs, "duplicates": duplicates, "hooks": hooks}


def checks(report: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The survey as doctor checks: duplicates and overlaps fail, the rest inform."""
    detected = ", ".join(item["agent"] for item in report["detected"]) or "none"
    installs = ", ".join(f"{i['agent']} ({i['files']} files)" for i in report["installs"]) or "none"
    broken = [i["agent"] for i in report["installs"] if i.get("problem")]
    duplicate = "; ".join(
        f"{d['agent']} loads {d['skill']} from {', '.join(d['directories'])}" for d in report["duplicates"]
    )
    overlaps = [h for h in report["hooks"] if h["overlap"]]
    overlap = "; ".join(f"{h['agent']}: " + ", ".join(f["file"] for f in h["files"]) for h in overlaps)
    hooks = ", ".join(h["agent"] for h in report["hooks"]) or "none"
    return [
        {"name": "harnesses-detected", "ok": True, "detail": detected},
        {
            "name": "installs",
            "ok": not broken,
            "detail": installs + (f"; unreadable: {', '.join(broken)}" if broken else ""),
        },
        {"name": "duplicate-skills", "ok": not duplicate, "detail": duplicate or "none"},
        {"name": "pharaohs-hooks", "ok": not overlaps, "detail": f"overlapping: {overlap}" if overlaps else hooks},
    ]
