"""The SKILL.md front matter parser: every scalar form and every error it reports."""

from __future__ import annotations

import unittest

from pharaohs.skilllib.frontmatter import FrontMatterError, parse_front_matter


def _parse(body: str) -> dict[str, object]:
    metadata, _ = parse_front_matter(f"---\n{body}\n---\n# Title\n")
    return metadata


class ScalarTests(unittest.TestCase):
    def test_scalar_forms(self) -> None:
        metadata = _parse(
            "empty:\n"
            "nothing: null\n"
            "tilde: ~\n"
            "yes: true\n"
            "no: FALSE\n"
            'double: "quoted: text"\n'
            "single: 'it''s'\n"
            'broken: "a\\x"\n'
            "inline: [one, 2, true]\n"
            "blank_list: []\n"
            "count: -3\n"
            "ratio: 0.5\n"
            "short: .5\n"
            "plain: some words\n"
        )
        self.assertEqual(metadata["empty"], {})
        self.assertIsNone(metadata["nothing"])
        self.assertIsNone(metadata["tilde"])
        self.assertIs(metadata["yes"], True)
        self.assertIs(metadata["no"], False)
        self.assertEqual(metadata["double"], "quoted: text")
        self.assertEqual(metadata["single"], "it's")  # YAML escapes a single quote by doubling it
        self.assertEqual(metadata["broken"], "a\\x")
        self.assertEqual(metadata["inline"], ["one", 2, True])
        self.assertEqual(metadata["blank_list"], [])
        self.assertEqual(metadata["count"], -3)
        self.assertEqual(metadata["ratio"], 0.5)
        self.assertEqual(metadata["short"], 0.5)
        self.assertEqual(metadata["plain"], "some words")

    def test_lists_and_maps_skip_blank_lines_and_comments(self) -> None:
        metadata = _parse(
            "# a comment\n"
            "items:\n"
            "  - first\n"
            "\n"
            "  # between items\n"
            "  - second\n"
            "risk:\n"
            "  level: high\n"
            "\n"
            "  # between keys\n"
            "  confirmation: explicit\n"
            "after: value"
        )
        self.assertEqual(metadata["items"], ["first", "second"])
        self.assertEqual(metadata["risk"], {"level": "high", "confirmation": "explicit"})
        self.assertEqual(metadata["after"], "value")

    def test_body_is_returned(self) -> None:
        _, body = parse_front_matter("---\nid: x\n---\n# Title\n\nText.\n")
        self.assertEqual(body.strip(), "# Title\n\nText.")


class ErrorTests(unittest.TestCase):
    def test_each_error_is_reported(self) -> None:
        cases = {
            "must begin with": "id: x\n",
            "no closing delimiter": "---\nid: x\n",
            "unexpected indentation": "---\n  id: x\n---\n",
            "expected key: value": "---\njust words\n---\n",
            "invalid metadata key": "---\nbad key!: x\n---\n",
            "duplicate metadata key": "---\nid: x\nid: y\n---\n",
            "expected list item": "---\nitems:\n  - one\n  two\n---\n",
            "expected nested key": "---\nrisk:\n  level high\n---\n",
            "invalid nested metadata key": "---\nrisk:\n  bad key!: x\n---\n",
            "duplicate nested metadata key": "---\nrisk:\n  level: a\n  level: b\n---\n",
        }
        for message, text in cases.items():
            with self.subTest(message=message), self.assertRaisesRegex(FrontMatterError, message):
                parse_front_matter(text)

    def test_empty_document(self) -> None:
        with self.assertRaises(FrontMatterError):
            parse_front_matter("")


if __name__ == "__main__":
    unittest.main()
