"""Governance transitions and approval events (plan task 1.11).

Every one of the 6 x 6 state pairs is tried at each risk level with every precondition met:
exactly the five forward steps are allowed. Each precondition is then removed on its own.
"""

from __future__ import annotations

import itertools
import json
import unittest
from pathlib import Path

from pharaohs.evidence import EvidenceLedger
from pharaohs.governance import (
    ApprovalEvent,
    WorkRecord,
    WorkState,
    validate_approval_event,
)
from pharaohs.policy import assess

ROOT = Path(__file__).parents[1]
STATES = list(WorkState)
FORWARD = {
    (WorkState.PLANNED, WorkState.AUTHORIZED),
    (WorkState.AUTHORIZED, WorkState.EXECUTED),
    (WorkState.EXECUTED, WorkState.VERIFIED),
    (WorkState.VERIFIED, WorkState.APPROVED),
    (WorkState.APPROVED, WorkState.RELEASED),
}
TASKS = {
    "low": "fix a typo in the README",
    "high": "add OAuth login to the web app",
    "critical": "delete production data",
}
ACTION = {
    WorkState.AUTHORIZED: "authorize",
    WorkState.EXECUTED: "execute",
    WorkState.VERIFIED: "verify",
    WorkState.APPROVED: "approve",
    WorkState.RELEASED: "release",
}
# Who acts at each step when every precondition is met: the executor never verifies or approves.
ACTOR = {
    WorkState.AUTHORIZED: ("owner", "human"),
    WorkState.EXECUTED: ("agent-1", "agent"),
    WorkState.VERIFIED: ("reviewer", "agent"),
    WorkState.APPROVED: ("owner", "human"),
    WorkState.RELEASED: ("owner", "human"),
}


def _ledger(*, release: bool = True, verifier: str | None = "reviewer") -> EvidenceLedger:
    ledger = EvidenceLedger(
        "Change",
        "Requested by the owner",
        approved_by="owner",
        independently_verified=verifier is not None,
        verifier=verifier,
    )
    ledger.add("test", "Unit tests passed", outcome="pass", command="make check")
    if release:
        ledger.add("release", "Shipped and observed for one hour", outcome="pass")
    return ledger


def _event(
    record: WorkRecord, target: WorkState, actor: tuple[str, str] | None = None, **changes: object
) -> ApprovalEvent:
    """An event for this step, built directly so the record's own checks are tested, not just ``from_dict``."""
    actor_id, kind = actor or ACTOR.get(target, ("owner", "human"))
    fields: dict[str, object] = {
        "action": ACTION.get(target, "authorize"),
        "from_state": record.state,
        "to_state": target,
        "actor_id": actor_id,
        "actor_kind": kind,
        "timestamp": "2026-12-10T12:00:00Z",
        "risk_level": record.assessment.risk_level,
    }
    fields.update({key: WorkState(value) if key.endswith("_state") else value for key, value in changes.items()})
    return ApprovalEvent(**fields)  # type: ignore[arg-type]


def _at(risk: str, state: WorkState) -> WorkRecord:
    """A record of the given risk, driven through the legal path to ``state``."""
    record = WorkRecord(assess(TASKS[risk]))
    assert record.assessment.risk_level == risk, record.assessment.risk_level
    path = [WorkState.AUTHORIZED, WorkState.EXECUTED, WorkState.VERIFIED, WorkState.APPROVED, WorkState.RELEASED]
    for target in path[: STATES.index(state)]:
        decision = record.transition(target, event=_event(record, target), evidence=_ledger())
        assert decision.allowed, decision.reason
    return record


class TransitionMatrixTests(unittest.TestCase):
    def test_only_the_five_forward_steps_are_legal(self) -> None:
        checked = 0
        for risk, (source, target) in itertools.product(TASKS, itertools.product(STATES, STATES)):
            with self.subTest(risk=risk, source=source.value, target=target.value):
                record = _at(risk, source)
                decision = record.transition(target, event=_event(record, target), evidence=_ledger())
                self.assertEqual(decision.allowed, (source, target) in FORWARD, decision.reason)
                if not decision.allowed:
                    self.assertEqual(record.state, source)
                checked += 1
        self.assertEqual(checked, 3 * 36)

    def test_released_is_final(self) -> None:
        record = _at("critical", WorkState.RELEASED)
        for target in STATES:
            self.assertFalse(record.transition(target, event=_event(record, target), evidence=_ledger()).allowed)


class PreconditionTests(unittest.TestCase):
    def assert_rejected(self, record: WorkRecord, target: WorkState, reason: str, **kwargs: object) -> None:
        before = record.state
        decision = record.transition(target, **kwargs)  # type: ignore[arg-type]
        self.assertFalse(decision.allowed)
        self.assertIn(reason, decision.reason)
        self.assertEqual(record.state, before)

    def test_high_assurance_authorization_needs_a_human(self) -> None:
        for risk in ("high", "critical"):
            with self.subTest(risk=risk):
                record = _at(risk, WorkState.PLANNED)
                self.assert_rejected(record, WorkState.AUTHORIZED, "authorizing actor")
                self.assert_rejected(
                    record,
                    WorkState.AUTHORIZED,
                    "human",
                    event=_event(record, WorkState.AUTHORIZED, ("agent-1", "agent")),
                )

    def test_low_risk_authorization_needs_no_actor(self) -> None:
        self.assertTrue(_at("low", WorkState.PLANNED).transition(WorkState.AUTHORIZED).allowed)

    def test_verification_needs_a_passing_ledger(self) -> None:
        record = _at("low", WorkState.EXECUTED)
        self.assert_rejected(record, WorkState.VERIFIED, "evidence ledger is required")
        failing = _ledger()
        failing.add("test", "Integration tests", outcome="fail")
        self.assert_rejected(record, WorkState.VERIFIED, "must pass", evidence=failing)

    def test_high_assurance_verification_is_independent(self) -> None:
        for risk in ("high", "critical"):
            with self.subTest(risk=risk):
                record = _at(risk, WorkState.EXECUTED)
                self.assert_rejected(
                    record, WorkState.VERIFIED, "independent verification", evidence=_ledger(verifier=None)
                )
                self.assert_rejected(
                    record, WorkState.VERIFIED, "independent verification", evidence=_ledger(verifier="agent-1")
                )
                self.assert_rejected(
                    record,
                    WorkState.VERIFIED,
                    "executor",
                    evidence=_ledger(),
                    event=_event(record, WorkState.VERIFIED, ("agent-1", "agent")),
                )

    def test_approval_is_explicit_human_and_not_the_executor(self) -> None:
        for risk in ("high", "critical"):
            with self.subTest(risk=risk):
                record = _at(risk, WorkState.VERIFIED)
                unapproved = _ledger()
                unapproved.approved_by = None
                # Authorizing earlier does not count as approving now.
                self.assert_rejected(record, WorkState.APPROVED, "approval", evidence=unapproved)
                self.assert_rejected(
                    record,
                    WorkState.APPROVED,
                    "human",
                    evidence=_ledger(),
                    event=_event(record, WorkState.APPROVED, ("bot", "agent")),
                )
                self.assert_rejected(
                    record,
                    WorkState.APPROVED,
                    "executor",
                    evidence=_ledger(),
                    event=_event(record, WorkState.APPROVED, ("agent-1", "human")),
                )

    def test_critical_release_needs_release_evidence(self) -> None:
        record = _at("critical", WorkState.APPROVED)
        self.assert_rejected(
            record,
            WorkState.RELEASED,
            "release evidence",
            evidence=_ledger(release=False),
            event=_event(record, WorkState.RELEASED),
        )

    def test_event_must_match_the_transition(self) -> None:
        record = _at("high", WorkState.VERIFIED)
        cases = {
            "action": _event(record, WorkState.APPROVED, action="release"),
            "from_state": _event(record, WorkState.APPROVED, from_state="executed"),
            "to_state": _event(record, WorkState.APPROVED, to_state="released"),
            "risk_level": _event(record, WorkState.APPROVED, risk_level="low"),
        }
        for field, event in cases.items():
            with self.subTest(field=field):
                self.assert_rejected(record, WorkState.APPROVED, field, evidence=_ledger(), event=event)


class ApprovalEventTests(unittest.TestCase):
    def _payload(self, **changes: object) -> dict[str, object]:
        payload: dict[str, object] = {
            "schema_version": "1.0.0",
            "action": "approve",
            "from_state": "verified",
            "to_state": "approved",
            "actor": {"id": "owner", "kind": "human"},
            "timestamp": "2026-12-10T12:00:00Z",
            "risk_level": "high",
            "task": "add OAuth login",
            "ledger_head": "sha256:" + "ab" * 32,
            "reason": "Reviewed the evidence.",
        }
        payload.update(changes)
        return payload

    def test_valid_event_has_no_findings(self) -> None:
        self.assertEqual(validate_approval_event(self._payload()), [])

    def test_invalid_events_are_rejected(self) -> None:
        cases = {
            "unknown field": self._payload(extra=True),
            "missing actor": {k: v for k, v in self._payload().items() if k != "actor"},
            "bad actor kind": self._payload(actor={"id": "x", "kind": "robot"}),
            "empty actor id": self._payload(actor={"id": "", "kind": "human"}),
            "bad timestamp": self._payload(timestamp="yesterday"),
            "bad ledger head": self._payload(ledger_head="abc"),
            "illegal step": self._payload(from_state="planned"),
            "action does not match": self._payload(action="release"),
            "agent approves high risk": self._payload(actor={"id": "bot", "kind": "agent"}),
            "bad version": self._payload(schema_version="2.0.0"),
        }
        for name, payload in cases.items():
            with self.subTest(name=name):
                self.assertNotEqual(validate_approval_event(payload), [])

    def test_from_dict_rejects_an_invalid_event(self) -> None:
        with self.assertRaises(ValueError):
            ApprovalEvent.from_dict(self._payload(action="release"))

    def test_round_trip(self) -> None:
        payload = self._payload()
        self.assertEqual(ApprovalEvent.from_dict(payload).to_dict(), payload)

    def test_schema_copies_are_identical(self) -> None:
        for path in sorted((ROOT / "schemas").glob("*.json")):
            packaged = ROOT / "pharaohs" / "resources" / "schemas" / path.name
            with self.subTest(schema=path.name):
                self.assertTrue(packaged.is_file())
                self.assertEqual(
                    json.loads(path.read_text(encoding="utf-8")), json.loads(packaged.read_text(encoding="utf-8"))
                )


class CompleteFlowTests(unittest.TestCase):
    def test_complete_critical_work_can_reach_release(self) -> None:
        self.assertEqual(_at("critical", WorkState.RELEASED).state, WorkState.RELEASED)

    def test_string_actor_still_works_for_low_risk(self) -> None:
        record = WorkRecord(assess(TASKS["low"]))
        for target in (
            WorkState.AUTHORIZED,
            WorkState.EXECUTED,
            WorkState.VERIFIED,
            WorkState.APPROVED,
            WorkState.RELEASED,
        ):
            self.assertTrue(record.transition(target, actor="owner", evidence=_ledger()).allowed)


if __name__ == "__main__":
    unittest.main()
