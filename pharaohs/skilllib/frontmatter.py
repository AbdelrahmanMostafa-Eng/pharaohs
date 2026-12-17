"""Small YAML-subset parser for SKILL.md front matter.

The repository intentionally keeps the runtime dependency-free. The supported
front matter is deliberately conservative: mappings, scalar values, and lists
of scalar values. Complex YAML can be introduced later behind an optional
adapter without changing the skill contract.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

_KEY_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_DOUBLE_QUOTED = re.compile(r'"(?:[^"\\\n]|\\.)*+"')


class FrontMatterError(ValueError):
    """Raised when a SKILL.md front matter block cannot be parsed."""


def _strip_comment(value: str) -> str:
    """Drop a YAML comment: a ``#`` that starts the value or follows whitespace, outside quotes."""
    quote = ""
    index = 0
    while index < len(value):
        char = value[index]
        if quote:
            if char == "\\" and quote == '"':
                index += 1
            elif char == quote:
                quote = ""
        elif char in "'\"" and value[:index].rstrip()[-1:] in ("", "[", ","):
            quote = char  # quotes open only at the start of a scalar or a flow-list item
        elif char == "#" and (index == 0 or value[index - 1] in " \t"):
            return value[:index].rstrip()
        index += 1
    return value.strip()


def _scalar(value: str) -> Any:
    value = _strip_comment(value.strip())
    if not value:
        return ""
    if value in {"null", "~"}:
        return None
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    if len(value) >= 2 and value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("''", "'")  # YAML single quotes: '' is an escaped quote, nothing else is
    if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
        decoded = None
        # Only one quoted string: Python would also accept '"a", "b"' (a tuple) and '"a" "b"' (joined to "ab").
        if _DOUBLE_QUOTED.fullmatch(value):
            try:
                decoded = ast.literal_eval(value)
            except (ValueError, SyntaxError):
                decoded = None
        # literal_eval accepts more than one string: '"a", "b"' would become a tuple.
        return decoded if isinstance(decoded, str) else value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part) for part in inner.split(",")]
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if re.fullmatch(r"-?(\d+\.\d*|\d*\.\d+)", value):
        return float(value)
    return value


def _next_content(lines: list[str], start: int, end: int) -> str | None:
    for index in range(start, end):
        if lines[index].strip() and not lines[index].lstrip().startswith("#"):
            return lines[index].strip()
    return None


def parse_raw_front_matter(text: str) -> tuple[dict[str, Any], str]:
    """Return ``(front_matter, markdown_body)`` exactly as written, in either layout."""
    # Split on CR LF, LF or a lone CR only: str.splitlines also breaks at U+2028, form feeds and similar,
    # which would rewrite a body that contains them.
    lines = re.split(r"\r\n|\r|\n", text.removeprefix("\ufeff"))
    if lines[-1] == "":
        lines.pop()
    if not lines or lines[0].strip() != "---":
        raise FrontMatterError("SKILL.md must begin with YAML front matter")

    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        raise FrontMatterError("front matter opening delimiter has no closing delimiter")

    metadata: dict[str, Any] = {}
    index = 1
    while index < end:
        line = lines[index]
        line_number = index + 1
        if not line.strip() or line.lstrip().startswith("#"):
            index += 1
            continue
        if line.startswith(" "):
            raise FrontMatterError(f"line {line_number}: unexpected indentation")
        if ":" not in line:
            raise FrontMatterError(f"line {line_number}: expected key: value")
        key, raw_value = line.split(":", 1)
        key = key.strip()
        value = _strip_comment(raw_value.strip())
        if not key or not _KEY_RE.fullmatch(key):
            raise FrontMatterError(f"line {line_number}: invalid metadata key")
        if key in metadata:
            raise FrontMatterError(f"line {line_number}: duplicate metadata key: {key}")
        if value:
            metadata[key] = _scalar(value)
            index += 1
            continue

        next_content = _next_content(lines, index + 1, end)
        if next_content and next_content.startswith("-"):
            metadata[key] = []
            index += 1
            while index < end:
                child = lines[index]
                if not child.strip() or child.lstrip().startswith("#"):
                    index += 1
                    continue
                if not child.startswith(" "):
                    break
                child_value = child.strip()
                if not child_value.startswith("-"):
                    raise FrontMatterError(f"line {index + 1}: expected list item")
                metadata[key].append(_scalar(child_value[1:].strip()))
                index += 1
            continue

        metadata[key] = {}
        index += 1
        while index < end:
            child = lines[index]
            if not child.strip() or child.lstrip().startswith("#"):
                index += 1
                continue
            if not child.startswith(" "):
                break
            child_value = child.strip()
            if ":" not in child_value or child_value.startswith("-"):
                raise FrontMatterError(f"line {index + 1}: expected nested key: value")
            child_key, child_raw = child_value.split(":", 1)
            child_key = child_key.strip()
            child_value = _strip_comment(child_raw.strip())
            if not child_key or not _KEY_RE.fullmatch(child_key):
                raise FrontMatterError(f"line {index + 1}: invalid nested metadata key")
            if child_key in metadata[key]:
                raise FrontMatterError(f"line {index + 1}: duplicate nested metadata key: {child_key}")
            metadata[key][child_key] = _scalar(child_value)
            index += 1

    body = "\n".join(lines[end + 1 :]).lstrip("\n")
    return metadata, body


# ---------------------------------------------------------------------------------------------- Agent Skills layout
#
# The Agent Skills specification allows six top-level keys; everything Pharaohs adds lives in ``metadata`` as strings
# (lists joined with ", ", nested maps as dotted keys, the display name as ``title``). ``parse_front_matter`` returns
# the internal shape for either layout, so every reader sees the same dictionary.

SPEC_KEYS = ("name", "description", "license", "compatibility", "metadata", "allowed-tools")
LIST_FIELDS = frozenset(
    {
        "domains",
        "capabilities",
        "keywords",
        "inputs",
        "outputs",
        "compatible_harnesses",
        "related_skills",
        "references",
        "aliases",
        "upholds",
    }
)
INTERNAL_ORDER = (
    "id",
    "name",
    "slug",
    "version",
    "status",
    "summary",
    "description",
    "domains",
    "capabilities",
    "skill_type",
    "keywords",
    "inputs",
    "outputs",
    "risk",
    "compatible_harnesses",
    "related_skills",
    "quality",
)
_SPEC_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def is_spec_layout(front_matter: dict[str, Any]) -> bool:
    return isinstance(front_matter.get("metadata"), dict) and set(front_matter) <= set(SPEC_KEYS)


def to_internal(front_matter: dict[str, Any]) -> dict[str, Any]:
    """The internal dictionary for a skill in the Agent Skills layout; any other layout is returned unchanged."""
    if not is_spec_layout(front_matter):
        return front_matter
    metadata: dict[str, Any] = front_matter["metadata"]
    found: dict[str, Any] = {"slug": front_matter.get("name"), "description": front_matter.get("description")}
    for key, value in metadata.items():
        if key == "title":
            found["name"] = value
        elif "." in key:
            parent, child = key.split(".", 1)
            found.setdefault(parent, {})[child] = value
        elif key in LIST_FIELDS:
            text = "" if value is None else str(value)
            found[key] = [item.strip() for item in text.split(",") if item.strip()]
        else:
            found[key] = value
    for key in ("license", "compatibility", "allowed-tools"):
        if key in front_matter:
            found[key] = front_matter[key]
    ordered = {key: found.pop(key) for key in INTERNAL_ORDER if key in found}
    return ordered | found


def _plain(value: str) -> str:
    """``value`` as a front matter scalar that reads back as the same string."""
    safe = (
        value
        and value == value.strip()
        and _scalar(value) == value
        and _strip_comment(value) == value
        and value[0] not in "'\"[{-&*!|>%@`"
    )
    return value if safe else json.dumps(value, ensure_ascii=False)


def render_spec(internal: dict[str, Any]) -> str:
    """The Agent Skills front matter block (with both ``---`` lines) for an internal dictionary."""
    lines = ["---", f"name: {_plain(str(internal['slug']))}", f"description: {_plain(str(internal['description']))}"]
    for key in ("license", "compatibility", "allowed-tools"):
        if key in internal:
            lines.append(f"{key}: {_plain(str(internal[key]))}")
    lines.append("metadata:")
    for key, value in internal.items():
        if key in {"slug", "description", "license", "compatibility", "allowed-tools"}:
            continue
        name = "title" if key == "name" else key
        if isinstance(value, dict):
            for child, item in value.items():
                lines.append(f"  {name}.{child}: {_plain(str(item))}")
        elif isinstance(value, list):
            if any(not isinstance(item, str) or "," in item for item in value):
                raise FrontMatterError(f"{key}: list items must be strings without commas")
            lines.append(f"  {name}: {_plain(', '.join(value))}")
        else:
            lines.append(f"  {name}: {_plain(str(value))}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def spec_problems(front_matter: dict[str, Any], directory: str) -> list[str]:
    """Ways a front matter block breaks the Agent Skills specification. Empty means it conforms."""
    problems = [f"unknown top-level key {key!r}" for key in front_matter if key not in SPEC_KEYS]
    name = front_matter.get("name")
    if not isinstance(name, str) or not _SPEC_NAME.fullmatch(name) or len(name) > 64:
        problems.append("name must be 1-64 lowercase letters, digits and single hyphens")
    elif name != directory:
        problems.append(f"name {name!r} must equal the directory name {directory!r}")
    description = front_matter.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        problems.append("description must be 1-1024 characters")
    compatibility = front_matter.get("compatibility")
    if compatibility is not None and (not isinstance(compatibility, str) or len(compatibility) > 500):
        problems.append("compatibility must be at most 500 characters")
    metadata = front_matter.get("metadata")
    if metadata is not None and (
        not isinstance(metadata, dict) or not all(isinstance(value, str) for value in metadata.values())
    ):
        problems.append("metadata values must be strings")
    return problems


def parse_front_matter(text: str) -> tuple[dict[str, Any], str]:
    """Return ``(metadata, markdown_body)`` from a SKILL.md document, in the internal shape for either layout."""
    raw, body = parse_raw_front_matter(text)
    return to_internal(raw), body


def read_raw_skill_file(path: str | Path) -> tuple[dict[str, Any], str]:
    return parse_raw_front_matter(Path(path).read_text(encoding="utf-8"))


def read_skill_file(path: str | Path) -> tuple[dict[str, Any], str]:
    path = Path(path)
    return parse_front_matter(path.read_text(encoding="utf-8"))
