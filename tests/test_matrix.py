"""The harness matrix comes from evidence only: a label never outruns its result file."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("generate_matrix", ROOT / "tools" / "generate_matrix.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["generate_matrix"] = module
    spec.loader.exec_module(module)
    return module


class MatrixTests(unittest.TestCase):
    tool: ModuleType

    @classmethod
    def setUpClass(cls) -> None:
        cls.tool = load_tool()

    def harness(self) -> dict[str, Any]:
        return {
            "id": "fake",
            "name": "Fake",
            "sources": ["https://example.com/docs"],
            "capabilities": {"skills_dir": ".fake/skills", "rules_file": "AGENTS.md"},
            "unverified": [],
        }

    def with_result(self, result: dict[str, Any] | None) -> dict[str, Any]:
        saved = self.tool.RESULTS, self.tool.ROOT
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            setattr(self.tool, "ROOT", root)  # noqa: B010 - module attributes the tool reads
            setattr(self.tool, "RESULTS", root / "reports" / "rosetta")  # noqa: B010
            if result is not None:
                path = self.tool.RESULTS / "fake" / "result.json"
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps(result), encoding="utf-8", newline="\n")
            try:
                entry: dict[str, Any] = self.tool._entry(self.harness())
                return entry
            finally:
                setattr(self.tool, "RESULTS", saved[0])  # noqa: B010
                setattr(self.tool, "ROOT", saved[1])  # noqa: B010

    def test_the_committed_matrix_is_fresh(self) -> None:
        self.assertEqual(self.tool.build(), (ROOT / "hieroglyphics/rosetta/matrix.json").read_text(encoding="utf-8"))

    def test_verified_needs_every_step_passed(self) -> None:
        passed = [{"step": "install", "status": "passed"}, {"step": "model-session", "status": "passed"}]
        entry = self.with_result({"label": "verified", "steps": passed})
        self.assertEqual(entry["label"], "verified")
        self.assertEqual(entry["evidence"]["result"], "reports/rosetta/fake/result.json")
        self.assertEqual(len(entry["evidence"]["sha256"]), 64)
        claimed = [{"step": "install", "status": "passed"}, {"step": "model-session", "status": "not run"}]
        entry = self.with_result({"label": "verified", "steps": claimed})
        self.assertEqual(entry["label"], "documented")
        self.assertIn("model-session not run", entry["reason"])
        self.assertEqual(self.with_result({"label": "verified", "steps": []})["label"], "documented")

    def test_without_a_result(self) -> None:
        self.assertEqual(self.with_result(None)["label"], "documented")
        snippet = self.harness()
        snippet["unverified"] = ["skills_dir"]
        self.assertEqual(self.tool._entry(snippet)["label"], "generic")
        unknown = self.harness()
        unknown["capabilities"]["rules_file"] = None
        self.assertIn("not established: rules_file", self.tool._entry(unknown)["reason"])

    def test_every_floor_harness_has_a_label_and_generic_ones_a_reason(self) -> None:
        matrix = json.loads((ROOT / "hieroglyphics/rosetta/matrix.json").read_text(encoding="utf-8"))
        self.assertEqual(len(matrix["floor"]), 33)
        for row in matrix["floor"]:
            self.assertIn(row["label"], {"verified", "documented", "generic"})
            if row["harness"] == "generic":
                self.assertTrue(row["reason"])
        for entry in matrix["harnesses"]:
            if entry["label"] == "verified":
                path = ROOT / entry["evidence"]["result"]
                self.assertTrue(path.is_file(), path)


if __name__ == "__main__":
    unittest.main()
