"""Patterns compiled on first use behave as compiled patterns and still all compile."""

from __future__ import annotations

import gc
import re
import subprocess
import sys
import unittest
from pathlib import Path

from pharaohs.policy import _lazy, engine, lexicon, segment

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
            [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True, timeout=60
        )
        total, compiled = map(int, result.stdout.split())
        self.assertGreater(total, 100)
        self.assertEqual(compiled, 0)


if __name__ == "__main__":
    unittest.main()
