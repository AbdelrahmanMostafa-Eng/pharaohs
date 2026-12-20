"""Convert redacted local scan findings to SARIF 2.1.0."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote


def report(rows: list[dict[str, Any]], name: str) -> dict[str, Any]:
    rules = {}
    results = []
    for row in rows:
        identifier = row["rule"]
        message = row.get("description", row.get("message", identifier))
        rules[identifier] = {"id": identifier, "shortDescription": {"text": message}}
        path = Path(row["path"])
        uri = path.as_uri() if path.is_absolute() else quote(path.as_posix(), safe="/")
        results.append(
            {
                "ruleId": identifier,
                "level": "error" if row.get("severity") == "critical" else "warning",
                "message": {"text": message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri},
                            "region": {"startLine": row["line"], "startColumn": row.get("column", 1)},
                        }
                    }
                ],
            }
        )
    return {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [
            {
                "tool": {"driver": {"name": "Pharaohs " + name, "rules": [rules[key] for key in sorted(rules)]}},
                "columnKind": "unicodeCodePoints",
                "results": results,
            }
        ],
    }
