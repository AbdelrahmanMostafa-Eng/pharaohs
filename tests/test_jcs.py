"""RFC 8785 canonicalization against the reference implementation's data and the RFC's number samples."""

from __future__ import annotations

import json
import random
import struct
import unittest
from pathlib import Path

from pharaohs import jcs

VECTORS = Path(__file__).parents[1] / "hieroglyphics" / "ledger" / "jcs-vectors"


class ReferenceVectorTests(unittest.TestCase):
    def test_every_input_canonicalizes_to_its_output(self):
        inputs = sorted((VECTORS / "input").glob("*.json"))
        self.assertEqual(len(inputs), 6)
        for path in inputs:
            with self.subTest(path.name):
                value = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(jcs.canonicalize(value), (VECTORS / "output" / path.name).read_bytes())

    def test_rfc_appendix_b_numbers(self):
        samples = json.loads((VECTORS / "numbers.json").read_text(encoding="utf-8"))["numbers"]
        self.assertEqual(len(samples), 26)
        for sample in samples:
            value = struct.unpack(">d", bytes.fromhex(sample["ieee754"]))[0]
            with self.subTest(sample["ieee754"]):
                if sample["json"]:
                    self.assertEqual(jcs.number(value), sample["json"])
                else:
                    with self.assertRaises(jcs.CanonicalizationError):
                        jcs.number(value)


class SerializationTests(unittest.TestCase):
    def test_keys_sort_by_utf16_code_units(self):
        # U+1F600 is a surrogate pair (D83D ...) and sorts before U+FB01 (FB01) by UTF-16, after it by code point.
        value = {"\ufb01": 1, "\U0001f600": 2, "a": 3}
        self.assertEqual(jcs.canonicalize(value).decode(), '{"a":3,"\U0001f600":2,"\ufb01":1}')

    def test_string_escapes_match_ecmascript(self):
        text = '"\\/\b\f\n\r\t\x00\x1f\x7f\u2028é'
        expected = '"\\"\\\\/\\b\\f\\n\\r\\t\\u0000\\u001f\x7f\u2028é"'
        self.assertEqual(jcs.canonicalize(text).decode(), expected)

    def test_literals_arrays_and_nesting(self):
        value = {"b": [True, False, None, {"z": [], "y": {}}], "a": -0.0}
        self.assertEqual(jcs.canonicalize(value), b'{"a":0,"b":[true,false,null,{"y":{},"z":[]}]}')

    def test_an_integer_too_long_for_str_is_refused_cleanly(self):
        with self.assertRaisesRegex(jcs.CanonicalizationError, "bits is outside the double range"):
            jcs.canonicalize(10**5000)

    def test_integers_must_fit_a_double(self):
        self.assertEqual(jcs.canonicalize(2**53), b"9007199254740992")
        self.assertEqual(jcs.canonicalize(10**21), b"1e+21")
        with self.assertRaises(jcs.CanonicalizationError):
            jcs.canonicalize(2**53 + 1)

    def test_refuses_what_ijson_forbids(self):
        for bad in (float("nan"), float("inf"), "\ud800", {1: "x"}, {"\udc00": 1}, object()):
            with self.subTest(repr(bad)), self.assertRaises(jcs.CanonicalizationError):
                jcs.canonicalize(bad)

    def test_shortest_round_trip_holds_for_random_doubles(self):
        rng = random.Random(8785)
        for _ in range(20000):
            bits = rng.getrandbits(64)
            value = struct.unpack(">d", bits.to_bytes(8, "big"))[0]
            if value != value or value in (float("inf"), float("-inf")):
                continue
            text = jcs.number(value)
            self.assertEqual(float(text), value, text)
            self.assertNotIn("E", text)


class StrictParseTests(unittest.TestCase):
    def test_duplicate_keys_and_constants_are_refused(self):
        for text in ('{"a": 1, "a": 2}', '{"a": NaN}', "[Infinity]", '{"x": {"y": 1, "y": 1}}'):
            with self.subTest(text), self.assertRaises(jcs.CanonicalizationError):
                jcs.loads_strict(text)
        self.assertEqual(jcs.loads_strict('{"a": [1, 2.5]}'), {"a": [1, 2.5]})


if __name__ == "__main__":
    unittest.main()
