"""The canon chamber: admission rules, checked on fakes and on the repository itself."""

from __future__ import annotations

import contextlib
import io
import json
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pharaohs.canon import MAX_SKILLS, MIN_SKILLS, STAGES, problems, upholds
from pharaohs.cli import main

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class FakeRecord:
    id: str
    status: str = "stable"
    metadata: dict[str, Any] = field(default_factory=lambda: {"upholds": ["D37"]})


@dataclass
class FakeReport:
    skill_id: str
    score: int = 90
    eligible_for_stable: bool = True
    dimensions: dict[str, int] = field(default_factory=lambda: {"risk_honesty": 15})


def _world(n: int = MIN_SKILLS) -> tuple[dict[str, Any], list[FakeRecord], list[FakeReport]]:
    ids = [f"core.s{i}" for i in range(n)]
    doc = {
        "format": "pharaohs.canon/v1",
        "skills": [{"id": skill, "stage": STAGES[i % len(STAGES)]} for i, skill in enumerate(ids)],
    }
    return doc, [FakeRecord(skill) for skill in ids], [FakeReport(skill) for skill in ids]


def _problems(doc: dict[str, Any], records: list[FakeRecord], reports: list[FakeReport], **kw: Any) -> list[str]:
    return problems(doc, records, reports, kw.get("declarations", {"D37", "D38"}), kw.get("spec", {}))  # type: ignore[arg-type]


class AdmissionTests(unittest.TestCase):
    def test_a_conforming_canon_has_no_problems(self) -> None:
        self.assertEqual(_problems(*_world()), [])

    def test_size_is_bounded(self) -> None:
        self.assertTrue(any("between" in p for p in _problems(*_world(MIN_SKILLS - 1))))
        self.assertTrue(any("between" in p for p in _problems(*_world(MAX_SKILLS + 1))))

    def test_unknown_and_duplicate_ids(self) -> None:
        doc, records, reports = _world()
        doc["skills"].append({"id": "core.ghost", "stage": "build"})
        doc["skills"].append(dict(doc["skills"][0]))
        found = _problems(doc, records, reports)
        self.assertTrue(any("core.ghost" in p and "unknown" in p for p in found))
        self.assertTrue(any("duplicate" in p for p in found))

    def test_unknown_stage_and_empty_stage(self) -> None:
        doc, records, reports = _world()
        for entry in doc["skills"]:
            if entry["stage"] == "reflect":
                entry["stage"] = "ponder"
        found = _problems(doc, records, reports)
        self.assertTrue(any("ponder" in p for p in found))
        self.assertTrue(any("no skill for stage reflect" in p for p in found))

    def test_member_must_be_stable_and_uphold_real_declarations(self) -> None:
        doc, records, reports = _world()
        records[0].status = "experimental"
        records[1].metadata = {}
        records[2].metadata = {"upholds": ["D37", "D99"]}
        found = _problems(doc, records, reports)
        self.assertTrue(any("core.s0" in p and "stable" in p for p in found))
        self.assertTrue(any("core.s1" in p and "upholds" in p for p in found))
        self.assertTrue(any("core.s2" in p and "D99" in p for p in found))

    def test_member_must_pass_quality_and_risk_honesty_and_spec(self) -> None:
        doc, records, reports = _world()
        reports[0].score = 79
        reports[1].eligible_for_stable = False
        reports[2].dimensions = {"risk_honesty": 8}
        found = _problems(doc, records, reports, spec={"core.s3": ["name must equal the directory"]})
        for skill, word in (("core.s0", "79"), ("core.s1", "eligible"), ("core.s2", "risk"), ("core.s3", "layout")):
            self.assertTrue(any(skill in p and word in p for p in found), (skill, word, found))

    def test_a_stable_skill_outside_the_canon_is_a_problem(self) -> None:
        doc, records, reports = _world()
        records.append(FakeRecord("core.outsider"))
        reports.append(FakeReport("core.outsider"))
        self.assertTrue(any("core.outsider" in p and "not in the canon" in p for p in _problems(doc, records, reports)))

    def test_wrong_format_is_reported(self) -> None:
        doc, records, reports = _world()
        doc["format"] = "something/v0"
        self.assertTrue(any("format" in p for p in _problems(doc, records, reports)))


class RepositoryTests(unittest.TestCase):
    def test_the_repository_canon_passes(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["canon", "check", "--root", str(ROOT), "--json"])
        self.assertEqual(code, 0, out.getvalue())
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["problems"], [])
        self.assertGreaterEqual(len(payload["skills"]), MIN_SKILLS)


class UpholdsTests(unittest.TestCase):
    def test_upholds_reads_lists_and_comma_strings(self) -> None:
        self.assertEqual(upholds(FakeRecord("a", metadata={"upholds": "D01, D02"})), ["D01", "D02"])
        self.assertEqual(upholds(FakeRecord("a", metadata={"upholds": ["D03"]})), ["D03"])
        self.assertEqual(upholds(FakeRecord("a", metadata={})), [])


if __name__ == "__main__":
    unittest.main()
