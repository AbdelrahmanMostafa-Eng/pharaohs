"""Explicit governance state transitions for agent-controlled work.

Work moves forward one step at a time: planned, authorized, executed, verified,
approved, released. Every other step is rejected. At high and critical risk:

- authorization needs a named actor, and an agent cannot authorize;
- verification is independent: the ledger names a verifier who did not execute;
- approval is explicit at approval time (authorizing earlier does not count), by a
  human who did not execute;
- critical release needs a passing ``release`` item in the evidence ledger.

Each step can carry an :class:`ApprovalEvent` (``schemas/approval-event.schema.json``)
that records who acted, and it must describe exactly the step being taken.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from .evidence import EvidenceLedger
from .policy import Assessment, controls_for_level
from .schema import validate_payload


class WorkState(StrEnum):
    PLANNED = "planned"
    AUTHORIZED = "authorized"
    EXECUTED = "executed"
    VERIFIED = "verified"
    APPROVED = "approved"
    RELEASED = "released"


_ALLOWED_TRANSITIONS: dict[WorkState, frozenset[WorkState]] = {
    WorkState.PLANNED: frozenset({WorkState.AUTHORIZED}),
    WorkState.AUTHORIZED: frozenset({WorkState.EXECUTED}),
    WorkState.EXECUTED: frozenset({WorkState.VERIFIED}),
    WorkState.VERIFIED: frozenset({WorkState.APPROVED}),
    WorkState.APPROVED: frozenset({WorkState.RELEASED}),
    WorkState.RELEASED: frozenset(),
}
_ACTION_FOR = {
    WorkState.AUTHORIZED: "authorize",
    WorkState.EXECUTED: "execute",
    WorkState.VERIFIED: "verify",
    WorkState.APPROVED: "approve",
    WorkState.RELEASED: "release",
}
_HUMAN_ONLY = frozenset({"authorize", "approve", "release"})
_HIGH_ASSURANCE = frozenset({"high", "critical"})
_SCHEMA_PATH = Path(__file__).parent / "resources" / "schemas" / "approval-event.schema.json"


def _schema() -> dict[str, Any]:
    payload: dict[str, Any] = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    return payload


def validate_approval_event(payload: Any) -> list[str]:
    """Schema checks plus the rules a schema cannot express. An empty list means valid."""
    findings = validate_payload(payload, _schema())
    if findings or not isinstance(payload, dict):
        return findings
    source, target = WorkState(payload["from_state"]), WorkState(payload["to_state"])
    if target not in _ALLOWED_TRANSITIONS[source]:
        findings.append(f"$.to_state: {source} -> {target} is not a legal step")
    elif payload["action"] != _ACTION_FOR[target]:
        findings.append(f"$.action must be {_ACTION_FOR[target]!r} for a step to {target}")
    if (
        payload["risk_level"] in _HIGH_ASSURANCE
        and payload["action"] in _HUMAN_ONLY
        and payload["actor"]["kind"] != "human"
    ):
        findings.append(f"$.actor: an agent cannot {payload['action']} {payload['risk_level']} work; a human must")
    return findings


@dataclass(frozen=True)
class ApprovalEvent:
    action: str
    from_state: WorkState
    to_state: WorkState
    actor_id: str
    actor_kind: str
    timestamp: str
    risk_level: str
    task: str | None = None
    ledger_head: str | None = None
    reason: str | None = None
    schema_version: str = "1.0.0"

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ApprovalEvent:
        """Build a validated event; raise ``ValueError`` listing every finding otherwise."""
        findings = validate_approval_event(payload)
        if findings:
            raise ValueError("invalid approval event: " + "; ".join(findings))
        return cls(
            payload["action"],
            WorkState(payload["from_state"]),
            WorkState(payload["to_state"]),
            payload["actor"]["id"],
            payload["actor"]["kind"],
            payload["timestamp"],
            payload["risk_level"],
            payload.get("task"),
            payload.get("ledger_head"),
            payload.get("reason"),
            payload["schema_version"],
        )

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "schema_version": self.schema_version,
            "action": self.action,
            "from_state": self.from_state.value,
            "to_state": self.to_state.value,
            "actor": {"id": self.actor_id, "kind": self.actor_kind},
            "timestamp": self.timestamp,
            "risk_level": self.risk_level,
        }
        for key in ("task", "ledger_head", "reason"):
            if getattr(self, key) is not None:
                payload[key] = getattr(self, key)
        return payload


@dataclass(frozen=True)
class GovernanceDecision:
    allowed: bool
    state: WorkState
    reason: str


@dataclass
class WorkRecord:
    """Minimal state machine that prevents silent release claims."""

    assessment: Assessment
    state: WorkState = WorkState.PLANNED
    evidence: EvidenceLedger | None = None
    approval_actor: str | None = None
    executor: str | None = None

    def transition(
        self,
        target: WorkState,
        *,
        actor: str | None = None,
        evidence: EvidenceLedger | None = None,
        event: ApprovalEvent | None = None,
    ) -> GovernanceDecision:
        def reject(reason: str) -> GovernanceDecision:
            return GovernanceDecision(False, self.state, reason)

        if target not in _ALLOWED_TRANSITIONS[self.state]:
            return reject(f"invalid transition: {self.state} -> {target}")
        high = self.assessment.risk_level in _HIGH_ASSURANCE
        actor_kind: str | None = None
        if event is not None:
            for field, expected, actual in (
                ("action", _ACTION_FOR[target], event.action),
                ("from_state", self.state, event.from_state),
                ("to_state", target, event.to_state),
                ("risk_level", self.assessment.risk_level, event.risk_level),
            ):
                if actual != expected:
                    return reject(f"approval event {field} is {actual!r}; this step needs {expected!r}")
            if actor is not None and actor != event.actor_id:
                return reject("actor and approval event actor differ")
            actor, actor_kind = event.actor_id, event.actor_kind

        if target == WorkState.AUTHORIZED and high:
            if not actor:
                return reject("high-assurance work requires an authorizing actor")
            if actor_kind == "agent":
                return reject("an agent cannot authorize high-assurance work; a human must")

        ledger = evidence or self.evidence
        if target in {WorkState.VERIFIED, WorkState.APPROVED, WorkState.RELEASED}:
            if ledger is None:
                return reject("evidence ledger is required before verification")
            findings = ledger.validate(require_approval=target in {WorkState.APPROVED, WorkState.RELEASED})
            if findings:
                return reject("; ".join(findings))

        if target == WorkState.VERIFIED and high:
            assert ledger is not None
            if not ledger.independently_verified or not ledger.verifier or ledger.verifier == self.executor:
                return reject(
                    "high-assurance work requires independent verification by someone other than the executor"
                )
            if actor is not None and self.executor is not None and actor == self.executor:
                return reject("the executor cannot verify their own work")

        if target == WorkState.APPROVED and high:
            assert ledger is not None
            approver = actor or ledger.approved_by
            if not approver:
                return reject("explicit approval is required before approval or release")
            if actor_kind == "agent":
                return reject("an agent cannot approve high-assurance work; a human must")
            if self.executor is not None and approver == self.executor:
                return reject("the executor cannot approve their own work")

        if target == WorkState.RELEASED:
            if high and actor_kind == "agent":
                return reject("an agent cannot release high-assurance work; a human must")
            if self.assessment.risk_level == "critical":
                assert ledger is not None
                if not any(item.kind == "release" and item.outcome == "pass" for item in ledger.items):
                    return reject("critical release requires passing release evidence (an item of kind 'release')")

        if ledger is not None and target in {WorkState.VERIFIED, WorkState.APPROVED, WorkState.RELEASED}:
            self.evidence = ledger
        if target == WorkState.AUTHORIZED:
            self.approval_actor = actor
        if target == WorkState.EXECUTED:
            self.executor = actor
        self.state = target
        return GovernanceDecision(True, self.state, f"transitioned to {target}")

    def required_controls(self) -> tuple[str, ...]:
        return controls_for_level(self.assessment.risk_level)


def controls_for(assessment: Assessment) -> tuple[str, ...]:
    """Return deterministic controls required by an assessment."""
    record = WorkRecord(assessment)
    return record.required_controls()


def valid_states() -> Iterable[str]:
    return (state.value for state in WorkState)
