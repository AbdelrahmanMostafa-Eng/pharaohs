from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pharaohs.evidence import EvidenceLedger


class EvidenceTests(unittest.TestCase):
    def test_empty_ledger_is_incomplete(self):
        ledger = EvidenceLedger("Change", "Reason")
        self.assertIn("at least one evidence item is required", ledger.validate())
        self.assertFalse(ledger.passed)

    def test_failed_check_requires_uncertainty(self):
        ledger = EvidenceLedger("Change", "Reason")
        ledger.add("test", "Regression test", outcome="fail")
        self.assertIn("failed evidence requires an uncertainty or remediation note", ledger.validate())
        ledger.add_uncertainty("Failure is tracked for follow-up.")
        self.assertFalse(ledger.passed)

    def test_unknown_evidence_cannot_pass(self):
        ledger = EvidenceLedger("Change", "Reason")
        ledger.add("verification", "Result was not observed", outcome="unknown")
        self.assertFalse(ledger.passed)
        self.assertIn("all evidence items must pass before work can be verified or released", ledger.validate())

    def test_not_run_evidence_blocks_release(self):
        ledger = EvidenceLedger("Change", "Reason", approved_by="reviewer")
        ledger.add("test", "Production test was skipped", outcome="not-run")
        self.assertIn(
            "all evidence items must pass before work can be verified or released",
            ledger.validate(require_approval=True),
        )

    def test_ledger_round_trips_and_passes(self):
        ledger = EvidenceLedger(
            "Change", "Reason", approved_by="reviewer", independently_verified=True, verifier="independent"
        )
        ledger.add("test", "Unit tests passed", outcome="pass", command="python -m unittest")
        ledger.add("verification", "CLI output inspected", outcome="pass")
        with tempfile.TemporaryDirectory() as directory:
            path = ledger.save(Path(directory) / "evidence.json")
            loaded = EvidenceLedger.load(path)
        self.assertTrue(loaded.passed)
        self.assertEqual(loaded.items[0].command, "python -m unittest")
        self.assertEqual(loaded.approved_by, "reviewer")


def _payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "change_summary": "Change",
        "rationale": "Reason",
        "items": [{"kind": "test", "description": "Unit tests", "outcome": "pass"}],
    }
    payload.update(overrides)
    return payload


class LoadTypeTests(unittest.TestCase):
    """Gate 1 quality review, finding 10: a malformed ledger is a ValueError, never a pass."""

    def test_malformed_payloads_raise_value_error(self) -> None:
        cases = {
            "independently_verified must be a boolean": _payload(independently_verified="false"),
            "change_summary must be a string": _payload(change_summary=5),
            "rationale must be a string": _payload(rationale=None),
            "approved_by must be a string or null": _payload(approved_by=["alice"]),
            "uncertainties must be a list of strings": _payload(uncertainties="one"),
            "verifier must be a string or null": _payload(verifier=1),
            "created_at must be a string": _payload(created_at=0),
            "unknown evidence ledger field": _payload(approved="yes"),
            "missing evidence ledger field": {"rationale": "Reason"},
            "unknown evidence item field": _payload(items=[{"kind": "test", "description": "x", "result": "ok"}]),
            "missing evidence item field": _payload(items=[{"kind": "test"}]),
            "evidence item kind must be a non-empty string": _payload(items=[{"kind": 3, "description": "x"}]),
            "evidence item command must be a string or null": _payload(
                items=[{"kind": "test", "description": "x", "command": ["make"]}]
            ),
            "evidence outcome must be one of": _payload(items=[{"kind": "test", "description": "x", "outcome": True}]),
        }
        for message, payload in cases.items():
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                EvidenceLedger.from_dict(payload)

    def test_string_false_cannot_mark_independent_verification(self) -> None:
        with self.assertRaises(ValueError):
            EvidenceLedger.from_dict(_payload(independently_verified="false", verifier="v"))

    def test_well_formed_payload_still_loads(self) -> None:
        ledger = EvidenceLedger.from_dict(_payload(independently_verified=True, verifier="v", uncertainties=["u"]))
        self.assertTrue(ledger.independently_verified)
        self.assertEqual(ledger.uncertainties, ["u"])

    def test_cli_reports_a_malformed_ledger_without_a_traceback(self) -> None:
        import contextlib
        import io
        import json

        from pharaohs.cli import main

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "evidence.json")
            path.write_text(json.dumps(_payload(change_summary=5)), encoding="utf-8", newline="\n")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                code = main(["evidence", str(path)])
        self.assertEqual(code, 2)
        self.assertIn("change_summary must be a string", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
