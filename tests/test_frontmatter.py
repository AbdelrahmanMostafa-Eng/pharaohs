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


class ReviewFindingTests(unittest.TestCase):
    """Gate 1 quality review, finding 9."""

    def test_byte_order_mark_is_ignored(self) -> None:
        metadata, _ = parse_front_matter("\ufeff---\nid: x\n---\n")
        self.assertEqual(metadata, {"id": "x"})

    def test_double_quoted_value_never_becomes_a_tuple(self) -> None:
        metadata, _ = parse_front_matter('---\nsummary: "a", "b"\n---\n')
        self.assertIsInstance(metadata["summary"], str)

    def test_adjacent_double_quoted_strings_are_not_joined(self) -> None:
        """Second Gate 1 review, finding 9 nit: Python joins "a" "b" into "ab"; YAML does not."""
        metadata, _ = parse_front_matter('---\nsummary: "a" "b"\nok: "say \\"hi\\""\n---\n')
        self.assertEqual(metadata["summary"], 'a" "b')
        self.assertEqual(metadata["ok"], 'say "hi"')

    def test_inline_comment_is_removed(self) -> None:
        metadata, _ = parse_front_matter(
            "---\nstatus: stable # reviewed\nkeywords: [a, b]  # two\nrisk:\n  level: low # nested\n"
            "items:\n  - one # first\n---\n"
        )
        self.assertEqual(metadata["status"], "stable")
        self.assertEqual(metadata["keywords"], ["a", "b"])
        self.assertEqual(metadata["risk"], {"level": "low"})
        self.assertEqual(metadata["items"], ["one"])

    def test_apostrophe_inside_a_plain_word_does_not_open_a_quote(self) -> None:
        metadata, _ = parse_front_matter("---\nsummary: don't panic # note\nlist: [it's, 'a # b'] # c\n---\n")
        self.assertEqual(metadata, {"summary": "don't panic", "list": ["it's", "a # b"]})

    def test_hash_inside_quotes_or_words_is_kept(self) -> None:
        metadata, _ = parse_front_matter("---\na: \"x # y\"\nb: 'p # q'\nc: issue#12\nd: C# and F#\n---\n")
        self.assertEqual(metadata, {"a": "x # y", "b": "p # q", "c": "issue#12", "d": "C# and F#"})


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
