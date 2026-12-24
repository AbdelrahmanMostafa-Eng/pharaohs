"""Which declarations a signal cites.

The index is generated from ``hieroglyphics/declarations/declarations.json`` by ``pharaohs declarations build`` and
ships next to this module, so the engine (and the site's vendored copy of ``pharaohs/policy/``) needs nothing else.
A declaration cites a signal when it lists the signal's rule and, if it gives one, its ``when`` pattern matches the
normalized (casefolded) prompt. Citing never changes a level.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from functools import lru_cache
from importlib.resources import files

from .model import Assessment

INDEX_PATH = files(__name__.rpartition(".")[0]) / "declarations_index.json"  # importlib.resources: zipapp-safe


@lru_cache(maxsize=1)
def _index() -> dict[str, tuple[tuple[str, re.Pattern[str] | None], ...]]:
    try:
        payload = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    by_rule: dict[str, list[tuple[str, re.Pattern[str] | None]]] = {}
    for entry in payload["declarations"]:
        for detect in entry["detects"]:
            when = detect.get("when")
            by_rule.setdefault(detect["rule"], []).append((entry["id"], re.compile(when) if when else None))
    return {rule: tuple(items) for rule, items in by_rule.items()}


def cite(result: Assessment, text: str) -> Assessment:
    """Attach the declaration IDs each signal upholds; ``text`` is the normalized prompt."""
    index = _index()
    if not index or not result.signals:
        return result
    seen: dict[re.Pattern[str], bool] = {}  # each pattern runs once per prompt, not once per signal

    def holds(when: re.Pattern[str] | None) -> bool:
        if when is None:
            return True
        if when not in seen:
            seen[when] = when.search(text) is not None
        return seen[when]

    signals = []
    for signal in result.signals:
        ids = sorted({decl for decl, when in index.get(signal.id, ()) if holds(when)})
        signals.append(replace(signal, declaration_ids=tuple(ids)) if ids else signal)
    return replace(result, signals=tuple(signals))
