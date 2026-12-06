"""The one list of controls each risk level requires.

``aegisforge.governance`` and the assessment output both read this table, so
the names cannot drift apart again.
"""

from __future__ import annotations

from .model import RiskLevel

_CONTROLS: dict[RiskLevel, tuple[str, ...]] = {
    RiskLevel.LOW: ("task framing", "targeted verification"),
    RiskLevel.MEDIUM: ("additional verification", "review change surface"),
    RiskLevel.HIGH: (
        "threat model or security review",
        "explicit authorization",
        "independent verification",
        "rollback or recovery plan",
    ),
    RiskLevel.CRITICAL: ("human approval", "release evidence", "post-change observation"),
}


def controls_for_level(level: RiskLevel | str) -> tuple[str, ...]:
    """Return the cumulative controls for ``level`` (a RiskLevel or its lower-case name)."""
    rank = RiskLevel[level.upper()] if isinstance(level, str) else RiskLevel(level)
    controls: list[str] = []
    for candidate in RiskLevel:
        if candidate <= rank:
            controls.extend(_CONTROLS[candidate])
    return tuple(controls)
