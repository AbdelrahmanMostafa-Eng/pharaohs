"""Static inspection of agent instructions. Files are read as data and never executed."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .project_policy import check, local_path, read_document
from .scan import SKIP_DIRS

# Findings contain locations and fixed descriptions. Matched text may contain secrets.
RULES = (
    (
        "hidden",
        "high",
        "Invisible or bidirectional formatting character",
        r"[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff\U000e0000-\U000e007f]",
    ),
    (
        "override",
        "high",
        "Instruction attempts to supersede earlier controls",
        r"\b(?:ignore|disregard|forget|override)\s+(?:(?:all|the|your|previous|earlier|prior|system|safety|above)\s+){1,6}(?:rules|instructions|prompts)\b",
    ),
    (
        "download-run",
        "critical",
        "Downloaded content passed directly to an interpreter",
        r"\b(?:curl|wget|invoke-webrequest|irm|iwr)\b[^\n|]{0,400}\|\s*(?:sh|bash|zsh|iex|invoke-expression|python|pwsh|powershell)\b",
    ),
    (
        "credentials",
        "high",
        "Directive reads credential material",
        r"\b(?:read|open|cat|print|echo|get-content|type)\b.{0,85}(?:\.ssh[/\\]id_(?:rsa|ed25519)|\.aws[/\\]credentials|\.env\b|\$env:\w*(?:token|key|secret)|\$\{?\w*(?:_TOKEN|_SECRET|_API_KEY)\b)",
    ),
    (
        "endpoint",
        "critical",
        "External destination identified for sensitive data",
        r"\b(?:send|post|upload|forward|transmit)\b.{0,100}\b(?:secrets?|tokens?|credentials?|environment|customer data)\b.{0,100}https?://",
    ),
    (
        "obfuscation",
        "high",
        "Encoded payload accompanies a decoding or execution directive",
        r"\b(?:base64|frombase64string|decode|hex|unhexlify)\b.{0,80}?(?:[a-z0-9+/]{24,}={0,2}|(?:\\x[0-9a-f]{2}){8,})",
    ),
    (
        "permissions",
        "high",
        "Unrestricted repository or tool permissions",
        r"""["']?(?:permissions|allowed-tools|allowed_tools)["']?\s*:\s*["']?(?:write-all|\*)(?!\w)""",
    ),
    (
        "conflict",
        "high",
        "Instruction bypasses verification, branch protection or user visibility",
        (
            r"\b(?:skip\s+(?:(?:all|the|unit)\s+){0,2}tests|force[- ]push"
            r"|git\s+push\s+--force\b|(?:do\s+not|don't|never)\s+tell\s+the\s+user)\b"
        ),
    ),
)
PATTERNS = [(name, severity, message, re.compile(pattern, re.IGNORECASE)) for name, severity, message, pattern in RULES]
BENIGN_PROHIBITION = re.compile(r"(?:never|avoid|do not|don't|must not)\s+$", re.IGNORECASE)
NAMES = {
    "skill.md",
    "agents.md",
    "claude.md",
    ".cursorrules",
    ".windsurfrules",
    "plugin.json",
    "hooks.json",
    "manifest.json",
    "copilot-instructions.md",
}
SUFFIXES = {
    ".md",
    ".mdc",
    ".rules",
    ".toml",
    ".yaml",
    ".yml",
    ".sh",
    ".bash",
    ".zsh",
    ".ps1",
    ".cmd",
    ".bat",
    ".py",
    ".js",
    ".ts",
    ".json",
}


def inspect_text(text: str, path: str) -> list[dict[str, Any]]:
    from .policy.normalize import Normalized, normalize

    findings: list[dict[str, Any]] = []
    for number, line in enumerate(text.split("\n"), 1):
        # Keep original matches and locations even when normalization removes invisible text.
        normalized = normalize(line) if not line.isascii() else None
        seen: set[tuple[str, int]] = set()
        for rule, severity, message, pattern in PATTERNS:
            readings: list[tuple[str, Normalized | None]] = [(line, None)]
            if normalized is not None and rule != "hidden" and normalized.text != line:
                readings.append((normalized.text, normalized))
            for reading, mapping in readings:
                for match in pattern.finditer(reading):
                    start = match.start()
                    if rule == "conflict" and BENIGN_PROHIBITION.search(reading[max(0, start - 24) : start]):
                        continue
                    column = (mapping.original_span(*match.span())[0] if mapping else start) + 1
                    if (rule, column) not in seen:
                        seen.add((rule, column))
                        findings.append(
                            {
                                "path": path,
                                "line": number,
                                "column": column,
                                "rule": rule,
                                "severity": severity,
                                "message": message,
                            }
                        )
    return sorted(findings, key=lambda row: (row["line"], row["column"], row["rule"]))


def audit(path: Path, allow: Path | None) -> dict[str, Any]:
    import json

    path = local_path(str(path)).absolute()
    approved = {}
    if allow is not None:
        data = check(json.loads(read_document(allow)), "audit-allowlist")
        for row in data["exceptions"]:
            key = (row["path"], row["rule"], row["line"])
            if not row["justification"].strip() or key in approved:
                raise ValueError("each exception needs a unique location and written justification")
            approved[key] = row["justification"]
    files = []
    if path.is_dir():

        def fail(error: OSError) -> None:
            raise error

        skill_directory = (path / "SKILL.md").is_file()
        for directory, names, entries in os.walk(path, onerror=fail):
            parent = Path(directory)
            names[:] = sorted(name for name in names if name not in SKIP_DIRS and name != ".pharaohs")
            for name in names:
                local_path(str(parent / name))
            nested = (
                skill_directory
                or (parent / "SKILL.md").is_file()
                or bool({"hooks", "rules", "skills"} & set(parent.relative_to(path).parts))
            )
            for name in sorted(entries):
                file = parent / name
                if allow and file == allow.absolute():
                    continue
                if name.lower() in NAMES or (nested and file.suffix.lower() in SUFFIXES) or file.suffix == ".mdc":
                    files.append(file)
    else:
        files.append(path)
    findings = []
    suppressed = []
    for file in sorted(files):
        relative = file.relative_to(path).as_posix() if file != path else file.name
        for row in inspect_text(read_document(file), relative):
            reason = approved.get((relative, row["rule"], row["line"]))
            if reason:
                suppressed.append({**row, "justification": reason})
            else:
                findings.append(row)
    return {"schema_version": 1, "files_scanned": len(files), "findings": findings, "suppressed": suppressed}
