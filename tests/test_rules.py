"""AGENTS.md is generated from the rules preamble, the sprint and the declarations, and CLAUDE.md imports it."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from pharaohs import adapters, rules

ROOT = Path(__file__).resolve().parents[1]


class RenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = rules.render(ROOT)

    def test_every_declaration_appears_once_with_its_statement(self) -> None:
        payload = json.loads((ROOT / "hieroglyphics" / "declarations" / "declarations.json").read_text("utf-8"))
        for declaration in payload["declarations"]:
            with self.subTest(declaration=declaration["id"]):
                self.assertEqual(self.text.count(f"**{declaration['id']}**"), 1)
                self.assertIn(declaration["statement"], self.text)

    def test_the_sprint_and_its_ceremony_are_included(self) -> None:
        for stage in ("Assess", "Frame", "Plan", "Build", "Review", "Verify", "Ship", "Reflect"):
            self.assertIn(f"| {stage} |", self.text)
        self.assertIn("Ceremony scales with risk", self.text)

    def test_the_universal_rules_name_no_repository_paths(self) -> None:
        self.assertNotIn("PYTHONPATH", self.text)
        self.assertNotIn("schemas/", self.text)

    def test_the_repository_copy_adds_its_own_section(self) -> None:
        repository = rules.render(ROOT, repository=True)
        self.assertTrue(repository.startswith(self.text.rstrip("\n")))
        self.assertIn("## Working in this repository", repository)

    def test_a_missing_section_heading_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "Stages"):
            rules.table("# Nothing here\n", "Stages, artifacts and ledger steps")


class RepositoryTests(unittest.TestCase):
    def test_agents_md_is_fresh_and_claude_md_imports_it(self) -> None:
        self.assertEqual((ROOT / "AGENTS.md").read_text(encoding="utf-8"), rules.render(ROOT, repository=True))
        self.assertEqual((ROOT / "CLAUDE.md").read_text(encoding="utf-8"), rules.CLAUDE_MD)


class AdapterRulesTests(unittest.TestCase):
    def files(self, agent: str) -> dict[str, bytes]:
        return {item.path: item.content for item in adapters.registry()[agent].render(ROOT)}

    def test_agents_md_harnesses_get_the_rules(self) -> None:
        self.assertEqual(self.files("codex")["AGENTS.md"].decode("utf-8"), rules.render(ROOT))

    def test_claude_code_gets_agents_md_and_a_claude_md_that_imports_it(self) -> None:
        files = self.files("claude-code")
        self.assertEqual(files["CLAUDE.md"].decode("utf-8"), rules.CLAUDE_MD)
        self.assertEqual(files["AGENTS.md"].decode("utf-8"), rules.render(ROOT))

    def test_a_rules_directory_harness_gets_its_own_file(self) -> None:
        self.assertEqual(self.files("cline")[".clinerules/pharaohs.md"].decode("utf-8"), rules.render(ROOT))


if __name__ == "__main__":
    unittest.main()
