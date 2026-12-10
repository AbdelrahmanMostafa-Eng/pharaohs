"""Curated, validated skill packs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_packs(root: str | Path) -> dict[str, Any]:
    path = Path(root) / "packs" / "packs.json"
    if not path.exists():
        return {}
    payload: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return payload


def validate_packs(root: str | Path, skill_ids: set[str]) -> list[str]:
    packs = load_packs(root)
    errors = []
    for name, pack in packs.items():
        if not isinstance(pack, dict) or not pack.get("description") or not isinstance(pack.get("skills"), list):
            errors.append(f"{name}: pack requires description and skills")
            continue
        for skill in pack["skills"]:
            if skill not in skill_ids:
                errors.append(f"{name}: unknown skill {skill}")
    return errors
