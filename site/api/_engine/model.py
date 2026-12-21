"""Data types returned by the policy engine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Any

SCHEMA_VERSION = "2.1.0"


class RiskLevel(IntEnum):
    LOW = 0
    MEDIUM = 1
    HIGH = 2
    CRITICAL = 3


@dataclass(frozen=True)
class Signal:
    """One piece of evidence behind an assessment.

    ``span`` indexes the caller's original text. ``negated`` means the request
    forbids the action; ``mentioned`` means the sentence only asks about it.
    Neither kind counts toward the level. ``declaration_ids`` names the
    declarations the signal is evidence for; it stays empty until rules are
    mapped to declarations.
    """

    id: str
    category: str
    level: str
    span: tuple[int, int]
    text: str
    negated: bool = False
    mentioned: bool = False
    declaration_ids: tuple[str, ...] = ()

    @property
    def active(self) -> bool:
        return not self.negated and not self.mentioned

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category": self.category,
            "level": self.level,
            "span": [self.span[0], self.span[1]],
            "text": self.text,
            "negated": self.negated,
            "mentioned": self.mentioned,
            "declaration_ids": list(self.declaration_ids),
        }


@dataclass(frozen=True)
class Assessment:
    """Structured, explainable assessment returned by the policy engine."""

    risk_level: str
    workflow: str
    task_type: str
    reversible: bool
    external_side_effects: bool
    sensitive_data: bool
    production_scope: bool
    authorization_impact: bool
    ambiguity: bool
    reasons: tuple[str, ...]
    required_controls: tuple[str, ...] = ()
    requires_confirmation: bool = False
    signals: tuple[Signal, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "risk_level": self.risk_level,
            "workflow": self.workflow,
            "task_type": self.task_type,
            "reversible": self.reversible,
            "external_side_effects": self.external_side_effects,
            "sensitive_data": self.sensitive_data,
            "production_scope": self.production_scope,
            "authorization_impact": self.authorization_impact,
            "ambiguity": self.ambiguity,
            "reasons": list(self.reasons),
            "required_controls": list(self.required_controls),
            "requires_confirmation": self.requires_confirmation,
            "signals": [signal.to_dict() for signal in self.signals],
        }
