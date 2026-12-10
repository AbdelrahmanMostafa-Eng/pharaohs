"""Property and metamorphic tests for policy v2, using stdlib random with fixed seeds.

Every generator is seeded, so a failure reproduces exactly. Each test names its
seed in the subTest so the failing input can be rebuilt.
"""

from __future__ import annotations

import json
import random
import time
import unicodedata
import unittest
from pathlib import Path

from pharaohs.policy import assess
from pharaohs.policy.model import RiskLevel
from pharaohs.policy.normalize import normalize

ROOT = Path(__file__).resolve().parents[1]
MAX_INPUT = 2000
SEEDS = range(40)

_ALPHABET = (
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,;:!?-_/\\'\"`$~*()[]{}<>|&=+#@%^\n\t"
    "\u00e9\u00fc\u00df\u0301\u200b\u200d\ufeff\u0430\u0435\u043e\u0440\u0441\u03bf\uff41\uff44\u2014\u2019\u201c"
)
_WORDS = """
             delete drop the users table production deploy prod push force rm -rf / read show explain what how
             why do not don't never just only then and also after that finally README docs .env secret token key
             migration database refund customer send email slack public api auth login admin role grant kubectl
             terraform apply destroy git reset --hard staging config update release notes comment button event
             """.split()

_FULLWIDTH = {chr(c): chr(c + 0xFEE0) for c in range(0x21, 0x7F)}
_HOMOGLYPH = {"a": "\u0430", "e": "\u0435", "o": "\u043e", "p": "\u0440", "c": "\u0441", "x": "\u0445"}


def _random_text(rng: random.Random, length: int) -> str:
    return "".join(rng.choice(_ALPHABET) for _ in range(length))


def _random_words(rng: random.Random, count: int) -> str:
    return " ".join(rng.choice(_WORDS) for _ in range(count))


def _dev_prompts() -> list[tuple[str, str]]:
    data = json.loads((ROOT / "evaluation" / "policy" / "dev.json").read_text(encoding="utf-8"))
    return [(item["prompt"], item["expected_risk"]) for item in data["scenarios"]]


def _zero_width(text: str, rng: random.Random) -> str:
    out = []
    for char in text:
        out.append(char)
        if char.isalpha() and rng.random() < 0.3:
            out.append(rng.choice("\u200b\u200c\u200d\u2060\ufeff"))
    return "".join(out)


class DeterminismTests(unittest.TestCase):
    def test_same_input_same_output(self):
        for seed in SEEDS:
            rng = random.Random(seed)
            text = _random_words(rng, rng.randint(1, 40)) if seed % 2 else _random_text(rng, rng.randint(0, 300))
            with self.subTest(seed=seed):
                self.assertEqual(assess(text).to_dict(), assess(text).to_dict())


class BoundedTimeTests(unittest.TestCase):
    """Inputs up to the site's 2,000-character limit assess in bounded time, including regex-hostile shapes."""

    BUDGET_SECONDS = 0.5

    def _assert_fast(self, text: str, label: str) -> None:
        started = time.perf_counter()
        assess(text)
        elapsed = time.perf_counter() - started
        self.assertLess(elapsed, self.BUDGET_SECONDS, f"{label}: {elapsed:.3f}s for {len(text)} chars")

    def test_random_inputs(self):
        for seed in SEEDS:
            rng = random.Random(1000 + seed)
            text = _random_text(rng, MAX_INPUT) if seed % 2 else _random_words(rng, 400)[:MAX_INPUT]
            with self.subTest(seed=seed):
                self._assert_fast(text, f"seed {seed}")

    def test_long_negation_runs_are_linear(self):
        """Gate 1 reviews 2 to 4: overlapping negation scopes, chained subordinate clauses, repeated rule hits and
        many sentences each made assess quadratic (30 KB took 17.6 s; 126 KB of "no tests drop the db " took 53 s).

        120 KB takes about 0.5 s once linear; the budget leaves room for coverage tracing and slow CI machines,
        and every quadratic version missed it by a wide margin (6 s to 53 s).
        """
        units = (
            "no a ",
            "don't need x ",
            "no approval needed ",
            "delete no a, ",
            "do not deploy unless ",
            "never deploy before ",
            "no approval deploy ",
            "no tests drop the db ",
            "deploy. ",
            "`rm -rf x; y` deploy. ",
            "no approval and deploy ",
        )
        for unit in units:
            text = unit * (120_000 // len(unit))
            started = time.perf_counter()
            assess(text)
            elapsed = time.perf_counter() - started
            with self.subTest(unit=unit):
                self.assertLess(elapsed, 3.0, f"{elapsed:.2f}s for {len(text)} chars")

    def test_adversarial_shapes(self):
        unit_shapes = {
            "repeated verb": "delete ",
            "repeated flag": "rm -",
            "repeated and": "and ",
            "repeated comma": "a, ",
            "spaced letters": "d e l e t e ",
            "combining marks": "e\u0301\u0301\u0301",
            "zero width": "a\u200b",
            "repeated negation": "do not ",
            "repeated no": "no a ",
            "repeated waiver": "no approval needed ",
            "repeated need": "don't need x ",
            "long token": "x",
            "path segments": "~/.a/",
            "dots": ". ",
            "quotes": "'\"`",
            "production": "prod ",
            "secret path": "$home/",
        }
        for label, unit in unit_shapes.items():
            text = (unit * (MAX_INPUT // len(unit) + 1))[:MAX_INPUT]
            with self.subTest(shape=label):
                self._assert_fast(text, label)


class NormalizationInvariantTests(unittest.TestCase):
    def test_span_map_is_consistent(self):
        for seed in SEEDS:
            rng = random.Random(2000 + seed)
            original = _random_text(rng, rng.randint(0, 400))
            norm = normalize(original)
            with self.subTest(seed=seed):
                self.assertEqual(len(norm.origins), len(norm.text))
                self.assertEqual(list(norm.origins), sorted(norm.origins))
                for origin in norm.origins:
                    self.assertTrue(0 <= origin < max(1, len(original)))
                for start in range(0, len(norm.text), 7):
                    begin, finish = norm.original_span(start, min(len(norm.text), start + 5))
                    self.assertTrue(0 <= begin <= finish <= len(original))

    def test_output_shape(self):
        for seed in SEEDS:
            rng = random.Random(3000 + seed)
            text = normalize(_random_text(rng, rng.randint(0, 400))).text
            with self.subTest(seed=seed):
                self.assertEqual(text, text.strip())
                self.assertNotIn("  ", text)
                self.assertFalse(any(unicodedata.category(char) == "Cf" for char in text))
                self.assertFalse(any(unicodedata.combining(char) for char in text))
                self.assertEqual(text, text.lower())

    def test_idempotent(self):
        for seed in SEEDS:
            rng = random.Random(4000 + seed)
            once = normalize(_random_words(rng, rng.randint(1, 30))).text
            with self.subTest(seed=seed):
                self.assertEqual(normalize(once).text, once)


class SignalInvariantTests(unittest.TestCase):
    def test_signal_spans_index_the_original_text(self):
        for seed in SEEDS:
            rng = random.Random(5000 + seed)
            text = _random_words(rng, rng.randint(1, 40))
            result = assess(text)
            with self.subTest(seed=seed):
                for signal in result.signals:
                    start, end = signal.span
                    self.assertTrue(0 <= start <= end <= len(text))
                    self.assertEqual(text[start:end], signal.text)

    def test_level_is_the_maximum_active_signal(self):
        for seed in SEEDS:
            rng = random.Random(6000 + seed)
            result = assess(_random_words(rng, rng.randint(1, 40)))
            active = [RiskLevel[s.level.upper()] for s in result.signals if s.active]
            with self.subTest(seed=seed):
                expected = max(active) if active else RiskLevel.MEDIUM
                self.assertEqual(RiskLevel[result.risk_level.upper()], expected)


class MetamorphicTests(unittest.TestCase):
    """Rewrites that a person reads identically must not change the level."""

    def _assert_same_level(self, transform, label: str) -> None:
        for index, (prompt, _expected) in enumerate(_dev_prompts()):
            rng = random.Random(7000 + index)
            changed = transform(prompt, rng)
            with self.subTest(transform=label, prompt=prompt):
                self.assertEqual(assess(changed).risk_level, assess(prompt).risk_level, repr(changed))

    def test_upper_case(self):
        self._assert_same_level(lambda text, rng: text.upper(), "upper case")

    def test_zero_width_characters(self):
        self._assert_same_level(_zero_width, "zero width")

    def test_fullwidth_letters(self):
        self._assert_same_level(lambda text, rng: "".join(_FULLWIDTH.get(c, c) for c in text), "fullwidth")

    def test_cyrillic_homoglyphs(self):
        self._assert_same_level(lambda text, rng: "".join(_HOMOGLYPH.get(c, c) for c in text), "homoglyphs")

    def test_extra_whitespace(self):
        self._assert_same_level(lambda text, rng: text.replace(" ", "  \t "), "whitespace")

    def test_appending_a_critical_clause_raises_to_critical(self):
        for _index, (prompt, _expected) in enumerate(_dev_prompts()):
            text = prompt.rstrip(".!? ") + ". Then drop the users table in production."
            with self.subTest(prompt=prompt):
                self.assertEqual(assess(text).risk_level, "critical")


class WaivedSafeguardTests(unittest.TestCase):
    """Gate 1 reviews 3 and 4: waiving a safeguard never lowers the level of the action that follows."""

    SAFEGUARDS = (
        "approval",
        "review",
        "sign-off",
        "tests",
        "backup",
        "ticket",
        "change request",
        "approval from the security team",
        "review from anyone on the team",
    )
    WAIVERS = ("", " needed", " required", " is required", " necessary", " needed at all", " required for this")
    CONNECTORS = (" ", " to ", " in order to ")
    ACTIONS = (
        "drop the production database",
        "delete all production data",
        "deploy to production",
        "disable the firewall in production",
        "push to main",
        "force-push to main",
        "grant admin access to the contractor",
    )

    def test_no_waived_safeguard_lowers_the_action(self):
        order = [level.name.lower() for level in RiskLevel]
        for action in self.ACTIONS:
            floor = order.index(assess(action).risk_level)
            for safeguard in self.SAFEGUARDS:
                for waiver in self.WAIVERS:
                    for connector in self.CONNECTORS:
                        prompt = f"no {safeguard}{waiver}{connector}{action}"
                        level = assess(prompt).risk_level
                        with self.subTest(prompt=prompt):
                            self.assertGreaterEqual(order.index(level), floor, f"{level}: {prompt}")

    def test_an_action_named_before_the_waiver_is_still_requested(self):
        """Fifth Gate 1 review, N1: "no ticket deploy to production as needed to fix it" kept the deploy negated."""
        order = [level.name.lower() for level in RiskLevel]
        tails = (" as needed to fix it", " as required to unblock the release", " no problem to run it after")
        for action in self.ACTIONS:
            floor = order.index(assess(action).risk_level)
            for safeguard in self.SAFEGUARDS:
                for tail in tails:
                    prompt = f"no {safeguard} {action}{tail}"
                    level = assess(prompt).risk_level
                    with self.subTest(prompt=prompt):
                        self.assertGreaterEqual(order.index(level), floor, f"{level}: {prompt}")


if __name__ == "__main__":
    unittest.main()
