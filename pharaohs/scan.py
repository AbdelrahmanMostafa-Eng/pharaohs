"""Find credentials in files, ledgers and git diffs, and report them redacted.

Rules cover AWS keys, GitHub and GitLab tokens, private keys, JWTs, Slack tokens and
webhooks, Stripe secret keys, Google, Anthropic and OpenAI API keys, passwords in
connection strings, bearer tokens, and high-entropy values assigned to a secret-like
name. Output never contains a matched secret: findings carry the rule,
the location and the line with every secret replaced by ``[REDACTED:<rule>]``.

A directory inside a git work tree is listed with ``git ls-files --cached --others
--exclude-standard``, so files that git ignores or excludes are never read. Other
directories are walked, skipping vendored, build and binary files. A line that
contains ``pharaohs-scan: allow`` is not reported.

A file that cannot be read, a path that does not exist, and an unexpected ``git diff``
header are errors, never a clean result. In ``--diff`` mode a file that git shows as
binary (a ``-diff`` attribute, UTF-16 text) is scanned whole from the working tree.

Known limits: a value assigned to a secret-like name must mix letters with digits or
case to count (so all-lowercase random strings are missed), ``--diff`` does not see
untracked files, and a value that contains a placeholder word such as ``example`` as a
separate word is treated as a placeholder.
"""

from __future__ import annotations

import bisect
import codecs
import math
import os
import re
import subprocess
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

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
_PLACEHOLDER_WORDS = ("example", "changeme", "change_me", "redacted", "dummy", "placeholder", "your", "fake", "sample")
# A placeholder word counts only in one case (fake, FAKE, Fake) and not inside a longer run of letters, so
# "your-api-key" and AWS's documented "...7EXAMPLE" are skipped but a random token that happens to contain
# "yOUr" or "FAke" is still reported.
_PLACEHOLDER = re.compile(
    r"\$\{|\{\{|[<>]|x{4,}|X{4,}|\*{4,}|"
    + "|".join(rf"(?<![A-Za-z])(?:{word}|{word.upper()}|{word.title()})(?![a-z])" for word in _PLACEHOLDER_WORDS)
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


_WORD = r"(?:[a-z]+|[A-Z][a-z]*|[A-Z]+)"
_WORDS_JOINED = re.compile(rf"{_WORD}(?:[-_./]{_WORD})+")


def _looks_generated(value: str) -> bool:
    """Generated secrets mix character classes; words joined by separators ("high-assurance") do not."""
    classes = sum(bool(re.search(pattern, value)) for pattern in (r"[a-z]", r"[A-Z]", r"[0-9]"))
    # A word is lower case, Capitalized or ALL CAPS; "UTLz/FoJusTeK" is two random pieces, not two words.
    return classes >= 2 and not _WORDS_JOINED.fullmatch(value)


# Every rule must run in linear time on hostile input (a 100 KB minified line, a long base64 run): no nested
# unbounded quantifiers that can backtrack into each other. Possessive quantifiers (``*+``, ``++``) and
# identifier-start anchors keep it that way; tests/test_scan.py times the worst cases.
_SECRET_WORD = (
    r"(?:secret|token|passw(?:or)?d|pwd|api[_-]?key|apikey|access[_-]?key|private[_-]?key|auth[_-]?key|credential)"
)
# A name that contains a secret word, matched from the start of the identifier only.
_SECRET_NAME = rf"(?<![A-Za-z0-9_.-])(?=[A-Za-z0-9_.-]*?{_SECRET_WORD})[A-Za-z0-9_.-]++"
# A real line break, an escaped one inside a JSON string, or the joint between two quoted string pieces
# ("...\n"  "..." or '...' + '...'), so a key pasted into source code as string literals is still one block.
_LINE_BREAK = r"""(?:\s|\\[nr]|["']\s*+\+?\s*+["'])"""
_BASE64 = r"(?:[A-Za-z0-9+/=]|\\/)"  # JSON may escape "/" as "\/"

RULES: tuple[Rule, ...] = (
    Rule(
        "private-key",
        "private key block",
        re.compile(
            r"-----BEGIN (?:(?:RSA|EC|DSA|OPENSSH|PGP|ENCRYPTED) )?PRIVATE KEY(?: BLOCK)?-----"
            rf"{_LINE_BREAK}++(?:[A-Za-z-]++: [^\n\\]*+{_LINE_BREAK}++)*+({_BASE64}{{40,}}+)"
            # The rest of the body and the END line, so the whole block is redacted.
            rf"(?:{_LINE_BREAK}++{_BASE64}++)*+(?:{_LINE_BREAK}*+-----END [A-Z ]{{0,30}}KEY(?: BLOCK)?-----)?"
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
        "anthropic-api-key",
        "Anthropic API key",
        re.compile(r"(?<![A-Za-z0-9_-])sk-ant-[A-Za-z0-9_-]{20,}+"),
    ),
    Rule(
        "openai-api-key",
        "OpenAI API key",
        re.compile(r"(?<![A-Za-z0-9_-])sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}+"),
        min_entropy=3.5,
        check=lambda value: _looks_generated(value.split("-", 1)[1]),
    ),
    Rule("gitlab-token", "GitLab token", re.compile(r"(?<![A-Za-z0-9_-])glpat-[A-Za-z0-9_-]{20,}+")),
    Rule(
        "connection-string-password",
        "password in a connection string",
        # A host, a port and a path ("cdn.example.net:443/npm/pkg@1.2", "registry:5000/team/node@sha256:...") is
        # not user:password@host. It is excluded when the name before the port looks like a host (a dot, or
        # localhost), the path has a second "/" before the "@", or the "@" is followed by a package version
        # ("registry:4873/left-pad@1.3.0"); "user:12345/...@host" and ":443/...@10.0.0.5" are still read as
        # passwords.
        re.compile(
            r"(?i)\b[a-z][a-z0-9+.-]{1,20}://"
            r"(?!(?:[^\s:/@'\".]{0,64}+\.[^\s:/@'\"]{0,64}+|localhost):\d{1,5}/)"
            r"(?![^\s:/@'\"]{0,64}+:\d{1,5}/[^\s/@'\"]{0,128}+/)"
            r"(?![^\s:/@'\"]{0,64}+:\d{1,5}/[^\s/@'\"]{1,128}+@v?\d++\.\d++\.\d++(?:-[0-9A-Za-z.]+)?+(?=[\s'\"]|$))"
            r"[^\s:/@'\"]{0,64}:([^\s@'\"]{6,128})@[^\s/'\"]"
        ),
        group=1,
        min_entropy=3.0,
        check=_looks_generated,
    ),
    Rule(
        "bearer-token",
        "bearer token",
        re.compile(r"(?i)\bbearer\s++([A-Za-z0-9._~+/=-]{20,}+)"),
        group=1,
        min_entropy=3.5,
        check=_looks_generated,
    ),
    Rule(
        "high-entropy-secret",
        "high-entropy value assigned to a secret-like name",
        re.compile(rf"(?i){_SECRET_NAME}['\"]?\s*+[:=]\s*+['\"]?([^\s'\"`,;(){{}}\[\]]{{16,}}+)"),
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
    missing: list[str] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "clean": not self.findings,
            "files_scanned": len(self.files),
            "skipped": self.skipped,
            "missing": self.missing,
            "unreadable": self.unreadable,
            "findings": [finding.to_dict() for finding in self.findings],
        }


@dataclass(frozen=True)
class _Match:
    start: int
    end: int
    rule: Rule
    secret: str


def _line_breaks(text: str) -> list[int]:
    return [match.start() for match in re.finditer("\n", text)]


def _candidates(text: str, breaks: Sequence[int] | None = None) -> list[_Match]:
    """Every rule's matches that are not placeholders, in rule order (more specific rules first)."""
    if breaks is None:
        breaks = _line_breaks(text)
    # Lines that carry the allow marker, found once: a per-match search of the line was quadratic on long lines.
    allowed = {bisect.bisect_left(breaks, match.start()) for match in re.finditer(re.escape(ALLOW_MARKER), text)}
    found: list[_Match] = []
    for rule in RULES:
        for match in rule.pattern.finditer(text):
            secret = match.group(rule.group)
            if _PLACEHOLDER.search(secret) or entropy(secret) < rule.min_entropy:
                continue
            if rule.check is not None and not rule.check(secret):
                continue
            start, end = match.span() if rule.id == "private-key" else match.span(rule.group)
            if allowed and bisect.bisect_left(breaks, start) in allowed:
                continue
            found.append(_Match(start, end, rule, secret))
    return found


def _matches(candidates: Sequence[_Match]) -> list[_Match]:
    """One finding per secret: a match that overlaps one from a more specific rule is not reported again."""
    kept: list[_Match] = []  # sorted by start and never overlapping, so a bisect finds the neighbours
    starts: list[int] = []
    for candidate in candidates:
        index = bisect.bisect_right(starts, candidate.start)
        if index and kept[index - 1].end > candidate.start:
            continue
        if index < len(kept) and kept[index].start < candidate.end:
            continue
        kept.insert(index, candidate)
        starts.insert(index, candidate.start)
    return kept


def _redact(text: str, matches: Sequence[_Match]) -> str:
    """Replace the union of all matched spans. Line breaks inside a span are kept, so lines still line up."""
    spans: list[list[Any]] = []
    for match in sorted(matches, key=lambda m: (m.start, -m.end)):
        if spans and match.start < spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], match.end)
        else:
            spans.append([match.start, match.end, match.rule.id])
    pieces, cursor = [], 0
    for start, end, rule_id in spans:
        pieces += [text[cursor:start], f"[REDACTED:{rule_id}]" + "\n" * text.count("\n", start, end)]
        cursor = end
    return "".join(pieces) + text[cursor:]


def redact_text(text: str) -> tuple[str, list[Finding]]:
    """Return ``text`` with every secret replaced, and the findings (path left empty)."""
    breaks = _line_breaks(text)
    candidates = _candidates(text, breaks)
    redacted = _redact(text, candidates)
    return redacted, _findings(text, "", candidates, breaks, redacted, None)


def scan_text(text: str, path: str, line_numbers: Sequence[int] | None = None) -> list[Finding]:
    """Scan one text. ``line_numbers`` maps the text's lines to the file's lines (for diffs)."""
    breaks = _line_breaks(text)
    candidates = _candidates(text, breaks)
    if not candidates:
        return []
    return _findings(text, path, candidates, breaks, _redact(text, candidates), line_numbers)


def _findings(
    text: str,
    path: str,
    candidates: Sequence[_Match],
    breaks: Sequence[int],
    redacted: str,
    line_numbers: Sequence[int] | None,
) -> list[Finding]:
    matches = _matches(candidates)
    # Lines are split on "\n" only, the same way the redaction keeps them, so excerpts line up.
    redacted_lines = redacted.split("\n")
    findings = []
    for match in matches:
        index = bisect.bisect_left(breaks, match.start)
        column = match.start - (breaks[index - 1] + 1 if index else 0) + 1
        line = line_numbers[index] if line_numbers is not None and index < len(line_numbers) else index + 1
        excerpt = redacted_lines[index].strip() if index < len(redacted_lines) else ""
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
    # os.fsdecode keeps a name that is not UTF-8 openable; "replace" turned it into a path that does not exist.
    return sorted({os.fsdecode(name) for name in listed.stdout.split(b"\0") if name})


def _walk_files(directory: Path) -> list[str]:
    names = []
    for current, dirs, files in os.walk(directory):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            names.append(Path(current, name).relative_to(directory).as_posix())
    return names


_BOMS = (
    # UTF-32 first: its little-endian mark begins with the UTF-16 little-endian one.
    (codecs.BOM_UTF32_LE, "utf-32"),
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF16_LE, "utf-16"),  # Windows tools often write UTF-16 with a byte-order mark
    (codecs.BOM_UTF16_BE, "utf-16"),
)


def _read(path: Path) -> str | None:
    """The file's text, or ``None`` for a binary file or one over the size limit. Raises ``OSError``."""
    if path.stat().st_size > MAX_FILE_BYTES:
        return None
    data = path.read_bytes()
    for bom, codec in _BOMS:
        if data.startswith(bom):
            return data.decode(codec, "replace")
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8-sig", "replace")


def _entries(given: Path) -> list[tuple[Path, str]]:
    """(path, label) pairs for a file, or for the files of a directory relative to it.

    Inside git every listed file is scanned, even under ``dist/`` or ``vendor/``: a tracked file is
    published with the repository. ``SKIP_DIRS`` applies only when a plain directory is walked.
    """
    if not given.is_dir():
        return [(given, str(given))]
    listed = _git_files(given)
    names = listed if listed is not None else _walk_files(given)
    return [(given / name, name) for name in names]


def scan_paths(paths: Iterable[Path]) -> ScanReport:
    """Scan files and directories. Findings in a directory use paths relative to it."""
    report = ScanReport()
    for given in paths:
        if not given.exists():
            report.missing.append(str(given))
            continue
        for path, label in _entries(given):
            if not path.is_file():
                continue
            try:
                text = _read(path)
            except OSError:
                report.unreadable.append(label)  # a file we could not read is not a clean file
                continue
            if text is None:
                report.skipped.append(label)
                continue
            report.files.append(label)
            report.findings.extend(scan_text(text, label))
    return report


# --- git diff ----------------------------------------------------------------------------------------------------

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
_ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "a": "\a", "b": "\b", "f": "\f", "r": "\r", "v": "\v"}


def _diff_path(header: str) -> str | None:
    """The new path from a ``+++`` header, unquoting git's C-style quoting. ``None`` for a deleted file."""
    if header == "/dev/null":
        return None
    if header.startswith('"') and header.endswith('"'):
        raw, index, inner = bytearray(), 0, header[1:-1]
        while index < len(inner):
            char = inner[index]
            if char == "\\" and index + 1 < len(inner):
                following = inner[index + 1]
                if following in "01234567" and index + 3 < len(inner) + 1:
                    raw.append(int(inner[index + 1 : index + 4], 8))
                    index += 4
                    continue
                raw += _ESCAPES.get(following, following).encode("utf-8")
                index += 2
                continue
            raw += char.encode("utf-8")
            index += 1
        header = raw.decode("utf-8", "replace")
    if not header.startswith("b/"):
        # scan_diff forces the a/ and b/ prefixes, so anything else means the output was misread: fail closed.
        raise ValueError(f"unexpected git diff file header: {header!r}")
    return header[2:]


# Environment settings that change what git diff prints; the scan sets every option it relies on itself.
_GIT_ENV_DROPPED = ("GIT_DIFF_OPTS", "GIT_EXTERNAL_DIFF")


def _git_output(root: Path, *args: str) -> bytes:
    env = {key: value for key, value in os.environ.items() if key not in _GIT_ENV_DROPPED}
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False, env=env)
    if result.returncode != 0:
        command = next((arg for arg in args if not arg.startswith("-") and "=" not in arg), "")
        raise ValueError(f"git {command} failed: {result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout


def scan_diff(root: Path, revision: str) -> ScanReport:
    """Scan the lines added between ``revision`` and the working tree (tracked files only).

    The user's git configuration cannot change what is read: prefixes are forced to ``a/`` and ``b/``, rename
    detection, external diff tools and text conversion are off. A file git treats as binary (a ``-diff``
    attribute, or UTF-16 text) has no added lines to read, so its current content is scanned whole, and a
    real binary file is listed as skipped.
    """
    if revision.startswith("-"):
        raise ValueError("revision must not start with '-'")
    if ".." in revision:
        # A range compares two commits, but files git shows as binary are read from the working tree.
        raise ValueError(
            "scan --diff compares one revision with the working tree; a range such as A..B is not supported"
        )
    # Resolve to one commit: forms such as "HEAD^!" or "HEAD^-" name a range without "..", and git refuses them here.
    # The object is found first and peeled after, because a suffix on ":/message" would join the search pattern.
    try:
        found = _git_output(root, "rev-parse", "--verify", "--quiet", "--end-of-options", revision)
        commit = _git_output(
            root, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{found.decode('ascii').strip()}^{{commit}}"
        )
    except ValueError:
        raise ValueError(f"scan --diff needs one commit, and {revision!r} does not name one") from None
    revision = commit.decode("ascii").strip()
    # The top level as a path relative to ``root``: Git for Windows can print --show-toplevel as /c/...
    cdup = os.fsdecode(_git_output(root, "rev-parse", "--show-cdup").rstrip(b"\r\n"))
    top = root / cdup if cdup else root
    options = [
        "-c",
        "core.quotePath=false",
        "-c",
        "diff.relative=false",  # paths from the top level, wherever the scan starts
        "-c",
        "diff.interHunkContext=0",  # no context lines between added lines
        "diff",
        "--no-color",
        "--no-ext-diff",
        "--no-textconv",
        "--no-renames",
        "--src-prefix=a/",
        "--dst-prefix=b/",
    ]
    binary: list[str] = []
    # Deleted files are left out by git ("d"), so a listed file missing from disk is an error, not a deletion.
    for record in _git_output(top, *options, "--numstat", "-z", "--diff-filter=d", revision, "--").split(b"\0"):
        added, _, rest = record.partition(b"\t")
        removed, _, entry = rest.partition(b"\t")
        if added == b"-" and removed == b"-" and entry:
            binary.append(os.fsdecode(entry))
    output = _git_output(top, *options, "--unified=0", revision, "--")

    report = ScanReport()
    added_lines: dict[str, list[tuple[int, str]]] = {}
    path: str | None = None
    number = 0
    in_header = False  # file headers ("--- a/x", "+++ b/x") come between "diff --git" and the first hunk
    for raw in output.decode("utf-8", "replace").split("\n"):
        if raw.startswith("diff --git "):
            in_header, path = True, None
        elif in_header and raw.startswith("+++ "):
            path = _diff_path(raw[4:].rstrip("\t"))
            if path is not None:
                added_lines.setdefault(path, [])
        elif raw.startswith("@@"):
            in_header = False
            hunk = _HUNK.match(raw)
            number = int(hunk.group(1)) if hunk else 0
        elif not in_header and path is not None and raw.startswith("+"):
            added_lines[path].append((number, raw[1:]))
            number += 1
        elif not in_header and raw.startswith(" "):
            number += 1  # a context line (GIT_DIFF_OPTS can still ask for some) is in the new file too
    for name, lines in added_lines.items():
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
    for name in binary:
        file = top / name
        if file.is_symlink():
            report.skipped.append(name)  # a link holds only its target's name, and git stores no more
            continue
        if not file.is_file():
            report.missing.append(name)
            continue
        try:
            text = _read(file)
        except OSError:
            report.unreadable.append(name)
            continue
        if text is None:
            report.skipped.append(name)
            continue
        report.files.append(name)
        report.findings.extend(scan_text(text, name))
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
    missing: list[str] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "clean": not self.findings,
            "files_checked": len(self.files),
            "missing": self.missing,
            "unreadable": self.unreadable,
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


def _pin_text(path: Path, label: str, report: PinReport) -> str | None:
    try:
        return _read(path)
    except OSError:
        report.unreadable.append(label)
        return None


def scan_pins(paths: Iterable[Path]) -> PinReport:
    """Report unpinned GitHub Actions, package.json files without a lockfile and unpinned requirements."""
    report = PinReport()
    for given in paths:
        if not given.exists():
            report.missing.append(str(given))
            continue
        entries = _entries(given)
        names = {label for _, label in entries}
        for path, label in entries:
            name = Path(label).name
            if not path.is_file():
                continue
            if name.endswith((".yml", ".yaml")):
                text = _pin_text(path, label, report)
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
                text = _pin_text(path, label, report)
                if text is not None:
                    report.files.append(label)
                    report.findings.extend(_check_requirements(text, label))
    report.findings.sort(key=lambda f: (f.path, f.line))
    return report
