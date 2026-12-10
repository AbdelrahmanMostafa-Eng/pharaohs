"""`route` and `search` on the command line: confidence, risk coupling, scaffold handling (plan tasks 1.4, 1.5)."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from pharaohs.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _skill(identifier: str, name: str, keywords: list[str], risk: str, *, scaffold: bool = False) -> str:
    domain, slug = identifier.split(".")
    confirmation = "never" if risk == "low" else "always"
    quality = "quality:\n  maturity: scaffold\n" if scaffold else ""
    keyword_lines = "".join(f"  - {word}\n" for word in keywords)
    return (
        f"---\nid: {identifier}\nname: {name}\nslug: {slug}\nversion: 1.0.0\nstatus: stable\n"
        f"summary: {name} for a repository.\ndescription: Use when a request needs {name.lower()}.\n"
        f"domains:\n  - {domain}\ncapabilities:\n  - analysis\nskill_type: procedure\nkeywords:\n{keyword_lines}"
        f"inputs:\n  - request\noutputs:\n  - result\nrisk:\n  level: {risk}\n  confirmation: {confirmation}\n"
        f"{quality}compatible_harnesses:\n  - generic\n---\n# {name}\n\n## When to Use\n\nUse for {name.lower()}.\n\n"
        "## Verification\n\nInspect the result.\n"
    )


def _repo(directory: str, skills: dict[str, str]) -> Path:
    root = Path(directory)
    for identifier, text in skills.items():
        domain, slug = identifier.split(".")
        path = root / "skills" / domain / slug / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    return root


def _run(*argv: str) -> tuple[int, str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        status = main(list(argv))
    return status, output.getvalue()


MIGRATION_LOW = _skill("data.database-migration", "Database Migration", ["database", "migration", "schema"], "low")
MIGRATION_HIGH = _skill("data.database-migration", "Database Migration", ["database", "migration", "schema"], "high")
MIGRATION_SCAFFOLD = _skill("data.migration-scaffold", "Migration Helper", ["database", "migration"], "low",
                            scaffold=True)


class NoConfidentMatchTests(unittest.TestCase):
    def test_json_says_no_confident_match(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory, {"data.database-migration": MIGRATION_LOW})
            status, output = _run("route", "what's 17 times 23", "--root", str(root))
        payload = json.loads(output)
        self.assertEqual(status, 0)
        self.assertFalse(payload["confident"])
        self.assertEqual(payload["selected"], [])
        self.assertIn("no confident match", payload["message"])

    def test_human_output_says_no_confident_match(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory, {"data.database-migration": MIGRATION_LOW})
            _, output = _run("route", "what's 17 times 23", "--root", str(root), "--human")
        self.assertIn("no confident match", output)

    def test_this_repository_has_no_confident_match_for_filler_text(self) -> None:
        # "what's 17 times 23" (routing dev R-N06) still matches "time" skills: a known false positive,
        # documented in docs/evaluation/routing.md rather than tuned away on one dev item.
        _, output = _run("route", "lorem ipsum dolor sit amet", "--root", str(ROOT), "--human")
        self.assertIn("no confident match", output)


class RiskCouplingTests(unittest.TestCase):
    def test_low_risk_skill_for_a_critical_task_is_a_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory, {"data.database-migration": MIGRATION_LOW})
            _, output = _run("route", "run the production database migration", "--root", str(root))
        payload = json.loads(output)
        self.assertTrue(payload["confident"])
        self.assertEqual(payload["task_risk"], "critical")
        self.assertEqual(payload["effective_risk"], "critical")
        self.assertEqual([item["skill"] for item in payload["risk_mismatch"]], ["data.database-migration"])
        self.assertEqual(payload["risk_mismatch"][0]["skill_risk"], "low")
        self.assertIn("human approval", payload["required_controls"])

    def test_skill_risk_raises_the_effective_risk(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory, {"data.database-migration": MIGRATION_HIGH})
            _, output = _run("route", "explain the database migration skill", "--root", str(root))
        payload = json.loads(output)
        self.assertEqual(payload["task_risk"], "low")
        self.assertEqual(payload["effective_risk"], "high")
        self.assertEqual(payload["risk_mismatch"], [])

    def test_human_output_warns_about_the_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory, {"data.database-migration": MIGRATION_LOW})
            _, output = _run("route", "run the production database migration", "--root", str(root), "--human")
        self.assertIn("risk mismatch", output)
        self.assertIn("critical", output)


class IndexCacheTests(unittest.TestCase):
    def test_cached_index_returns_the_callers_records(self) -> None:
        # Two catalogs with the same text but different risk must not share records through the cache.
        from dataclasses import replace

        from pharaohs.skilllib.registry import discover
        from pharaohs.skilllib.router import search

        with tempfile.TemporaryDirectory() as directory:
            records, _ = discover(_repo(directory, {"data.database-migration": MIGRATION_LOW}))
        first = search(records, "database migration")[0].record
        raised = [replace(record, risk_level="high") for record in records]
        second = search(raised, "database migration")[0].record
        self.assertEqual(first.risk_level, "low")
        self.assertEqual(second.risk_level, "high")


class ScaffoldTests(unittest.TestCase):
    def test_route_hides_scaffolds_when_an_authored_skill_matches(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory, {"data.database-migration": MIGRATION_LOW,
                                     "data.migration-scaffold": MIGRATION_SCAFFOLD})
            _, hidden = _run("route", "write a database migration", "--root", str(root))
            _, shown = _run("route", "write a database migration", "--root", str(root), "--include-scaffolds")
        self.assertEqual([item["id"] for item in json.loads(hidden)["selected"]], ["data.database-migration"])
        selected = {item["id"]: item for item in json.loads(shown)["selected"]}
        self.assertEqual(selected["data.migration-scaffold"]["tier"], "scaffold")
        self.assertEqual(selected["data.migration-scaffold"]["nearest_specialized"], "data.database-migration")
        self.assertEqual(selected["data.database-migration"]["tier"], "authored")
        self.assertIsNone(selected["data.database-migration"]["nearest_specialized"])

    def test_search_hides_scaffolds_unless_asked(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory, {"data.database-migration": MIGRATION_LOW,
                                     "data.migration-scaffold": MIGRATION_SCAFFOLD})
            _, hidden = _run("search", "database migration", "--root", str(root))
            _, shown = _run("search", "database migration", "--root", str(root), "--include-scaffolds")
        self.assertEqual([item["id"] for item in json.loads(hidden)], ["data.database-migration"])
        self.assertEqual({item["id"] for item in json.loads(shown)},
                         {"data.database-migration", "data.migration-scaffold"})

    def test_scaffold_fallback_is_labeled(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory, {"data.migration-scaffold": MIGRATION_SCAFFOLD})
            _, output = _run("route", "write a database migration", "--root", str(root))
            _, human = _run("route", "write a database migration", "--root", str(root), "--human")
        payload = json.loads(output)
        self.assertTrue(payload["fallback"])
        self.assertEqual(payload["selected"][0]["tier"], "scaffold")
        self.assertIsNone(payload["selected"][0]["nearest_specialized"])
        self.assertIn("scaffold", human)


if __name__ == "__main__":
    unittest.main()
