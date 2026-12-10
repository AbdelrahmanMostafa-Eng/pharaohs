"""Pharaohs: a risk-aware, searchable operating system for software agents."""

__version__ = "1.0.0rc1"

from .evidence import EvidenceLedger, EvidenceItem
from .governance import ApprovalEvent, WorkRecord, WorkState, validate_approval_event
from .policy import Assessment, RiskLevel, assess

__all__ = [
    "__version__",
    "ApprovalEvent",
    "Assessment",
    "EvidenceItem",
    "EvidenceLedger",
    "RiskLevel",
    "WorkRecord",
    "WorkState",
    "assess",
    "validate_approval_event",
]
