"""Small, dependency-free checks for the repository's JSON Schema contracts."""

from __future__ import annotations

import json
import re
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any


def load_schema(path: str | Path | Traversable) -> dict[str, Any]:
    source = Path(path) if isinstance(path, str) else path
    payload = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("schema must be a JSON object")
    return payload


def validate_schema_document(payload: dict[str, Any]) -> list[str]:
    findings: list[str] = []
    for field in ("$schema", "$id", "title", "type", "required", "properties"):
        if field not in payload:
            findings.append(f"schema missing {field}")
    if payload.get("type") != "object":
        findings.append("schema root type must be object")
    required = payload.get("required", [])
    properties = payload.get("properties", {})
    if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
        findings.append("schema required must be a list of strings")
    if not isinstance(properties, dict):
        findings.append("schema properties must be an object")
    elif isinstance(required, list):
        missing = sorted(set(required) - properties.keys())
        if missing:
            findings.append(f"schema required fields missing from properties: {', '.join(missing)}")
    return findings


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _same(left: Any, right: Any) -> bool:
    """JSON equality: 1 equals 1.0, but true never equals 1."""
    if _number(left) and _number(right):
        return bool(left == right)
    if type(left) is not type(right):
        return False
    if isinstance(left, list):
        return len(left) == len(right) and all(_same(a, b) for a, b in zip(left, right, strict=True))
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same(left[key], right[key]) for key in left)
    return bool(left == right)


_TYPES: dict[str, Any] = {
    "null": lambda value: value is None,
    "object": lambda value: isinstance(value, dict),
    "array": lambda value: isinstance(value, list),
    "string": lambda value: isinstance(value, str),
    "boolean": lambda value: isinstance(value, bool),
    "number": _number,
    # Stricter than JSON Schema on purpose: 3.0 is not an integer here, as in the ledger verifiers.
    "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
}


def validate_payload(payload: Any, schema: dict[str, Any], *, path: str = "$") -> list[str]:
    """Validate the useful subset of JSON Schema used by project contracts.

    As in JSON Schema, keywords for objects, arrays and strings apply only to values of that type,
    whether or not the schema names a type.
    """
    findings: list[str] = []
    expected_type = schema.get("type")
    if isinstance(expected_type, list):
        # A union such as ["string", "null"]: valid when any one member type is.
        unknown = [member for member in expected_type if member not in _TYPES]
        if unknown:
            return [f"{path} uses unsupported type {unknown[0]!r}"]
        if not any(_TYPES[member](payload) for member in expected_type):
            return [f"{path} must be one of the types {expected_type}"]
    elif isinstance(expected_type, str):
        check = _TYPES.get(expected_type)
        if check is None:
            return [f"{path} uses unsupported type {expected_type!r}"]
        if not check(payload):
            article = "an" if expected_type[0] in "aeiou" else "a"
            return [f"{path} must be null" if expected_type == "null" else f"{path} must be {article} {expected_type}"]
    if isinstance(payload, dict):
        required = schema.get("required", [])
        for field in required:
            if field not in payload:
                findings.append(f"{path}.{field} is required")
        if schema.get("additionalProperties") is False:
            allowed = set(schema.get("properties", {}))
            for field in sorted(set(payload) - allowed):
                findings.append(f"{path}.{field} is not allowed")
        for field, field_schema in schema.get("properties", {}).items():
            if field in payload and isinstance(field_schema, dict):
                findings.extend(validate_payload(payload[field], field_schema, path=f"{path}.{field}"))
        least = schema.get("minProperties")
        if isinstance(least, int) and len(payload) < least:
            findings.append(f"{path} must have at least {least} member(s)")
    elif isinstance(payload, list):
        minimum = schema.get("minItems")
        if isinstance(minimum, int) and len(payload) < minimum:
            findings.append(f"{path} must contain at least {minimum} item(s)")
        maximum = schema.get("maxItems")
        if isinstance(maximum, int) and len(payload) > maximum:
            findings.append(f"{path} must contain at most {maximum} item(s)")
        if schema.get("uniqueItems") is True and any(
            _same(payload[i], payload[j]) for i in range(len(payload)) for j in range(i + 1, len(payload))
        ):
            findings.append(f"{path} must not repeat an item")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(payload):
                findings.extend(validate_payload(item, item_schema, path=f"{path}[{index}]"))
    if "const" in schema and not _same(payload, schema["const"]):
        findings.append(f"{path} must equal {schema['const']!r}")
    minimum_value = schema.get("minimum")
    if (
        isinstance(minimum_value, (int, float))
        and isinstance(payload, (int, float))
        and not isinstance(payload, bool)
        and payload < minimum_value
    ):
        findings.append(f"{path} must be at least {minimum_value}")
    maximum_value = schema.get("maximum")
    if (
        isinstance(maximum_value, (int, float))
        and isinstance(payload, (int, float))
        and not isinstance(payload, bool)
        and payload > maximum_value
    ):
        findings.append(f"{path} must be at most {maximum_value}")
    for part in schema.get("allOf", []):
        if isinstance(part, dict):
            findings.extend(validate_payload(payload, part, path=path))
    condition = schema.get("if")
    if isinstance(condition, dict):
        branch = schema.get("then") if not validate_payload(payload, condition, path=path) else schema.get("else")
        if isinstance(branch, dict):
            findings.extend(validate_payload(payload, branch, path=path))
    pattern = schema.get("pattern")
    if isinstance(pattern, str) and isinstance(payload, str) and re.search(pattern, payload) is None:
        findings.append(f"{path} must match pattern {pattern!r}")
    enum = schema.get("enum")
    if isinstance(enum, list) and not any(_same(payload, option) for option in enum):
        findings.append(f"{path} must be one of {enum}")
    if isinstance(payload, str) and isinstance(schema.get("minLength"), int) and len(payload) < schema["minLength"]:
        findings.append(f"{path} must contain at least {schema['minLength']} character(s)")
    if isinstance(payload, str) and isinstance(schema.get("maxLength"), int) and len(payload) > schema["maxLength"]:
        findings.append(f"{path} must contain at most {schema['maxLength']} character(s)")
    return findings
