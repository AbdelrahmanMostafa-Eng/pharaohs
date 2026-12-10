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


class FailClosedTests(unittest.TestCase):
    """Gate 1 quality review: leaving identity out must not open a path to release (high and critical)."""

    def assert_rejected(self, record: WorkRecord, target: WorkState, reason: str, **kwargs: object) -> None:
        before = record.state
        decision = record.transition(target, **kwargs)  # type: ignore[arg-type]
        self.assertFalse(decision.allowed, f"{target} was allowed")
        self.assertIn(reason, decision.reason)
        self.assertEqual(record.state, before)

    def test_one_identity_cannot_take_critical_work_to_release(self) -> None:
        # Each step is tried on its own from a legal starting state with a well-formed event, so the refusal
        # comes from the identity rule of that step, not from a missing event (third Gate 1 review).
        ledger = _ledger(verifier="agent-bot")
        ledger.approved_by = "agent-bot"
        steps = {
            WorkState.AUTHORIZED: (WorkState.PLANNED, "agent", "an agent cannot authorize"),
            WorkState.VERIFIED: (WorkState.EXECUTED, "human", "independent verification"),
            WorkState.APPROVED: (WorkState.VERIFIED, "human", "independent verification"),
            WorkState.RELEASED: (WorkState.APPROVED, "human", "independent verification"),
        }
        for target, (source, kind, reason) in steps.items():
            with self.subTest(step=target.value):
                record = _at("critical", source)
                record.executor = "agent-bot"
                self.assert_rejected(
                    record,
                    target,
                    reason,
                    actor="agent-bot",
                    evidence=ledger,
                    event=_event(record, target, ("agent-bot", kind)),
                )
        with self.subTest(step="approved, independently verified"):
            record = _at("critical", WorkState.VERIFIED)
            record.executor = "agent-bot"
            honest = _ledger()
            honest.approved_by = "agent-bot"
            self.assert_rejected(
                record,
                WorkState.APPROVED,
                "cannot approve their own work",
                actor="agent-bot",
                evidence=honest,
                event=_event(record, WorkState.APPROVED, ("agent-bot", "human")),
            )

    def test_invisible_characters_are_no_identity(self) -> None:
        """Third Gate 1 review, N6: a zero-width space was a name, and a soft hyphen made a new one."""
        for risk in ("high", "critical"):
            with self.subTest(risk=risk, name="zero-width space"):
                record = _at(risk, WorkState.VERIFIED)
                ledger = _ledger()
                ledger.approved_by = "\u200b"
                self.assert_rejected(
                    record,
                    WorkState.APPROVED,
                    "actor.id",
                    evidence=ledger,
                    event=_event(record, WorkState.APPROVED, ("\u200b", "human")),
                )
            with self.subTest(risk=risk, name="soft hyphen"):
                record = _at(risk, WorkState.EXECUTED)
                self.assert_rejected(
                    record,
                    WorkState.VERIFIED,
                    "independent verification",
                    evidence=_ledger(verifier="agent-1\u00ad"),
                    event=_event(record, WorkState.VERIFIED, ("agent-1\u00ad", "agent")),
                )
        # Fourth Gate 1 review, M1: invisible characters outside Unicode's format category.
        for invisible in ("\u3164", "\uffa0", "\u2800", "\u034f", "\ufe0f", "\u115f", "\U000e0101"):
            with self.subTest(name=repr(invisible)):
                record = _at("critical", WorkState.VERIFIED)
                ledger = _ledger()
                ledger.approved_by = invisible
                self.assert_rejected(
                    record,
                    WorkState.APPROVED,
                    "actor.id",
                    evidence=ledger,
                    event=_event(record, WorkState.APPROVED, (invisible, "human")),
                )
                record = _at("critical", WorkState.EXECUTED)
                self.assert_rejected(
                    record,
                    WorkState.VERIFIED,
                    "independent verification",
                    evidence=_ledger(verifier="agent-1" + invisible),
                    event=_event(record, WorkState.VERIFIED, ("agent-1" + invisible, "agent")),
                )
        # Fifth Gate 1 review, N6: look-alikes of the executor's name are the executor.
        for verifier in (
            "agent-1\u2065",  # unassigned, but default-ignorable
            "agent-1\U0001d159",  # musical symbol null notehead, a blank glyph
            "agent-1\u0335",  # combining overlay on an ASCII letter or digit
            "agent\u20101",  # hyphen
            "agent\u20111",  # non-breaking hyphen
            "agent\u22121",  # minus sign
            "agent-\ue0001",  # private use
            # Sixth Gate 1 review, M1: control characters, a leading mark, a spacing mark, and minus look-alikes.
            "agent-1\x00",
            "agent-1\x07",
            "agent-1\x1b",
            "agent-1\x7f",
            "agent-1\x80",
            "agent-1\x9b",
            "\u0301agent-1",  # combining acute accent with nothing before it
            "\u302aagent-1",
            "\u20ddagent-1",  # enclosing circle
            "agent-1\u0903",  # Devanagari visarga, a spacing mark, on an ASCII digit
            "agent\u02d71",  # modifier letter minus sign
            "agent\u27961",  # heavy minus sign
            "agent-1\u2028",  # line separator, whitespace
            "agent-\u0661",  # Arabic-Indic digit one
            "agent-\u0967",  # Devanagari digit one
            # Seventh Gate 1 review, B2: whitespace controls that render as nothing, and other separators.
            "agent\x1c-1",
            "agent\x1f-1",
            "agent\x85-1",
            "agent\x0b-1",
            "agent\x0c-1",
            "agent\u2028-1",
            "agent\u2029-1",
            "agent -1",
            "agent 1",
            "agent1",
            "agent_1",
            "agent.1",
            "Agent\t-\t1",
        ):
            with self.subTest(verifier=repr(verifier)):
                record = _at("critical", WorkState.EXECUTED)
                self.assert_rejected(
                    record,
                    WorkState.VERIFIED,
                    "independent verification",
                    evidence=_ledger(verifier=verifier),
                    event=_event(record, WorkState.VERIFIED, (verifier, "agent")),
                )
        ledger = _ledger(verifier="\u200b\u2060")
        ledger.approved_by = "\ufeff"
        findings = ledger.validate(require_approval=True)
        self.assertIn("explicit approval is required for this risk level", findings)
        self.assertIn("verifier is required when independently_verified is true", findings)

    def test_a_blank_identity_is_no_identity(self) -> None:
        """Second Gate 1 review, finding A: whitespace names normalized to the same empty string and matched."""
        blank = " \t "
        for risk in ("high", "critical"):
            with self.subTest(risk=risk, step="authorize"):
                record = _at(risk, WorkState.PLANNED)
                self.assert_rejected(
                    record,
                    WorkState.AUTHORIZED,
                    "actor.id",
                    event=_event(record, WorkState.AUTHORIZED, (blank, "human")),
                )
            with self.subTest(risk=risk, step="approve"):
                record = _at(risk, WorkState.VERIFIED)
                ledger = _ledger()
                ledger.approved_by = "  "
                self.assert_rejected(
                    record,
                    WorkState.APPROVED,
                    "actor.id",
                    evidence=ledger,
                    event=_event(record, WorkState.APPROVED, (blank, "human")),
                )
            with self.subTest(risk=risk, step="release"):
                record = _at(risk, WorkState.APPROVED)
                self.assert_rejected(
                    record,
                    WorkState.RELEASED,
                    "actor.id",
                    evidence=_ledger(),
                    event=_event(record, WorkState.RELEASED, (blank, "human")),
                )

    def test_schema_rejects_a_blank_actor_id(self) -> None:
        record = _at("low", WorkState.PLANNED)
        payload = _event(record, WorkState.AUTHORIZED, ("   ", "human")).to_dict()
        self.assertTrue(any("actor" in finding for finding in validate_approval_event(payload)))

    def test_ledger_validation_treats_a_blank_approver_as_missing(self) -> None:
        ledger = _ledger()
        ledger.approved_by = "   "
        self.assertIn("explicit approval is required for this risk level", ledger.validate(require_approval=True))
        ledger = _ledger(verifier="  ")
        self.assertIn("verifier is required when independently_verified is true", ledger.validate())

    def test_release_cannot_swap_in_a_weaker_ledger(self) -> None:
        """Second Gate 1 review, finding B: release re-checks the ledger it is given."""
        unverified = _ledger(verifier=None)
        unverified.approved_by = "mallory"
        other_approver = _ledger()
        other_approver.approved_by = "mallory"
        self_verified = _ledger(verifier="agent-1")
        for risk in ("high", "critical"):
            for name, ledger, reason in (
                ("unverified", unverified, "independent verification"),
                ("other approver", other_approver, "different approver"),
                ("self-verified", self_verified, "independent verification"),
            ):
                with self.subTest(risk=risk, ledger=name):
                    record = _at(risk, WorkState.APPROVED)
                    self.assert_rejected(
                        record,
                        WorkState.RELEASED,
                        reason,
                        evidence=ledger,
                        event=_event(record, WorkState.RELEASED),
                    )
                    self.assertIsNot(record.evidence, ledger)

    def test_approval_cannot_swap_in_an_unverified_ledger(self) -> None:
        for risk in ("high", "critical"):
            with self.subTest(risk=risk):
                record = _at(risk, WorkState.VERIFIED)
                self.assert_rejected(
                    record,
                    WorkState.APPROVED,
                    "independent verification",
                    evidence=_ledger(verifier=None),
                    event=_event(record, WorkState.APPROVED),
                )

    def test_human_steps_need_a_human_approval_event(self) -> None:
        for risk in ("high", "critical"):
            with self.subTest(risk=risk):
                self.assert_rejected(
                    _at(risk, WorkState.PLANNED), WorkState.AUTHORIZED, "approval event", actor="owner"
                )
                self.assert_rejected(
                    _at(risk, WorkState.VERIFIED), WorkState.APPROVED, "approval event", evidence=_ledger()
                )
                self.assert_rejected(
                    _at(risk, WorkState.APPROVED), WorkState.RELEASED, "approval event", evidence=_ledger()
                )

    def test_actor_kind_is_an_allow_list(self) -> None:
        for kind in ("service", "Agent", "HUMAN", ""):
            with self.subTest(kind=kind):
                record = _at("high", WorkState.PLANNED)
                event = _event(record, WorkState.AUTHORIZED, ("owner", kind))
                self.assert_rejected(record, WorkState.AUTHORIZED, "approval event", event=event)

    def test_execution_needs_a_named_executor(self) -> None:
        for risk in ("high", "critical"):
            with self.subTest(risk=risk):
                self.assert_rejected(_at(risk, WorkState.AUTHORIZED), WorkState.EXECUTED, "executor")
                self.assert_rejected(_at(risk, WorkState.AUTHORIZED), WorkState.EXECUTED, "executor", actor="  ")

    def test_identities_are_compared_after_normalization(self) -> None:
        full_width = "\uff41\uff47\uff45\uff4e\uff54-1"  # "agent-1" in full-width letters
        for executor_alias in ("Agent-1", "agent-1 ", " AGENT-1", full_width):
            with self.subTest(alias=executor_alias):
                record = _at("high", WorkState.EXECUTED)
                self.assert_rejected(
                    record, WorkState.VERIFIED, "independent verification", evidence=_ledger(verifier=executor_alias)
                )
                verified = _at("high", WorkState.VERIFIED)
                ledger = _ledger()
                ledger.approved_by = executor_alias
                self.assert_rejected(
                    verified,
                    WorkState.APPROVED,
                    "executor",
                    evidence=ledger,
                    event=_event(verified, WorkState.APPROVED, (executor_alias, "human")),
                )

    def test_approver_must_match_the_ledger(self) -> None:
        record = _at("critical", WorkState.VERIFIED)
        ledger = _ledger()
        ledger.approved_by = "someone-else"
        self.assert_rejected(
            record, WorkState.APPROVED, "ledger", evidence=ledger, event=_event(record, WorkState.APPROVED)
        )

    def test_an_invalid_event_is_rejected_even_when_built_directly(self) -> None:
        record = _at("high", WorkState.PLANNED)
        event = _event(record, WorkState.AUTHORIZED, timestamp="yesterday")
        self.assert_rejected(record, WorkState.AUTHORIZED, "timestamp", event=event)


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


class IdentityTests(unittest.TestCase):
    """Fifth Gate 1 review, N6: invisible characters that block composition must not make a second name."""

    def test_names_compose_after_invisible_characters_are_dropped(self) -> None:
        from pharaohs.evidence import identity

        self.assertEqual(identity("jose\u200d\u0301"), identity("jos\u00e9"))
        self.assertEqual(identity("\u1112\u200b\u1161\u11ab"), identity("\ud55c"))
        self.assertEqual(identity("A\u2060\u030angstr\u00f6m"), identity("\u00c5ngstr\u00f6m"))

    def test_names_in_other_scripts_keep_their_marks(self) -> None:
        from pharaohs.evidence import identity

        for name in ("\u0930\u093e\u092e", "\u0645\u064f\u062d\u0645\u062f", "\u674e\u96f7", "Zo\u00eb"):
            with self.subTest(name=name):
                self.assertTrue(identity(name))
        self.assertNotEqual(identity("\u0930\u093e\u092e"), identity("\u0930\u092e"))

    def test_control_characters_are_invisible_and_control_whitespace_is_a_space(self) -> None:
        """Sixth Gate 1 review, M1: a NUL or an escape character made a second name."""
        from pharaohs.evidence import identity

        for control in ("\x00", "\x07", "\x1b", "\x7f", "\x80", "\x9b"):
            with self.subTest(control=repr(control)):
                self.assertEqual(identity("bob" + control), "bob")
                self.assertEqual(identity("b" + control + "ob"), "bob")
        for space in ("\t", "\n", "\r"):
            with self.subTest(space=repr(space)):
                self.assertEqual(identity("bob" + space + "smith"), "bob smith")
        # Seventh Gate 1 review, B2: other whitespace controls and line or paragraph separators render as nothing.
        for hidden in ("\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x1f", "\x85", "\u2028", "\u2029"):
            with self.subTest(hidden=repr(hidden)):
                self.assertEqual(identity("bob" + hidden + "smith"), "bobsmith")
        self.assertEqual(identity("\x00\x07"), "")

    def test_independence_compares_letters_and_digits_only(self) -> None:
        """Seventh Gate 1 review, B2: a separator must not make the executor a second person."""
        from pharaohs.evidence import same_person

        for other in ("agent 1", "agent1", "agent_1", "agent.1", "AGENT-1", "agent\x1c-1"):
            with self.subTest(other=repr(other)):
                self.assertTrue(same_person("agent-1", other))
        # Eighth Gate 1 review, minor: an accent on a Latin letter, Latin look-alikes and leading zeros.
        for other in ("ag\u00e9nt-1", "a\u0261ent-1", "\u0251gent-1", "agent-01", "agent-001"):
            with self.subTest(other=repr(other)):
                self.assertTrue(same_person("agent-1", other))
        self.assertFalse(same_person("agent-1", "agent-2"))
        self.assertFalse(same_person("agent-1", "agent-10"))
        self.assertFalse(same_person("agent-1", "agent-0-1"))
        # Ninth Gate 1 review, minor: stroke letters, small capitals, and accents in other alphabets.
        for first, second in (
            ("alice", "a\u0142ice"),
            ("john", "j\u00f8hn"),
            ("david", "\u0111avid"),
            ("alice", "\u1d00lice"),
            ("gina", "\u0262ina"),
            ("ian", "\u026aan"),
            ("\u0391\u03bb\u03af\u03ba\u03b7", "\u0391\u039b\u0399\u039a\u0397"),
            ("\u041f\u0451\u0442\u0440", "\u041f\u0435\u0442\u0440"),
        ):
            with self.subTest(first=first, second=second):
                self.assertTrue(same_person(first, second))
        # Marks on other scripts tell names apart.
        for first, second in (
            ("\u0915\u092e\u0932", "\u0915\u092e\u0932\u093e"),
            ("\u0915\u092e\u0932", "\u0915\u094b\u092e\u0932"),
            ("\u09b8\u09c1\u09ae\u09bf", "\u09b8\u09be\u09ae\u09bf"),
        ):
            with self.subTest(first=first, second=second):
                self.assertFalse(same_person(first, second))
                self.assertTrue(same_person(first, first))
        self.assertFalse(same_person("", ""))
        self.assertFalse(same_person("agent-1", None))


if __name__ == "__main__":
    unittest.main()
