"""Find credentials in files, ledgers and git diffs, and report them redacted.

Rules cover AWS keys, GitHub tokens, private keys, JWTs, Slack tokens and webhooks,
Stripe secret keys, Google API keys, and high-entropy values assigned to a
secret-like name. Output never contains a matched secret: findings carry the rule,
the location and the line with every secret replaced by ``[REDACTED:<rule>]``.

A directory inside a git work tree is listed with ``git ls-files --cached --others
--exclude-standard``, so files that git ignores or excludes are never read. Other
directories are walked, skipping vendored, build and binary files. A line that
contains ``pharaohs-scan: allow`` is not reported.

Known limits: a value assigned to a secret-like name must mix letters with digits or
case to count (so all-lowercase random strings are missed), and ``--diff`` does not see
untracked files.
"""

from __future__ import annotations

import math
import os
import re
import subprocess
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

ALLOW_MARKER = "pharaohs-scan: allow"
MAX_FILE_BYTES = 10 * 1024 * 1024
SKIP_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        ".tox",
        ".mypy_cache",
        ".ruff_cache",
        "dist",
        "build",
        ".next",
        ".astro",
        ".vercel",
        "vendor",
    }
)
_PLACEHOLDER = re.compile(
    r"example|\$\{|\{\{|[<>]|x{4,}|\*{4,}|changeme|change_me|redacted|dummy|placeholder|"
    r"your[_-]?|fake|sample",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Rule:
    id: str
    description: str
    pattern: re.Pattern[str]
    group: int = 0
    min_entropy: float = 0.0
    check: Callable[[str], bool] | None = None


def entropy(value: str) -> float:
    """Shannon entropy in bits per character."""
    if not value:
        return 0.0
    counts: dict[str, int] = {}
    for char in value:
        counts[char] = counts.get(char, 0) + 1
    return -sum(n / len(value) * math.log2(n / len(value)) for n in counts.values())


def _looks_generated(value: str) -> bool:
    """Generated secrets mix character classes; words joined by separators ("high-assurance") do not."""
    classes = sum(bool(re.search(pattern, value)) for pattern in (r"[a-z]", r"[A-Z]", r"[0-9]"))
    return classes >= 2 and not re.fullmatch(r"[A-Za-z]+(?:[-_./][A-Za-z]+)+", value)


_SECRET_NAME = (
    r"[A-Za-z0-9_.-]*(?:secret|token|passw(?:or)?d|pwd|api[_-]?key|apikey|access[_-]?key|"
    r"private[_-]?key|auth[_-]?key|credential)s?[A-Za-z0-9_.-]*"
)

RULES: tuple[Rule, ...] = (
    Rule(
        "private-key",
        "private key block",
        re.compile(
            r"-----BEGIN (?:(?:RSA|EC|DSA|OPENSSH|PGP|ENCRYPTED) )?PRIVATE KEY(?: BLOCK)?-----"
            r"(?:\s|\\[nr])+(?:[A-Za-z-]+: [^\n\\]*(?:\s|\\[nr])+)*([A-Za-z0-9+/=]{40,})"
        ),
    ),
    Rule(
        "aws-access-key-id",
        "AWS access key ID",
        re.compile(r"(?<![A-Z0-9])(?:AKIA|ASIA|ABIA|ACCA|AROA|AIDA)[A-Z0-9]{16}(?![A-Z0-9])"),
    ),
    Rule(
        "aws-secret-access-key",
        "AWS secret access key",
        re.compile(r"(?i)aws_?secret_?access_?key\s*[:=]\s*['\"]?([A-Za-z0-9/+=]{40})(?![A-Za-z0-9/+=])"),
        group=1,
        min_entropy=3.5,
    ),
    Rule(
        "github-token",
        "GitHub token",
        re.compile(r"(?<![A-Za-z0-9_])(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,255}(?![A-Za-z0-9])"),
    ),
    Rule(
        "github-fine-grained-token",
        "GitHub fine-grained personal access token",
        re.compile(r"(?<![A-Za-z0-9_])github_pat_[A-Za-z0-9_]{60,255}(?![A-Za-z0-9_])"),
    ),
    Rule(
        "jwt",
        "JSON Web Token",
        re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ),
    Rule("slack-token", "Slack token", re.compile(r"(?<![A-Za-z0-9])xox[abposr]-[A-Za-z0-9-]{10,}")),
    Rule(
        "slack-webhook",
        "Slack incoming webhook URL",
        re.compile(r"https://hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]{16,}"),
    ),
    Rule(
        "stripe-secret-key",
        "Stripe secret or restricted key",
        re.compile(r"(?<![A-Za-z0-9])[sr]k_(?:live|test)_[A-Za-z0-9]{20,}(?![A-Za-z0-9])"),
    ),
    Rule("google-api-key", "Google API key", re.compile(r"(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}(?![0-9A-Za-z_-])")),
    Rule(
        "high-entropy-secret",
        "high-entropy value assigned to a secret-like name",
        re.compile(rf"(?i)(?<![A-Za-z0-9]){_SECRET_NAME}['\"]?\s*[:=]\s*['\"]?([^\s'\"`,;(){{}}\[\]]{{16,}})"),
        group=1,
        min_entropy=3.5,
        check=_looks_generated,
    ),
)


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    column: int
    rule: str
    description: str
    excerpt: str
    _secret: str = field(default="", repr=False, compare=False)

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "line": self.line,
            "column": self.column,
            "rule": self.rule,
            "description": self.description,
            "excerpt": self.excerpt,
        }

    def secret_for_tests(self) -> str:
        """The matched value. Never print it; tests use it to check that output omits it."""
        return self._secret


@dataclass
class ScanReport:
    findings: list[Finding] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "clean": not self.findings,
            "files_scanned": len(self.files),
            "skipped": self.skipped,
            "findings": [finding.to_dict() for finding in self.findings],
        }


@dataclass(frozen=True)
class _Match:
    start: int
    end: int
    rule: Rule
    secret: str


def _matches(text: str) -> list[_Match]:
    found: list[_Match] = []
    for rule in RULES:
        for match in rule.pattern.finditer(text):
            secret = match.group(rule.group)
            if _PLACEHOLDER.search(secret) or entropy(secret) < rule.min_entropy:
                continue
            if rule.check is not None and not rule.check(secret):
                continue
            start, end = match.span(rule.group) if rule.group else match.span()
            if rule.id == "private-key":
                start, end = match.span()
            if any(start < other.end and other.start < end for other in found):
                continue  # a more specific rule already covers this text
            line_start = text.rfind("\n", 0, start) + 1
            line_end = text.find("\n", start)
            if ALLOW_MARKER in text[line_start : line_end if line_end != -1 else len(text)]:
                continue
            found.append(_Match(start, end, rule, secret))
    return sorted(found, key=lambda m: m.start)


def _redact(text: str, matches: Sequence[_Match]) -> str:
    pieces, cursor = [], 0
    for match in matches:
        pieces += [text[cursor : match.start], f"[REDACTED:{match.rule.id}]"]
        cursor = match.end
    return "".join(pieces) + text[cursor:]


def redact_text(text: str) -> tuple[str, list[Finding]]:
    """Return ``text`` with every secret replaced, and the findings (path left empty)."""
    findings = scan_text(text, "")
    return _redact(text, _matches(text)), findings


def scan_text(text: str, path: str, line_numbers: Sequence[int] | None = None) -> list[Finding]:
    """Scan one text. ``line_numbers`` maps the text's lines to the file's lines (for diffs)."""
    matches = _matches(text)
    if not matches:
        return []
    redacted_lines = _redact(text, matches).splitlines()
    findings = []
    for match in matches:
        index = text.count("\n", 0, match.start)
        column = match.start - (text.rfind("\n", 0, match.start) + 1) + 1
        line = line_numbers[index] if line_numbers is not None and index < len(line_numbers) else index + 1
        # The redacted text has fewer characters but the same line breaks up to this match.
        redacted_index = _redact(text[: match.start], [m for m in matches if m.end <= match.start]).count("\n")
        excerpt = redacted_lines[redacted_index].strip() if redacted_index < len(redacted_lines) else ""
        findings.append(Finding(path, line, column, match.rule.id, match.rule.description, excerpt[:200], match.secret))
    return findings


# --- files and directories ---------------------------------------------------------------------------------------


def _git_files(directory: Path) -> list[str] | None:
    try:
        inside = subprocess.run(
            ["git", "-C", str(directory), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if inside.returncode != 0 or inside.stdout.strip() != "true":
            return None
        listed = subprocess.run(
            ["git", "-C", str(directory), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return sorted({name for name in listed.stdout.decode("utf-8", "replace").split("\0") if name})


def _walk_files(directory: Path) -> list[str]:
    names = []
    for current, dirs, files in os.walk(directory):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            names.append(Path(current, name).relative_to(directory).as_posix())
    return names


def _read(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", "replace")


def _entries(given: Path) -> list[tuple[Path, str]]:
    """(path, label) pairs for a file, or for the files of a directory relative to it."""
    if not given.is_dir():
        return [(given, str(given))]
    listed = _git_files(given)
    names = listed if listed is not None else _walk_files(given)
    return [(given / name, name) for name in names if not any(part in SKIP_DIRS for part in Path(name).parts)]


def scan_paths(paths: Iterable[Path]) -> ScanReport:
    """Scan files and directories. Findings in a directory use paths relative to it."""
    report = ScanReport()
    for given in paths:
        for path, label in _entries(given):
            if not path.is_file():
                continue
            text = _read(path)
            if text is None:
                report.skipped.append(label)
                continue
            report.files.append(label)
            report.findings.extend(scan_text(text, label))
    return report


# --- git diff ----------------------------------------------------------------------------------------------------

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def scan_diff(root: Path, revision: str) -> ScanReport:
    """Scan the lines added between ``revision`` and the working tree (tracked files only)."""
    if revision.startswith("-"):
        raise ValueError("revision must not start with '-'")
    result = subprocess.run(
        ["git", "-C", str(root), "diff", "--no-color", "--no-ext-diff", "--unified=0", revision, "--"],
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise ValueError(f"git diff {revision} failed: {result.stderr.decode('utf-8', 'replace').strip()}")
    report = ScanReport()
    added: dict[str, list[tuple[int, str]]] = {}
    path: str | None = None
    number = 0
    for raw in result.stdout.decode("utf-8", "replace").splitlines():
        if raw.startswith("+++ "):
            target = raw[4:]
            path = target[2:] if target.startswith("b/") else None
            if path is not None:
                added.setdefault(path, [])
        elif raw.startswith("@@"):
            hunk = _HUNK.match(raw)
            number = int(hunk.group(1)) if hunk else 0
        elif path is not None and raw.startswith("+"):
            added[path].append((number, raw[1:]))
            number += 1
    for name, lines in added.items():
        report.files.append(name)
        # Scan contiguous runs together so a multi-line private key is seen whole.
        runs: list[list[tuple[int, str]]] = []
        for item in lines:
            if runs and runs[-1][-1][0] + 1 == item[0]:
                runs[-1].append(item)
            else:
                runs.append([item])
        for run in runs:
            report.findings.extend(scan_text("\n".join(text for _, text in run), name, [n for n, _ in run]))
    return report


# --- dependency pins (scan --pins) -------------------------------------------------------------------------------

LOCKFILES = ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock")
_USES = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^'\"\s#]+)")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_REQUIREMENT_FILE = re.compile(r"^requirements.*\.txt$|^constraints.*\.txt$")


@dataclass(frozen=True)
class PinFinding:
    path: str
    line: int
    rule: str
    message: str

    def to_dict(self) -> dict[str, object]:
        return {"path": self.path, "line": self.line, "rule": self.rule, "message": self.message}


@dataclass
class PinReport:
    findings: list[PinFinding] = field(default_factory=list)
    files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "clean": not self.findings,
            "files_checked": len(self.files),
            "findings": [finding.to_dict() for finding in self.findings],
        }


def _action_ref_pinned(reference: str) -> bool:
    if reference.startswith(("./", "../")):
        return True  # an action in this repository
    if reference.startswith("docker://"):
        return "@sha256:" in reference
    if "@" not in reference:
        return False
    return bool(_SHA.match(reference.rsplit("@", 1)[1]))


def _check_workflow(text: str, label: str) -> list[PinFinding]:
    findings = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = _USES.match(line)
        if match and not _action_ref_pinned(match.group(1)):
            findings.append(
                PinFinding(
                    label,
                    number,
                    "unpinned-action",
                    f"{match.group(1)} is not pinned to a full commit SHA (or an image digest)",
                )
            )
    return findings


def _check_requirements(text: str, label: str) -> list[PinFinding]:
    findings = []
    logical, start = "", 0
    for number, line in enumerate([*text.splitlines(), ""], start=1):
        if not logical:
            start = number
        if line.rstrip().endswith("\\"):
            logical += line.rstrip()[:-1] + " "
            continue
        logical += line
        requirement = re.split(r"\s+#", logical, maxsplit=1)[0].split(";", 1)[0].strip()
        logical = ""
        if not requirement or requirement.startswith(("#", "-")):
            continue
        requirement = re.split(r"\s+--", requirement, maxsplit=1)[0].strip()
        if " @ " in requirement or re.match(r"^[a-z+]+://", requirement):
            continue  # a direct reference; out of scope
        if not re.search(r"===?\s*[^\s*,]+$", requirement) or "," in requirement:
            findings.append(
                PinFinding(label, start, "unpinned-requirement", f"{requirement} is not pinned with == to one version")
            )
    return findings


def scan_pins(paths: Iterable[Path]) -> PinReport:
    """Report unpinned GitHub Actions, package.json files without a lockfile and unpinned requirements."""
    report = PinReport()
    for given in paths:
        entries = _entries(given)
        names = {label for _, label in entries}
        for path, label in entries:
            name = Path(label).name
            if name.endswith((".yml", ".yaml")):
                text = _read(path)
                if text is not None and "uses:" in text:
                    report.files.append(label)
                    report.findings.extend(_check_workflow(text, label))
            elif name == "package.json":
                report.files.append(label)
                folder = Path(label).parent
                siblings = {(folder / lock).as_posix() for lock in LOCKFILES}
                on_disk = any((path.parent / lock).is_file() for lock in LOCKFILES)
                if not (siblings & names or on_disk):
                    report.findings.append(
                        PinFinding(
                            label,
                            0,
                            "missing-lockfile",
                            f"package.json has no lockfile next to it ({', '.join(LOCKFILES[:4])}, ...)",
                        )
                    )
            elif _REQUIREMENT_FILE.match(name) or (Path(label).parent.name == "requirements" and name.endswith(".txt")):
                text = _read(path)
                if text is not None:
                    report.files.append(label)
                    report.findings.extend(_check_requirements(text, label))
    report.findings.sort(key=lambda f: (f.path, f.line))
    return report
