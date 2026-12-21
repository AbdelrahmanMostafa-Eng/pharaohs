"""Patterns compiled on first use behave as compiled patterns and still all compile."""

from __future__ import annotations

import gc
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

from pharaohs.policy import _lazy, _literals, engine, lexicon, segment

ROOT = Path(__file__).resolve().parents[1]


class LazyPatternTests(unittest.TestCase):
    def test_nothing_compiles_before_first_use(self) -> None:
        pattern = _lazy.compile(r"(?P<word>a+)b", re.IGNORECASE)
        self.assertIsNone(pattern._compiled)
        self.assertEqual(pattern.pattern, r"(?P<word>a+)b")
        self.assertIsNone(pattern._compiled)
        self.assertIsNotNone(pattern.search("xAAb"))
        self.assertIsNotNone(pattern._compiled)

    def test_every_method_matches_the_compiled_pattern(self) -> None:
        source, flags, text = r"(?P<word>a+)(b)", re.IGNORECASE, "aab AB xab"
        lazy, real = _lazy.compile(source, flags), re.compile(source, flags)
        self.assertEqual(lazy.flags, real.flags)
        self.assertEqual(dict(lazy.groupindex), dict(real.groupindex))
        for name in ("search", "match", "fullmatch"):
            got, want = getattr(lazy, name)(text), getattr(real, name)(text)
            self.assertEqual(got and got.span(), want and want.span(), name)
        self.assertEqual([m.span() for m in lazy.finditer(text, 1)], [m.span() for m in real.finditer(text, 1)])
        self.assertEqual(lazy.findall(text), real.findall(text))
        self.assertEqual(lazy.sub("-", text, 1), real.sub("-", text, 1))
        self.assertEqual(lazy.subn(lambda m: m.group(0).upper(), text), real.subn(lambda m: m.group(0).upper(), text))
        self.assertEqual(lazy.split(text), real.split(text))

    def test_equality_and_hash_follow_source_and_flags(self) -> None:
        self.assertEqual(_lazy.compile("a", re.I), _lazy.compile("a", re.I))
        self.assertNotEqual(_lazy.compile("a"), _lazy.compile("a", re.I))
        self.assertNotEqual(_lazy.compile("a"), re.compile("a"))
        self.assertEqual(len({_lazy.compile("a"), _lazy.compile("a")}), 1)
        self.assertIn("LazyPattern('aaaa", repr(_lazy.compile("a" * 50)))

    def test_every_engine_pattern_compiles(self) -> None:
        # A malformed pattern would otherwise surface only when a prompt first reaches it.
        self.assertTrue(engine and lexicon and segment)
        found = [obj for obj in gc.get_objects() if isinstance(obj, _lazy.LazyPattern)]
        self.assertGreater(len(found), 100)
        for pattern in found:
            with self.subTest(pattern=pattern):
                self.assertIsInstance(pattern.compiled, re.Pattern)

    def test_import_compiles_no_engine_pattern(self) -> None:
        code = (
            "import gc\n"
            "from pharaohs.policy import assess, _lazy\n"
            "lazy = [o for o in gc.get_objects() if isinstance(o, _lazy.LazyPattern)]\n"
            "print(len(lazy), sum(o._compiled is not None for o in lazy))\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            check=True,
            timeout=60,
        )
        total, compiled = map(int, result.stdout.split())
        self.assertGreater(total, 100)
        self.assertEqual(compiled, 0)


def corpus() -> list[str]:
    texts: list[str] = []
    for name in ("evaluation/scenarios.json", "evaluation/policy/dev.json", "evaluation/policy/probes.json"):
        data = json.loads((ROOT / name).read_text(encoding="utf-8"))
        texts.extend(item["prompt"] for item in data["scenarios"])
    # Case folding matches these with ASCII letters (the Kelvin sign with k, the long s with s).
    texts += ["KILL the \u212aelvin key", "print the \u017fecret", "drop the \u0130ndex", "rm -rf ~ caf\u00e9"]
    return texts


class PrefilterTests(unittest.TestCase):
    def test_the_table_is_fresh(self) -> None:
        result = subprocess.run(
            [sys.executable, "tools/build_prefilter.py", "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_skipped_pattern_never_had_a_match(self) -> None:
        texts = corpus()
        skipped = 0
        for pattern in _lazy.REGISTRY:
            for text in texts:
                if not pattern.could_match(text):
                    skipped += 1
                    self.assertIsNone(pattern.compiled.search(text), (pattern, text))
        self.assertGreater(skipped, len(texts) * 50)  # the table is in use, not silently empty

    def test_no_match_answers_have_the_compiled_shape(self) -> None:
        pattern = _lazy.compile(r"\bterraform\b", re.IGNORECASE)
        pattern._entry = (True, ("terraform",))
        real = re.compile(r"\bterraform\b", re.IGNORECASE)
        text = "ls -la"
        self.assertFalse(pattern.could_match(text))
        self.assertIsNone(pattern._compiled)
        self.assertEqual(
            (pattern.search(text), pattern.match(text), pattern.fullmatch(text), list(pattern.finditer(text))),
            (None, None, None, []),
        )
        self.assertEqual(pattern.findall(text), real.findall(text))
        self.assertEqual(pattern.sub("x", text), real.sub("x", text))
        self.assertEqual(pattern.subn("x", text), real.subn("x", text))
        self.assertEqual(pattern.split(text), real.split(text))
        self.assertIsNone(pattern._compiled)
        self.assertTrue(pattern.could_match("TERRAFORM destroy"))
        self.assertTrue(pattern.could_match("\u212a terraform"))  # non-ASCII text always runs

    def test_a_busy_pattern_compiles_and_then_runs_directly(self) -> None:
        pattern = _lazy.compile(r"\bterraform\b", re.IGNORECASE)
        pattern._entry = (True, ("terraform",))
        for number in range(_lazy._ASKS_BEFORE_COMPILING):
            self.assertIsNone(pattern.search(f"sentence {number}"))
        self.assertIsNone(pattern._compiled)
        self.assertIsNone(pattern.search("one more sentence"))
        self.assertIsNotNone(pattern._compiled)
        self.assertIs(getattr(pattern.search, "__self__", None), pattern._compiled)  # bound to the compiled pattern
        self.assertIsNotNone(pattern.search("TERRAFORM apply"))

    def test_a_pattern_missing_from_the_table_always_runs(self) -> None:
        pattern = _lazy.compile(r"a pattern the table has never seen")
        self.assertTrue(pattern.could_match("zzz"))

    def test_necessary_literals(self) -> None:
        cases: list[tuple[str, int, frozenset[str] | None]] = [
            (r"rm\s+-rf", 0, frozenset({"-rf"})),  # the longer literal is the better filter
            (r"\b(?:drop|truncate)\s+table\b", re.I, frozenset({"table"})),
            (r"(?:drop|truncate)", re.I, frozenset({"drop", "truncate"})),
            (r"(?:drop|.)x", 0, frozenset({"x"})),
            (r"(?:drop|.)", 0, None),
            (r"(?:abc)?d*", 0, None),
            (r"(?:abc)+", 0, frozenset({"abc"})),
            (r"[Kk]ey", re.I, frozenset({"ey"})),
            (r"\u212a", re.I, None),
            (r"(?i:secret)", 0, None),
            (r"(?=.*token)\w+", 0, frozenset({"token"})),
            (r"(?!token)\w+", 0, None),
            (r"(unclosed", 0, None),
        ]
        for source, flags, want in cases:
            self.assertEqual(_literals.necessary(source, flags), want, source)

    def test_an_unreadable_table_disables_the_prefilter(self) -> None:
        saved = (_lazy.TABLE, _lazy._table)
        try:
            _lazy.TABLE, _lazy._table = ROOT / "no-such-prefilter.json", None
            self.assertEqual(_lazy._load(), {})
        finally:
            _lazy.TABLE, _lazy._table = saved


if __name__ == "__main__":
    unittest.main()
