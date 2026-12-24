"""Local additive policy for CLI clients. The built-in assessment is always retained."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import tempfile
import tomllib
from dataclasses import dataclass, replace
from importlib.resources import files
from pathlib import Path
from typing import Any

from .policy import Assessment, RiskLevel, Signal, controls_for_level
from .schema import validate_payload

SCHEMAS = files("pharaohs") / "resources" / "schemas"
MAX_BYTES = 1_048_576
WINDOWS = os.name == "nt"
TOKEN = re.compile(r"[^\s'\"(),;]+")
PACK_ID = re.compile(r"[a-z][a-z0-9-]{0,127}")


def _system_alias(path: Path) -> bool:
    """A link at the top of the filesystem that only the administrator could have made, such as macOS's /var,
    /tmp and /etc (links into /private). A planted link is never one of these."""
    if WINDOWS:  # every file reports owner 0 there, so ownership proves nothing
        return False
    try:
        return path.is_absolute() and path.parent == Path(path.anchor) and path.lstat().st_uid == 0
    except OSError:
        return False


def local_path(name: str) -> Path:
    if not name or name.replace("\\", "/").startswith("//") or "://" in name:
        raise ValueError("expected a local filesystem path")
    path = Path(name)
    for parent in (path, *path.parents):
        linked = parent.is_symlink() or getattr(parent, "is_junction", lambda: False)()
        if linked and not _system_alias(parent):
            raise ValueError(f"linked path is unsupported: {parent}")
    return path


def read_document(path: Path) -> str:
    with local_path(str(path)).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"input exceeds {MAX_BYTES} bytes: {path.name}")
    return data.decode("utf-8")


def schema(name: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))
    return result


def check(data: Any, name: str) -> dict[str, Any]:
    errors = validate_payload(data, schema(name))
    if errors or not isinstance(data, dict):
        raise ValueError(f"invalid {name}: " + ", ".join(errors[:4]))
    if "schema_version" in data and type(data["schema_version"]) is not int:
        raise ValueError("schema_version must be an integer")
    return data


def span(text: str, pattern: str) -> tuple[int, int] | None:
    if "*" in pattern or "?" in pattern:
        for token in TOKEN.finditer(text):
            if fnmatch.fnmatchcase(token.group().replace("\\", "/").lower(), pattern.lower()):
                return token.span()
        return None
    match = re.search(r"(?<!\w)" + re.escape(pattern) + r"(?!\w)", text, re.IGNORECASE)
    return match.span() if match else None


def builtin_packs() -> dict[str, dict[str, Any]]:
    packs = json.loads((SCHEMAS / "distributed-rule-packs.json").read_text(encoding="utf-8"))
    return {pack["id"]: pack for pack in packs}


def validate_pack(data: Any) -> dict[str, Any]:
    pack = check(data, "rule-pack")
    declarations = {item["id"] for item in pack["declarations"]}
    rules = {rule["id"] for rule in pack["rules"]}
    if len(declarations) != len(pack["declarations"]) or len(rules) != len(pack["rules"]):
        raise ValueError("duplicate declaration or rule ID")
    for rule in pack["rules"]:
        if not rule["declaration_ids"] or not set(rule["declaration_ids"]) <= declarations:
            raise ValueError("each pack rule must name its declarations")
    covered: set[str] = set()
    for case in pack["tests"]:
        matched = {r["id"] for r in pack["rules"] if span(case["task"], r["pattern"])}
        if matched != set(case["signals"]):
            raise ValueError(f"self-test failed in {pack['id']}")
        covered.update(matched)
    if covered != rules or not any(not case["signals"] for case in pack["tests"]):
        raise ValueError("pack needs a positive case for every rule and a negative case")
    return pack


def load_pack(path: Path) -> dict[str, Any]:
    return validate_pack(json.loads(read_document(path)))


def resolve_pack(name: str, root: Path) -> dict[str, Any]:
    if PACK_ID.fullmatch(name):
        builtins = builtin_packs()
        if name in builtins:
            return validate_pack(builtins[name])
        if not (root / name).exists():
            import difflib

            choices = difflib.get_close_matches(name, sorted(builtins), n=1)
            suggestion = f" Did you mean {choices[0]!r}?" if choices else ""
            raise ValueError(f"unknown pack {name!r}.{suggestion}")
    return load_pack(root / local_path(name))


@dataclass(frozen=True)
class ProjectPolicy:
    settings: dict[str, Any]
    rules: list[tuple[str, dict[str, Any]]]
    packs: tuple[str, ...]


def load_policy(path: Path, *, optional: bool = True) -> ProjectPolicy:
    path = local_path(str(path))
    data = check(tomllib.loads(read_document(path)), "project-policy") if path.exists() or not optional else {}
    rules = [(path.name, r) for r in data.get("rules", [])]
    for field in ("protected_paths", "protected_branches"):
        for index, pattern in enumerate(data.get(field, [])):
            rules.append((path.name, {"id": f"project.{field}.{index}", "pattern": pattern, "level": "high"}))
    enabled = local_path(str(path.parent / ".pharaohs" / "packs"))
    pack_list = [resolve_pack(name, path.parent) for name in data.get("packs", [])]
    pack_list.extend(load_pack(file) for file in sorted(enabled.glob("*.json")))
    names: set[str] = set()
    for pack in pack_list:
        name = pack["id"]
        if name in names:
            raise ValueError(f"pack enabled twice: {name}")
        names.add(name)
        for rule in pack["rules"]:
            rules.append((f"pack {name}", {**rule, "id": f"{name}.{rule['id']}"}))
    if len({r["id"] for _, r in rules}) != len(rules):
        raise ValueError("duplicate project signal ID")
    return ProjectPolicy(data, rules, tuple(sorted(names)))


def apply_policy(text: str, base: Assessment, policy: ProjectPolicy) -> Assessment:
    signals = list(base.signals)
    reasons = list(base.reasons)
    controls = list(base.required_controls)
    level = RiskLevel[base.risk_level.upper()]
    confirm = base.requires_confirmation
    for source, rule in policy.rules:
        found = span(text, rule["pattern"])
        if found is None:
            continue
        start, end = found
        level = max(level, RiskLevel[rule["level"].upper()])
        confirm |= bool(rule.get("confirm"))
        signals.append(
            Signal(
                rule["id"],
                source,
                rule["level"],
                found,
                text[start:end],
                declaration_ids=tuple(rule.get("declaration_ids", ())),
            )
        )
        reasons.append(f"{source}: {rule['id']} requires {rule['level']} risk or higher")
        controls.extend(rule.get("controls", ()))
    if len(signals) == len(base.signals):
        return base
    workflow = {RiskLevel.LOW: "lightweight", RiskLevel.MEDIUM: "standard"}.get(level, "high-assurance")
    return replace(
        base,
        risk_level=level.name.lower(),
        workflow=workflow,
        reasons=tuple(reasons),
        signals=tuple(signals),
        required_controls=tuple(dict.fromkeys((*controls_for_level(level), *controls))),
        requires_confirmation=confirm or level >= RiskLevel.HIGH,
    )


def set_pack(root: Path, name: str, enabled: bool) -> str:
    directory = local_path(str(root / ".pharaohs" / "packs"))
    if not enabled:
        if not PACK_ID.fullmatch(name):
            raise ValueError("disable takes an installed pack ID")
        local_path(str(directory / f"{name}.json")).unlink(missing_ok=True)
        return name
    pack = resolve_pack(name, root)
    target = local_path(str(directory / f"{pack['id']}.json"))
    if target.exists() and load_pack(target) != pack:
        raise ValueError("a different pack with this ID is installed")
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write((json.dumps(pack, sort_keys=True, indent=2) + "\n").encode())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        # Exclusive publication prevents two different writers from replacing each other's pack.
        try:
            os.link(temp, target)
        except FileExistsError:
            if load_pack(target) != pack:
                raise ValueError("a different pack with this ID is installed") from None
    finally:
        temp.unlink(missing_ok=True)
    return str(pack["id"])
