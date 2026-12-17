"""Agent Skills front matter: conversion both ways, the spec lint, the migration and new skills."""

from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pharaohs.cli import main
from pharaohs.skilllib import frontmatter
from pharaohs.skilllib.frontmatter import (
    is_spec_layout,
    parse_front_matter,
    parse_raw_front_matter,
    render_spec,
    spec_problems,
)
from pharaohs.skilllib.registry import validate_skill

ROOT = Path(__file__).parents[1]
LEGACY = """---
id: testing.sample-skill
name: Sample Skill
slug: sample-skill
version: 0.1.0
status: experimental
summary: "Quoted: with a colon # and a hash"
description: Use when a sample is needed.
domains:
  - testing
capabilities:
  - analysis
  - execution
skill_type: procedure
keywords:
  - sample
  - "true"
inputs:
  - task-description
outputs:
  - result
risk:
  level: low
  confirmation: never
compatible_harnesses:
  - generic
quality:
  maturity: scaffold
---
# Sample Skill

Body text stays byte for byte.
"""


class ConversionTests(unittest.TestCase):
    def test_render_then_read_gives_the_same_dictionary(self):
        internal, body = parse_front_matter(LEGACY)
        text = render_spec(internal) + body
        raw, _ = parse_raw_front_matter(text)
        self.assertTrue(is_spec_layout(raw))
        self.assertEqual(spec_problems(raw, "sample-skill"), [])
        self.assertTrue(all(isinstance(value, str) for value in raw["metadata"].values()))
        self.assertEqual(raw["metadata"]["title"], "Sample Skill")
        self.assertEqual(raw["metadata"]["risk.level"], "low")
        self.assertEqual(list(parse_front_matter(text)[0].items()), list(internal.items()))

    def test_values_that_look_like_other_types_stay_strings(self):
        internal, _ = parse_front_matter(LEGACY)
        for value in ("true", "12", "1.5", "null", "", "# not a comment", "[x]", "- dash", "a: b"):
            internal["summary"] = value
            with self.subTest(value=value):
                self.assertEqual(parse_front_matter(render_spec(internal))[0]["summary"], value)

    def test_list_items_with_commas_are_refused(self):
        internal, _ = parse_front_matter(LEGACY)
        internal["keywords"] = ["a, b"]
        with self.assertRaisesRegex(ValueError, "commas"):
            render_spec(internal)

    def test_a_line_separator_in_the_body_is_kept(self):
        text = "---\nname: demo\ndescription: Demo skill.\n---\n# Demo\nA\u2028B\x0cC\n"
        _meta, body = frontmatter.parse_raw_front_matter(text)
        self.assertEqual(body, "# Demo\nA\u2028B\x0cC")
        _meta, body = frontmatter.parse_raw_front_matter(text.replace("\n", "\r"))
        self.assertEqual(body, "# Demo\nA\u2028B\x0cC")

    def test_spec_lint(self):
        good = {"name": "a-b", "description": "d", "metadata": {"x": "y"}}
        self.assertEqual(spec_problems(good, "a-b"), [])
        cases = {
            "unknown top-level": {**good, "id": "x"},
            "lowercase": {**good, "name": "A_b"},
            "directory": good,
            "description": {**good, "description": " "},
            "compatibility": {**good, "compatibility": "x" * 501},
            "strings": {**good, "metadata": {"x": 1}},
        }
        for expected, front_matter in cases.items():
            with self.subTest(expected):
                directory = "other" if expected == "directory" else "a-b"
                problems = " ".join(spec_problems(front_matter, directory))
                self.assertIn(expected.split()[0], problems)


class RepositoryTests(unittest.TestCase):
    def test_every_skill_is_in_the_agent_skills_layout_and_conforms(self):
        paths = sorted((ROOT / "skills").rglob("SKILL.md"))
        self.assertGreater(len(paths), 2000)
        for path in paths:
            raw, _ = parse_raw_front_matter(path.read_text(encoding="utf-8"))
            self.assertTrue(is_spec_layout(raw), path)
            self.assertEqual(spec_problems(raw, path.parent.name), [], path)

    def test_migration_has_nothing_left_to_do(self):
        done = subprocess.run(
            [sys.executable, "tools/migrate_frontmatter.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("0 skill(s) to migrate; 0 problem(s)", done.stdout)


class MigrationTests(unittest.TestCase):
    def test_migrates_a_legacy_skill_and_validate_warns_before_and_is_clean_after(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "skills" / "testing" / "sample-skill" / "SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_bytes(LEGACY.encode("utf-8"))
            codes = {issue.code for issue in validate_skill(path, root=root)}
            self.assertIn("legacy-frontmatter", codes)
            done = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "migrate_frontmatter.py"), str(root), "--write"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.endswith("# Sample Skill\n\nBody text stays byte for byte.\n"))
            issues = validate_skill(path, root=root)
            self.assertNotIn("legacy-frontmatter", {issue.code for issue in issues})
            self.assertNotIn("error", {issue.severity for issue in issues})
            path.write_text(text.replace("name: sample-skill", "name: other-name"), encoding="utf-8")
            self.assertIn("agent-skills-spec", {issue.code for issue in validate_skill(path, root=root)})

    def test_create_skill_writes_the_agent_skills_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["create-skill", "testing.new-thing", "--root", tmp]), 0)
            path = Path(tmp) / "skills" / "testing" / "new-thing" / "SKILL.md"
            raw, _ = parse_raw_front_matter(path.read_text(encoding="utf-8"))
            self.assertTrue(is_spec_layout(raw))
            self.assertEqual(spec_problems(raw, "new-thing"), [])
            self.assertEqual(parse_front_matter(path.read_text(encoding="utf-8"))[0]["id"], "testing.new-thing")


if __name__ == "__main__":
    unittest.main()
