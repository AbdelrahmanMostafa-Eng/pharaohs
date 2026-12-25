"""Render one source into each agent harness's native files, and install or remove them without residue.

Every harness in ``resources/rosetta/capabilities.json`` gets an :class:`Adapter`. The base adapter renders the
canon skills into the harness's skills directory; subclasses add rules files, hooks and MCP configuration where the
harness supports them.

An install records files and opt-in configuration additions under ``.pharaohs/installs/``. It refuses paths
that leave the project through a symbolic link. Uninstall removes unchanged files and additions, and directories
the install created if they are empty.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import tempfile
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path, PurePosixPath
from typing import Any

from .. import rules
from ..schema import load_schema, validate_payload
from ..skilllib.frontmatter import read_skill_file
from . import hook_files, mcp_files

RESOURCES = files("pharaohs") / "resources"  # importlib.resources: works inside the zipapp too
DATA = RESOURCES / "rosetta" / "capabilities.json"
SCHEMA = RESOURCES / "schemas" / "harness-capabilities.schema.json"
CANON = Path("hieroglyphics") / "canon" / "canon.json"
RECORDS = Path(".pharaohs") / "installs"
RECORD_FORMAT = "pharaohs.install/v1"
CAPABILITY_FIELDS = (
    "skills_dir",
    "rules_file",
    "slash_commands",
    "hook_pre_tool",
    "hook_post_tool",
    "hook_stop",
    "mcp_client",
    "subagents",
    "plugin_install",
    "headless_mode",
)


# Skills directories a harness reads beyond its own, from its documentation. A harness that also reads the shared
# directory gets its canon skills there, so several installs in one project do not load each skill twice.
SHARED_SKILLS = ".agents/skills"
SKILLS_READ: dict[str, tuple[str, ...]] = {
    "gemini-cli": (".gemini/skills", ".agents/skills"),
    "qwen-code": (".qwen/skills", ".agents/skills"),
    "goose": (".agents/skills", ".goose/skills"),
    "copilot": (".github/skills", ".agents/skills", ".claude/skills"),
    "cline": (".cline/skills", ".claude/skills"),
    "cursor": (".cursor/skills", ".agents/skills"),
}


class AdapterError(Exception):
    """An adapter refused to act; nothing was changed."""


@dataclass(frozen=True)
class Harness:
    id: str
    name: str
    tier: str
    target_level: int
    status: str
    evidence: str
    sources: tuple[str, ...]
    binary: str | None
    config_env: str | None
    markers: tuple[str, ...]
    capabilities: dict[str, Any]
    unverified: tuple[str, ...]
    notes: str


@dataclass(frozen=True)
class RenderedFile:
    path: str  # POSIX path relative to the project root
    content: bytes
    optional: bool = False  # if another file is already there, leave it alone and report it instead of refusing
    append_toml: bool = False
    merge: str | None = None  # "append" or "json-key": merge into an existing file instead of writing it whole

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.content).hexdigest()


def load_harnesses(path: Path | Traversable = DATA) -> dict[str, Harness]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    findings = validate_payload(payload, load_schema(SCHEMA))
    if findings:
        raise AdapterError(f"{path.name} does not meet its schema: {findings[0]}")
    harnesses: dict[str, Harness] = {}
    for item in payload["harnesses"]:
        if item["id"] in harnesses:
            raise AdapterError(f"{path.name} lists {item['id']} twice")
        harnesses[item["id"]] = Harness(
            id=item["id"],
            name=item["name"],
            tier=item["tier"],
            target_level=item["target_level"],
            status=item["status"],
            evidence=item["evidence"],
            sources=tuple(item["sources"]),
            binary=item["binary"],
            config_env=item["config_env"],
            markers=tuple(item["markers"]),
            capabilities={name: item["capabilities"][name] for name in CAPABILITY_FIELDS},
            unverified=tuple(item["unverified"]),
            notes=item["notes"],
        )
    return harnesses


def canon_skills(root: Path) -> list[tuple[str, Path]]:
    """``(name, directory)`` for each canon skill, in canon order. ``name`` is the Agent Skills name."""
    manifest = root / CANON
    if not manifest.is_file():
        raise AdapterError(f"no canon at {CANON.as_posix()}; pass the Pharaohs repository as --root")
    skills: list[tuple[str, Path]] = []
    seen: set[str] = set()
    for entry in json.loads(manifest.read_text(encoding="utf-8"))["skills"]:
        domain, _, slug = entry["id"].partition(".")
        directory = root / "skills" / domain / slug
        skill = directory / "SKILL.md"
        if not skill.is_file() or read_skill_file(skill)[0].get("id") != entry["id"]:
            raise AdapterError(f"canon skill {entry['id']} is not at {skill.relative_to(root).as_posix()}")
        if directory.name in seen:
            raise AdapterError(f"two canon skills share the directory name {directory.name}")
        seen.add(directory.name)
        skills.append((directory.name, directory))
    return skills


def _inside(project: Path, relative: str) -> Path:
    """The target path, refusing one that a symbolic link would carry outside the project."""
    target = project / PurePosixPath(relative)
    base = project.resolve()
    if base != target.resolve() and base not in target.resolve().parents:
        raise AdapterError(f"{relative} resolves outside the project; refusing to write there")
    return target


def _read_record(path: Path) -> dict[str, Any]:
    """An install record as a dict, or ``AdapterError`` when it is a link, unreadable or not a record."""
    if path.is_symlink():
        raise AdapterError(f"{path} is a symbolic link, not an install record; refusing to follow it")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or not isinstance(record.get("files"), list):
            raise ValueError("not an object with a files list")
        dirs = record.get("dirs")
        if not isinstance(dirs, list) or not all(isinstance(item, str) for item in dirs):
            raise ValueError("no dirs list of strings")
        for entry in record.get("files", []):
            if not isinstance(entry.get("path"), str) or not isinstance(entry.get("sha256"), str):
                raise ValueError("a file entry lacks path or sha256")
            prefix = entry.get("prefix")
            if prefix is not None and (
                not isinstance(prefix, dict)
                or type(prefix.get("size")) is not int
                or prefix["size"] < 0
                or not isinstance(prefix.get("sha256"), str)
            ):
                raise ValueError("invalid config prefix")
    except (OSError, ValueError, AttributeError) as error:
        raise AdapterError(f"{path} is not a readable install record ({error}); remove it by hand") from None
    return record


def _write_record(project: Path, path: Path, record: dict[str, Any]) -> None:
    """Write an install record whole or not at all, never through a link or outside the project."""
    _inside(project, path.relative_to(project).as_posix())
    if path.is_symlink():
        raise AdapterError(f"{path} is a symbolic link, not an install record; refusing to write through it")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(record, indent=2) + "\n")
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


def _skip_jsonc_ws(text: str, index: int) -> int:
    length = len(text)
    while index < length:
        char = text[index]
        if char in " \t\r\n":
            index += 1
        elif text.startswith("//", index):
            newline = text.find("\n", index)
            index = length if newline < 0 else newline + 1
        elif text.startswith("/*", index):
            end = text.find("*/", index + 2)
            index = length if end < 0 else end + 2
        else:
            break
    return index


def _read_jsonc_string(text: str, index: int) -> int:
    index += 1
    length = len(text)
    while index < length:
        char = text[index]
        if char == "\\":
            index += 2
        elif char == '"':
            return index + 1
        else:
            index += 1
    return length


def _skip_jsonc_value(text: str, index: int) -> int:
    index = _skip_jsonc_ws(text, index)
    length = len(text)
    if index >= length:
        return length
    char = text[index]
    if char in "{[":
        closing = "}" if char == "{" else "]"
        depth = 0
        while index < length:
            current = text[index]
            if current == '"':
                index = _read_jsonc_string(text, index)
                continue
            if text.startswith("//", index):
                newline = text.find("\n", index)
                index = length if newline < 0 else newline + 1
                continue
            if text.startswith("/*", index):
                end = text.find("*/", index + 2)
                index = length if end < 0 else end + 2
                continue
            if current == char:
                depth += 1
            elif current == closing:
                depth -= 1
                if depth == 0:
                    return index + 1
            index += 1
        return length
    if char == '"':
        return _read_jsonc_string(text, index)
    while index < length and text[index] not in ",]} \t\r\n":
        index += 1
    return index


def _jsonc_top_level_key(text: str, key: str) -> tuple[int, int] | None:
    """The value span of a top-level key in a JSON/JSONC object, or ``None``."""
    index = _skip_jsonc_ws(text, 0)
    length = len(text)
    if index >= length or text[index] != "{":
        return None
    index += 1
    while index < length:
        index = _skip_jsonc_ws(text, index)
        if index >= length:
            return None
        if text[index] == "}":
            return None
        if text[index] == ",":
            index += 1
            continue
        if text[index] != '"':
            index += 1
            continue
        end = _read_jsonc_string(text, index)
        try:
            name = json.loads(text[index:end])
        except ValueError:
            return None
        index = _skip_jsonc_ws(text, end)
        if index < length and text[index] == ":":
            index = _skip_jsonc_ws(text, index + 1)
            if name == key:
                start = index
                return start, _skip_jsonc_value(text, index)
            index = _skip_jsonc_value(text, index)
            continue
        index = end
    return None


def _jsonc_object_bounds(text: str, start: int) -> tuple[int, int]:
    """The matching closing brace for the ``{`` at ``start``."""
    length = len(text)
    depth = 0
    index = start
    while index < length:
        char = text[index]
        if char == '"':
            index = _read_jsonc_string(text, index)
            continue
        if text.startswith("//", index):
            newline = text.find("\n", index)
            index = length if newline < 0 else newline + 1
            continue
        if text.startswith("/*", index):
            end = text.find("*/", index + 2)
            index = length if end < 0 else end + 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return start, index
        index += 1
    return start, length - 1


def _strip_jsonc(text: str) -> str:
    """Remove comments and trailing commas, respecting strings, so JSONC can be checked with json."""
    pieces: list[str] = []
    index, length = 0, len(text)
    in_string = False
    escaped = False
    while index < length:
        char = text[index]
        if in_string:
            pieces.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            pieces.append(char)
            index += 1
            continue
        if text.startswith("//", index):
            newline = text.find("\n", index)
            index = length if newline < 0 else newline + 1
            continue
        if text.startswith("/*", index):
            end = text.find("*/", index + 2)
            index = length if end < 0 else end + 2
            continue
        if char == ",":
            lookahead = _skip_jsonc_ws(text, index + 1)
            if lookahead < length and text[lookahead] in "}]":
                index += 1
                continue
        pieces.append(char)
        index += 1
    return "".join(pieces)


def _jsonc_loads(text: str) -> Any:
    return json.loads(_strip_jsonc(text))


def _jsonc_insert_key(text: str, parent: str, child: str, value_json: str) -> tuple[str, str]:
    """Insert ``"child": value`` into the top-level ``parent`` object, leaving every other byte alone."""
    span = _jsonc_top_level_key(text, parent)
    if span is None:
        root_start = _skip_jsonc_ws(text, 0)
        if root_start >= len(text) or text[root_start] != "{":
            snippet = f'{{\n  "{parent}": {{\n    "{child}": {value_json}\n  }}\n}}\n'
            return snippet, snippet
        root_close = text.rfind("}")
        index = root_close - 1
        while index > root_start and text[index] in " \t\r\n":
            index -= 1
        has_content = index > root_start
        entry = f'\n  "{parent}": {{\n    "{child}": {value_json}\n  }}'
        leading = "" if (not has_content or text[index] == ",") else ","
        snippet = leading + entry
        return text[:root_close] + snippet + text[root_close:], snippet
    start, _end = span
    if text[start] != "{":
        raise AdapterError(f"the {parent!r} section is not an object; refusing to merge into it")
    open_brace, close_brace = _jsonc_object_bounds(text, start)
    inner = text[open_brace + 1 : close_brace]
    stripped = inner.rstrip()
    has_content = bool(stripped) and not stripped.endswith(",")
    snippet = f'\n  "{child}": {value_json}'
    if has_content:
        snippet = "," + snippet
    return text[:close_brace] + snippet + text[close_brace:], snippet


def _plan_merge(project: Path, item: RenderedFile) -> tuple[dict[str, Any], bytes, list[str]]:
    """Work out a merge without writing it; return the record entry, the new bytes and new parent dirs."""
    target = _inside(project, item.path)
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise AdapterError(f"{item.path} is not a regular file; refusing to merge into it")
    existing = target.read_bytes() if target.is_file() else None
    text = existing.decode("utf-8") if existing is not None else ""
    content = item.content.decode("utf-8")
    created: list[str] = []
    if item.merge == "append":
        if content and content in text:
            raise AdapterError(f"{item.path} already contains the Pharaohs block; refusing to duplicate it")
        separator = ""
        if text and not text.endswith("\n"):
            separator = "\n"
        if text and not text.endswith("\n\n"):
            separator += "\n"
        inserted = separator + content if content.endswith("\n") else separator + content + "\n"
        merged = text + inserted
        if existing is None:
            missing = target.parent
            while not missing.exists():
                created.append(missing.relative_to(project).as_posix())
                missing = missing.parent
        record = {
            "path": item.path,
            "kind": "append",
            "original": _b64(existing) if existing is not None else None,
            "merged": _b64(merged.encode("utf-8")),
            "inserted": inserted,
        }
        return record, merged.encode("utf-8"), created
    if item.merge == "json-key":
        parent, child = "mcp", "pharaohs"
    elif item.merge == "json-mcp-server":
        parent, child = "mcpServers", "pharaohs"
    else:
        raise AdapterError(f"unknown merge strategy {item.merge!r} for {item.path}")
    data = _jsonc_loads(content)
    entry = data.get(parent, {}).get(child)
    if entry is None:
        raise AdapterError(f"the rendered config for {item.path} has no {parent}.{child} entry")
    value_json = json.dumps(entry, separators=(",", ":"), sort_keys=True)
    if existing is None:
        merged = content if content.endswith("\n") else content + "\n"
        missing = target.parent
        while not missing.exists():
            created.append(missing.relative_to(project).as_posix())
            missing = missing.parent
        record = {
            "path": item.path,
            "kind": item.merge,
            "original": None,
            "merged": _b64(merged.encode("utf-8")),
            "inserted": merged,
        }
        return record, merged.encode("utf-8"), created
    new_text, inserted = _jsonc_insert_key(text, parent, child, value_json)
    if _jsonc_loads(new_text).get(parent, {}).get(child) != entry:
        raise AdapterError(f"could not merge the Pharaohs entry into {item.path}")
    if _jsonc_loads(text).get(parent, {}).get(child) == entry:
        raise AdapterError(f"{item.path} already contains the Pharaohs entry; refusing to duplicate it")
    record = {
        "path": item.path,
        "kind": item.merge,
        "original": _b64(existing),
        "merged": _b64(new_text.encode("utf-8")),
        "inserted": inserted,
    }
    missing = target.parent
    while not missing.exists():
        created.append(missing.relative_to(project).as_posix())
        missing = missing.parent
    return record, new_text.encode("utf-8"), created


def _config_addition(target: Path, addition: bytes) -> tuple[bytes, bytes | None]:
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise AdapterError(f"{target.name} is not a regular config file")
    previous = target.read_bytes() if target.is_file() else None
    newline = b"\r\n" if previous and b"\r\n" in previous else b"\n"
    suffix = addition.replace(b"\n", newline)
    if previous:
        suffix = newline + suffix
    try:
        tomllib.loads(((previous or b"") + suffix).decode("utf-8"))
    except ValueError:
        raise AdapterError(f"{target.name} cannot accept mcp_servers.pharaohs; check for a conflicting table") from None
    return suffix, previous


@dataclass(frozen=True)
class InstallResult:
    written: list[str]
    skipped: list[str]  # optional files left alone because a file Pharaohs did not write was already there
    already: list[str] = field(default_factory=list)  # skills the harness already loads, identical, from elsewhere
    doubled: list[str] = field(default_factory=list)  # other installed harnesses that now load these skills twice


@dataclass
class Adapter:
    harness: Harness
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.harness.id

    def capabilities(self) -> dict[str, Any]:
        return dict(self.harness.capabilities)

    def detect(self, project: Path, environ: Mapping[str, str] | None = None) -> dict[str, Any]:
        """What is present, read without opening any configuration file."""
        environ = os.environ if environ is None else environ
        binary = self.harness.binary
        variable = self.harness.config_env
        return {
            "binary": shutil.which(binary) if binary else None,
            "project": [marker for marker in self.harness.markers if (project / PurePosixPath(marker)).exists()],
            "config_dir": environ.get(variable) if variable else None,
        }

    def render(self, root: Path, *, hooks: bool = False, mcp: bool = False) -> list[RenderedFile]:
        """The files this harness gets, from the canon and rules in ``root``; optionally its hook and MCP files."""
        extra = (self.render_hooks() if hooks else []) + (self.render_mcp() if mcp else [])
        return self.render_rules(root) + self.render_skills(root) + extra

    def render_mcp(self, python: str | None = None) -> list[RenderedFile]:
        """MCP files Pharaohs can install, including Codex's opt-in project TOML addition."""
        if self.id not in mcp_files.CONFIGS:
            return []
        python = python or mcp_files.DEFAULT_PYTHON
        if self.id in {"kilo-code", "copilot"}:
            return [
                RenderedFile(
                    item.path,
                    item.text.encode("utf-8"),
                    optional=True,
                    merge="json-mcp-server" if self.id == "copilot" else "json-key",
                )
                for item in mcp_files.configs(self.id, python)
                if item.scope == "merge"
            ]
        return [
            RenderedFile(item.path, item.text.encode("utf-8"), optional=True, append_toml=item.scope == "append")
            for item in mcp_files.configs(self.id, python)
            if item.scope in {"file", "append"}
        ]

    def render_hooks(self, python: str | None = None) -> list[RenderedFile]:
        """Hook files the harness reads for hooks alone; never a settings file another tool owns."""
        if self.id not in hook_files.CONFIGS:
            return []
        python = python or hook_files.DEFAULT_PYTHON
        return [
            RenderedFile(item.path, (json.dumps(item.data, indent=2) + "\n").encode("utf-8"), optional=True)
            for item in hook_files.configs(self.id, python)
            if item.scope == "file"
        ]

    def render_rules(self, root: Path) -> list[RenderedFile]:
        """The rules text in the harness's rules file; Claude Code's ``CLAUDE.md`` imports ``AGENTS.md``."""
        rules_file = self.harness.capabilities["rules_file"]
        if not rules_file:
            return []
        text = rules.render(root).encode("utf-8")
        if self.id == "copilot":
            text = b"<!-- BEGIN PHARAOHS MANAGED RULES -->\n" + text + b"<!-- END PHARAOHS MANAGED RULES -->\n"
        if rules_file == "CLAUDE.md":
            return [
                RenderedFile("AGENTS.md", text, optional=True),
                RenderedFile("CLAUDE.md", rules.CLAUDE_MD.encode("utf-8"), optional=True),
            ]
        if self.id in {"kilo-code", "copilot"}:
            return [RenderedFile(rules_file, text, optional=True, merge="append")]
        return [RenderedFile(rules_file, text, optional=True)]

    def skills_target(self) -> str | None:
        """Where the canon skills go: the shared directory when the harness reads it, else its own."""
        if SHARED_SKILLS in SKILLS_READ.get(self.id, ()):
            return SHARED_SKILLS
        own = self.harness.capabilities["skills_dir"]
        return str(own) if own else None

    def _loaded_elsewhere(self, project: Path, files: list[RenderedFile]) -> dict[str, str]:
        """Skills the harness already reads, every file identical, from another of its skills directories.

        Maps the skill name to the directory that holds the copy.
        """
        target = self.skills_target()
        others = [d for d in SKILLS_READ.get(self.id, ()) if d != target]
        if not target or not others:
            return {}
        skills: dict[str, list[RenderedFile]] = {}
        for item in files:
            if item.path.startswith(f"{target}/"):
                skills.setdefault(item.path[len(target) + 1 :].split("/")[0], []).append(item)
        found: dict[str, str] = {}
        for name, items in skills.items():
            for directory in others:
                copies = [project / PurePosixPath(directory) / item.path[len(target) + 1 :] for item in items]
                if all(
                    copy.is_file() and not copy.is_symlink() and _digest(copy) == item.sha256
                    for copy, item in zip(copies, items, strict=True)
                ):
                    found[name] = directory
                    break
        return found

    def _doubled(self, project: Path, files: list[RenderedFile]) -> list[str]:
        """Other installed harnesses that read this harness's skills directory and already hold the same skills."""
        target = self.skills_target()
        if not target:
            return []
        mine = {item.path[len(target) + 1 :]: item.sha256 for item in files if item.path.startswith(f"{target}/")}
        records = project / RECORDS
        doubled: list[str] = []
        for path in sorted(records.glob("*.json")) if records.is_dir() and mine else []:
            agent = path.stem
            reads = SKILLS_READ.get(agent, ())
            if agent == self.id or target not in reads:
                continue
            for entry in _read_record(path)["files"]:
                directory = next((d for d in reads if d != target and entry["path"].startswith(f"{d}/")), None)
                if directory and mine.get(entry["path"][len(directory) + 1 :]) == entry["sha256"]:
                    doubled.append(agent)
                    break
        return doubled

    def render_skills(self, root: Path) -> list[RenderedFile]:
        """The canon skills, byte for byte, in the harness's skills directory."""
        skills_dir = self.skills_target()
        if not skills_dir:
            return []
        files: list[RenderedFile] = []
        for name, directory in canon_skills(root):
            for path in sorted(directory.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:
                    relative = path.relative_to(directory).as_posix()
                    files.append(RenderedFile(f"{skills_dir}/{name}/{relative}", path.read_bytes()))
        return files

    def write(self, root: Path, output: Path) -> list[str]:
        """Write the rendered files under ``output`` (an export, not an install: no record, no checks)."""
        written: list[str] = []
        for item in self.render(root):
            target = output / PurePosixPath(item.path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(item.content)
            written.append(item.path)
        return written

    def _record_path(self, project: Path) -> Path:
        return project / RECORDS / f"{self.id}.json"

    def _others(self, project: Path) -> dict[str, str]:
        """Files recorded by other harnesses' installs in this project: path to SHA-256."""
        owned: dict[str, str] = {}
        records = project / RECORDS
        for record in sorted(records.glob("*.json")) if records.is_dir() else []:
            if record.stem != self.id:
                for entry in _read_record(record).get("files", []):
                    owned[entry["path"]] = entry["sha256"]
        return owned

    def install(self, root: Path, project: Path, *, hooks: bool = False, mcp: bool = False) -> InstallResult:
        """Write the rendered files into ``project``. Checks everything before writing anything."""
        record_path = self._record_path(project)
        if record_path.is_symlink():
            raise AdapterError(f"{record_path} is a symbolic link, not an install record; refusing to follow it")
        if record_path.exists():
            installed = self._record(project)
            if self.id == "codex":
                options = {"hooks": hooks, "mcp": mcp}
                if installed.get("options") == options and all(check["ok"] for check in self.doctor(project)):
                    return InstallResult([], [])
                raise AdapterError(f"{self.id} is already installed in {project}; uninstall it first")
            if self._record_intact(project, installed):
                paths = [entry["path"] for entry in installed["files"]] + [
                    merge["path"] for merge in installed.get("merges", [])
                ]
                return InstallResult([], [], sorted(paths), [])
            raise AdapterError(f"{self.id} is already installed in {project} with changed files; uninstall it first")
        files = self.render(root, hooks=hooks, mcp=mcp)
        merge_items = [item for item in files if item.merge]
        files = [item for item in files if not item.merge]
        doubled = self._doubled(project, files)
        loaded = self._loaded_elsewhere(project, files)
        already = sorted(loaded)
        others = self._others(project)
        shared: list[RenderedFile] = []
        if loaded:
            skills_dir = self.skills_target() or ""
            kept_files: list[RenderedFile] = []
            for item in files:
                name = (
                    item.path[len(f"{skills_dir}/") :].split("/")[0] if item.path.startswith(f"{skills_dir}/") else None
                )
                if name not in loaded:
                    kept_files.append(item)
                    continue
                # Read from the other copy. When another install recorded it, share it, so uninstalling that
                # install leaves it in place for this harness; a copy Pharaohs did not write stays the owner's.
                copy_path = f"{loaded[name]}/{item.path[len(skills_dir) + 1 :]}"
                if others.get(copy_path) == item.sha256:
                    shared.append(RenderedFile(copy_path, item.content))
            files = kept_files
        to_write: list[tuple[RenderedFile, Path, bytes | None]] = []
        skipped: list[str] = []
        for item in files:
            target = _inside(project, item.path)
            if item.append_toml:
                suffix, previous = _config_addition(target, item.content)
                to_write.append((RenderedFile(item.path, suffix), target, previous))
                continue
            if target.exists() or target.is_symlink():
                same = target.is_file() and not target.is_symlink() and _digest(target) == item.sha256
                if same and others.get(item.path) == item.sha256:
                    shared.append(item)  # written, identically, by another harness's install
                    continue
                if item.optional:
                    skipped.append(item.path)
                    continue
                raise AdapterError(f"{item.path} exists and was not written by Pharaohs; refusing to change it")
            to_write.append((item, target, None))
        planned = [(item, _plan_merge(project, item)) for item in merge_items]
        _inside(project, RECORDS.as_posix())
        created: list[str] = []
        for target in [record_path, *(target for _, target, _ in to_write)]:
            parent = target.parent
            missing: list[Path] = []
            while not parent.exists():
                missing.append(parent)
                parent = parent.parent
            created.extend(path.relative_to(project).as_posix() for path in missing)
        for _, (_record, _content, dirs) in planned:
            created.extend(dirs)
        entries: list[dict[str, Any]] = [{"path": item.path, "sha256": item.sha256} for item in shared]
        for item, _, previous in to_write:
            entry: dict[str, Any] = {
                "path": item.path,
                "sha256": hashlib.sha256((previous or b"") + item.content).hexdigest(),
            }
            if previous is not None:
                entry["prefix"] = {"size": len(previous), "sha256": hashlib.sha256(previous).hexdigest()}
            entries.append(entry)
        record: dict[str, Any] = {
            "format": RECORD_FORMAT,
            "agent": self.id,
            "files": entries,
            "dirs": sorted(set(created), key=lambda path: (-path.count("/"), path)),
            "tracks_record_dirs": True,
        }
        if planned:
            record["merges"] = [entry for _, (entry, _, _) in planned]
        if self.id == "codex":
            record["options"] = {"hooks": hooks, "mcp": mcp}
        _write_record(project, record_path, record)
        for item, target, previous in to_write:  # record first, so an interrupted install can be uninstalled
            target.parent.mkdir(parents=True, exist_ok=True)
            if previous is None:
                target.write_bytes(item.content)
                continue
            with target.open("r+b") as stream:
                if stream.read() != previous:
                    raise AdapterError(f"{item.path} changed while installing Pharaohs")
                try:
                    stream.write(item.content)
                    stream.flush()
                except OSError:
                    stream.truncate(len(previous))
                    raise
        for item, (_entry, content, _dirs) in planned:
            target = _inside(project, item.path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        written = [item.path for item, _, _ in to_write] + [item.path for item in merge_items]
        return InstallResult(written, skipped, already, doubled)

    def _record_intact(self, project: Path, record: dict[str, Any]) -> bool:
        for entry in record.get("files", []):
            target = _inside(project, entry["path"])
            if not target.is_file() or target.is_symlink() or _digest(target) != entry["sha256"]:
                return False
        for merge in record.get("merges", []):
            target = _inside(project, merge["path"])
            current = target.read_bytes() if target.is_file() and not target.is_symlink() else None
            if current != _unb64(merge["merged"]):
                return False
        return True

    def _record(self, project: Path) -> dict[str, Any]:
        path = self._record_path(project)
        if not path.is_file() and not path.is_symlink():
            raise AdapterError(f"{self.id} is not installed in {project}")
        record = _read_record(path)
        if record.get("format") != RECORD_FORMAT or record.get("agent") != self.id:
            raise AdapterError(f"{path} is not a {self.id} install record")
        return record

    def uninstall(self, project: Path) -> tuple[list[str], list[str]]:
        """Remove what the install wrote. Returns ``(removed, kept)``; an edited file is kept.

        A file Pharaohs merged into a user's own file is restored byte for byte when it is unchanged, and the
        inserted Pharaohs block or key is removed when the user edited the file around it. Uninstalling an
        uninstalled project is a no-op, so a second run never errors.
        """
        record_path = self._record_path(project)
        if not record_path.exists() and not record_path.is_symlink():
            return [], []
        record = self._record(project)
        merges = record.get("merges", [])
        merge_paths = {merge["path"] for merge in merges}
        removed: list[str] = []
        kept: list[str] = []
        for merge in merges:
            target = _inside(project, merge["path"])
            current = target.read_bytes() if target.is_file() and not target.is_symlink() else None
            original = _unb64(merge["original"]) if merge.get("original") is not None else None
            merged = _unb64(merge["merged"])
            inserted = merge.get("inserted", "").encode("utf-8")
            if current == merged:
                if original is None:
                    if target.exists():
                        target.unlink()
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(original)
                removed.append(merge["path"])
            elif current is None and original is not None:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(original)
                removed.append(merge["path"])
            elif current is not None and inserted and inserted in current:
                remaining = current.replace(inserted, b"", 1)
                if original is None and not remaining.strip():
                    target.unlink()
                else:
                    target.write_bytes(remaining)
                removed.append(merge["path"])
            else:
                kept.append(merge["path"])
        others = self._others(project)
        for entry in record["files"]:
            if entry["path"] in merge_paths:
                continue
            target = _inside(project, entry["path"])
            if entry["path"] in others or not target.is_file():
                continue  # another install still uses it, or it is already gone
            prefix = entry.get("prefix")
            if target.is_symlink():
                kept.append(entry["path"])
            elif prefix is not None:
                with target.open("r+b") as stream:
                    content = stream.read()
                    if hashlib.sha256(content).hexdigest() == entry["sha256"]:
                        stream.truncate(prefix["size"])
                        removed.append(entry["path"])
                    elif len(content) != prefix["size"] or hashlib.sha256(content).hexdigest() != prefix["sha256"]:
                        kept.append(entry["path"])
            elif _digest(target) == entry["sha256"]:
                target.unlink()
                removed.append(entry["path"])
            else:
                kept.append(entry["path"])
        if kept:
            _write_record(
                project,
                record_path,
                {
                    **record,
                    "files": [entry for entry in record["files"] if entry["path"] in kept],
                    "merges": [merge for merge in merges if merge["path"] in kept],
                },
            )
        else:
            record_path.unlink()
        leftover: list[str] = []
        for directory in record["dirs"]:
            path = project / PurePosixPath(directory)
            if path.is_dir() and not path.is_symlink() and not any(path.iterdir()):
                path.rmdir()
            elif path.is_dir():
                leftover.append(directory)
        self._hand_over(project, leftover)
        for directory in () if record.get("tracks_record_dirs") else (RECORDS, RECORDS.parent):
            path = project / directory
            if path.is_dir() and not path.is_symlink() and not any(path.iterdir()):
                path.rmdir()
        return removed, sorted(kept)

    def _hand_over(self, project: Path, directories: list[str]) -> None:
        """Give directories this install created, still holding another install's files, to that install."""
        records = project / RECORDS
        for path in sorted(records.glob("*.json")) if records.is_dir() and directories else []:
            if path.stem == self.id:
                continue
            other = _read_record(path)
            owned = [
                path.relative_to(project).as_posix(),
                *(entry["path"] for entry in other["files"]),
                *(merge["path"] for merge in other.get("merges", [])),
            ]
            mine = [d for d in directories if any(file.startswith(d + "/") for file in owned)]
            if mine:
                dirs = sorted(set(other.get("dirs", [])) | set(mine), key=lambda d: (-d.count("/"), d))
                other["dirs"] = dirs
                _write_record(project, path, other)
                directories = [d for d in directories if d not in mine]

    def doctor(self, project: Path) -> list[dict[str, Any]]:
        """Checks of one harness in one project: the install record and each file it lists."""
        detected = self.detect(project)
        checks: list[dict[str, Any]] = [
            {"name": "binary", "ok": True, "detail": detected["binary"] or "not found on PATH (not required)"},
        ]
        try:
            record = self._record(project)
        except AdapterError as error:
            checks.append({"name": "installed", "ok": False, "detail": str(error)})
            return checks
        checks.append(
            {
                "name": "installed",
                "ok": True,
                "detail": f"{len(record['files'])} file(s) recorded, {len(record.get('merges', []))} merged",
            }
        )
        missing = [entry["path"] for entry in record["files"] if not (project / PurePosixPath(entry["path"])).is_file()]
        edited = [
            entry["path"]
            for entry in record["files"]
            if entry["path"] not in missing and _digest(project / PurePosixPath(entry["path"])) != entry["sha256"]
        ]
        checks.append({"name": "files-present", "ok": not missing, "detail": ", ".join(missing) or "all present"})
        checks.append({"name": "files-unchanged", "ok": not edited, "detail": ", ".join(edited) or "all unchanged"})
        merges = record.get("merges", [])
        if merges:
            broken = []
            for merge in merges:
                target = _inside(project, merge["path"])
                current = target.read_bytes() if target.is_file() and not target.is_symlink() else None
                if current != _unb64(merge["merged"]):
                    broken.append(merge["path"])
            checks.append(
                {"name": "merges", "ok": not broken, "detail": ", ".join(broken) or "all merged files intact"}
            )
        return checks


def registry(path: Path | Traversable = DATA) -> dict[str, Adapter]:
    """One adapter per harness, sorted by ID."""
    return {key: Adapter(harness) for key, harness in sorted(load_harnesses(path).items())}
