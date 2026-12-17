"""Small, dependency-free checks for the repository's JSON Schema contracts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def load_schema(path: str | Path) -> dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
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


def validate_payload(payload: Any, schema: dict[str, Any], *, path: str = "$") -> list[str]:
    """Validate the useful subset of JSON Schema used by project contracts."""
    findings: list[str] = []
    expected_type = schema.get("type")
    if isinstance(expected_type, list):
        # A union such as ["string", "null"]: valid when any one member type is.
        if all(validate_payload(payload, {"type": member}, path=path) for member in expected_type):
            return [f"{path} must be one of the types {expected_type}"]
        expected_type = next(t for t in expected_type if not validate_payload(payload, {"type": t}, path=path))
    if expected_type == "null" and payload is not None:
        findings.append(f"{path} must be null")
    if expected_type == "object":
        if not isinstance(payload, dict):
            return [f"{path} must be an object"]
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
    elif expected_type == "array":
        if not isinstance(payload, list):
            findings.append(f"{path} must be an array")
        else:
            minimum = schema.get("minItems")
            if isinstance(minimum, int) and len(payload) < minimum:
                findings.append(f"{path} must contain at least {minimum} item(s)")
            maximum = schema.get("maxItems")
            if isinstance(maximum, int) and len(payload) > maximum:
                findings.append(f"{path} must contain at most {maximum} item(s)")
            if schema.get("uniqueItems") is True:
                seen = [json.dumps(item, sort_keys=True) for item in payload]
                if len(seen) != len(set(seen)):
                    findings.append(f"{path} must not repeat an item")
            item_schema = schema.get("items")
            if isinstance(item_schema, dict):
                for index, item in enumerate(payload):
                    findings.extend(validate_payload(item, item_schema, path=f"{path}[{index}]"))
    elif expected_type == "string" and not isinstance(payload, str):
        findings.append(f"{path} must be a string")
    elif expected_type == "boolean" and not isinstance(payload, bool):
        findings.append(f"{path} must be a boolean")
    elif expected_type == "integer" and (isinstance(payload, bool) or not isinstance(payload, int)):
        findings.append(f"{path} must be an integer")
    if "const" in schema and payload != schema["const"]:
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
    if isinstance(enum, list) and payload not in enum:
        findings.append(f"{path} must be one of {enum}")
    if isinstance(payload, str) and isinstance(schema.get("minLength"), int) and len(payload) < schema["minLength"]:
        findings.append(f"{path} must contain at least {schema['minLength']} character(s)")
    if isinstance(payload, str) and isinstance(schema.get("maxLength"), int) and len(payload) > schema["maxLength"]:
        findings.append(f"{path} must contain at most {schema['maxLength']} character(s)")
    return findings
