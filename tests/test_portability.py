"""Source rules that keep output identical on Windows, macOS and Linux."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
SOURCES = sorted([*(ROOT / "pharaohs").rglob("*.py"), *(ROOT / "tools").glob("*.py")])


def _keywords(call: ast.Call) -> set[str]:
    return {keyword.arg for keyword in call.keywords if keyword.arg}


def _writes_text(call: ast.Call) -> bool:
    function = call.func
    if isinstance(function, ast.Attribute) and function.attr == "write_text":
        return True
    is_open = (isinstance(function, ast.Name) and function.id == "open") or (
        isinstance(function, ast.Attribute) and function.attr == "open" and not isinstance(function.value, ast.Name)
    )
    if not is_open:
        return False
    mode = call.args[1] if len(call.args) > 1 else next((k.value for k in call.keywords if k.arg == "mode"), None)
    return (
        isinstance(mode, ast.Constant)
        and isinstance(mode.value, str)
        and "b" not in mode.value
        and (any(flag in mode.value for flag in "wax+"))
    )


class PortabilityTests(unittest.TestCase):
    def test_text_writes_name_their_newline(self) -> None:
        # Without newline="\n", Windows writes CRLF and generated files differ from the ones made on Linux.
        missing = []
        for source in SOURCES:
            tree = ast.parse(source.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and _writes_text(node) and "newline" not in _keywords(node):
                    missing.append(f"{source.relative_to(ROOT).as_posix()}:{node.lineno}")
        self.assertEqual(missing, [])

    def test_sources_were_found(self) -> None:
        self.assertGreater(len(SOURCES), 20)


if __name__ == "__main__":
    unittest.main()
