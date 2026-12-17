"""The dependency-free JSON Schema subset enforces every keyword the contracts use."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from pharaohs.schema import validate_payload

ROOT = Path(__file__).resolve().parents[1]


class ValidatePayloadTests(unittest.TestCase):
    def test_const(self):
        schema = {"const": "2.0.0"}
        self.assertEqual(validate_payload("2.0.0", schema), [])
        self.assertTrue(validate_payload("1.0.0", schema))

    def test_integer_rejects_floats_and_booleans(self):
        schema = {"type": "integer"}
        self.assertEqual(validate_payload(3, schema), [])
        self.assertTrue(validate_payload(3.0, schema))
        self.assertTrue(validate_payload(True, schema))
        self.assertTrue(validate_payload("3", schema))

    def test_number_accepts_ints_and_floats_but_not_booleans(self):
        schema = {"type": "number"}
        self.assertEqual(validate_payload(3, schema), [])
        self.assertEqual(validate_payload(2.5, schema), [])
        self.assertTrue(validate_payload(True, schema))
        self.assertTrue(validate_payload("3", schema))

    def test_an_unknown_type_fails_closed(self):
        self.assertTrue(validate_payload(3, {"type": "decimal"}))
        self.assertTrue(validate_payload("x", {"type": ["strnig", "string"]}))

    def test_const_and_enum_do_not_treat_true_as_one(self):
        self.assertTrue(validate_payload(True, {"const": 1}))
        self.assertTrue(validate_payload(1, {"enum": [True, "x"]}))
        self.assertEqual(validate_payload(1.0, {"const": 1}), [])
        self.assertTrue(validate_payload([True], {"const": [1]}))

    def test_unique_items_does_not_treat_true_as_one(self):
        schema = {"type": "array", "uniqueItems": True}
        self.assertEqual(validate_payload([1, True], schema), [])
        self.assertTrue(validate_payload([1, 1.0], schema))

    def test_if_without_a_type_checks_required_and_properties(self):
        schema = {
            "if": {"properties": {"kind": {"const": "a"}}, "required": ["kind"]},
            "then": {"required": ["extra"]},
        }
        self.assertTrue(validate_payload({"kind": "a"}, schema))
        self.assertEqual(validate_payload({"kind": "b"}, schema), [])
        self.assertEqual(validate_payload({}, schema), [])

    def test_minimum(self):
        schema = {"type": "integer", "minimum": 0}
        self.assertEqual(validate_payload(0, schema), [])
        self.assertTrue(validate_payload(-1, schema))

    def test_max_items(self):
        schema = {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2}
        self.assertEqual(validate_payload([1, 2], schema), [])
        self.assertTrue(validate_payload([1], schema))
        self.assertTrue(validate_payload([1, 2, 3], schema))

    def test_max_length(self):
        schema = {"type": "string", "maxLength": 3}
        self.assertEqual(validate_payload("abc", schema), [])
        self.assertTrue(validate_payload("abcd", schema))

    def test_pattern_searches_like_json_schema(self):
        schema = {"type": "string", "pattern": "^[a-z]+$"}
        self.assertEqual(validate_payload("abc", schema), [])
        self.assertTrue(validate_payload("Abc", schema))
        self.assertEqual(validate_payload("xaby", {"type": "string", "pattern": "ab"}), [])

    def test_type_union_and_null(self):
        schema = {"type": ["string", "null"], "pattern": "^a"}
        self.assertEqual(validate_payload(None, schema), [])
        self.assertEqual(validate_payload("ab", schema), [])
        self.assertTrue(validate_payload("b", schema))
        self.assertTrue(validate_payload(1, schema))
        self.assertTrue(validate_payload(0, {"type": "null"}))

    def test_maximum_min_properties_and_unique_items(self):
        self.assertTrue(validate_payload(3, {"type": "integer", "maximum": 2}))
        self.assertEqual(validate_payload(2, {"type": "integer", "maximum": 2}), [])
        self.assertTrue(validate_payload({}, {"type": "object", "minProperties": 1}))
        self.assertTrue(validate_payload([{"a": 1}, {"a": 1}], {"type": "array", "uniqueItems": True}))
        self.assertEqual(validate_payload([1, 2], {"type": "array", "uniqueItems": True}), [])

    def test_all_of_and_if_then_else(self):
        schema = {
            "allOf": [{"type": "object", "required": ["kind"]}],
            "if": {"type": "object", "required": ["kind"], "properties": {"kind": {"const": "a"}}},
            "then": {"type": "object", "properties": {"value": {"type": "integer"}}},
            "else": {"type": "object", "properties": {"value": {"type": "string"}}},
        }
        self.assertEqual(validate_payload({"kind": "a", "value": 1}, schema), [])
        self.assertTrue(validate_payload({"kind": "a", "value": "x"}, schema))
        self.assertEqual(validate_payload({"kind": "b", "value": "x"}, schema), [])
        self.assertTrue(validate_payload({"kind": "b", "value": 1}, schema))
        self.assertTrue(validate_payload({}, schema))

    def test_unsupported_keywords_are_not_used_by_contracts(self):
        supported = {
            "$schema",
            "$id",
            "title",
            "description",
            "type",
            "required",
            "properties",
            "additionalProperties",
            "items",
            "minItems",
            "maxItems",
            "enum",
            "const",
            "minLength",
            "maxLength",
            "minimum",
            "maximum",
            "pattern",
            "minProperties",
            "uniqueItems",
            "allOf",
            "if",
            "then",
            "else",
        }

        def walk(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    yield key
                    if key == "properties" and isinstance(value, dict):
                        for child in value.values():
                            yield from walk(child)
                    else:
                        yield from walk(value)
            elif isinstance(node, list):
                for item in node:
                    yield from walk(item)

        for path in sorted((ROOT / "schemas").glob("*.json")):
            with self.subTest(schema=path.name):
                used = set(walk(json.loads(path.read_text(encoding="utf-8"))))
                self.assertEqual(sorted(used - supported), [])


if __name__ == "__main__":
    unittest.main()
