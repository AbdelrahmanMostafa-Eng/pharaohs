"""Generate the deterministic CycloneDX inventory for Pharaohs."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any


def inventory(root: Path) -> dict[str, Any]:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    if data.get("dependencies"):
        raise ValueError("runtime dependencies require an updated inventory")
    ref = f"pkg:pypi/{data['name']}@{data['version']}"
    component = {
        "bom-ref": ref,
        "type": "application",
        "name": data["name"],
        "version": data["version"],
        "purl": ref,
        "licenses": [{"license": {"id": data["license"]}}],
    }
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {"component": component},
        "components": [],
        "dependencies": [{"ref": ref, "dependsOn": []}],
    }


if __name__ == "__main__":
    print(json.dumps(inventory(Path(__file__).resolve().parents[1]), sort_keys=True, indent=2))
