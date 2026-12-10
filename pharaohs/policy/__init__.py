"""Deterministic, explainable risk assessment for agent work (policy v2).

``assess(text)`` returns an :class:`Assessment` whose ``signals`` show which
words decided the level, including signals that were negated ("do not
delete") or only mentioned ("what does ``git push --force`` do?").

Labels follow ``docs/evaluation/labeling-rubric.md``. The engine is a
first-pass control: reviewers remain the authority when context contradicts
a signal.
"""

from __future__ import annotations

from .controls import controls_for_level
from .engine import assess
from .model import SCHEMA_VERSION, Assessment, RiskLevel, Signal

__all__ = ["SCHEMA_VERSION", "Assessment", "RiskLevel", "Signal", "assess", "controls_for_level"]
