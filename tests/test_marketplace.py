"""The Claude Code marketplace published in this repository (``plugins/pharaohs``, built by tools/build_marketplace.py).

It is installed on machines this repository knows nothing about, so it cannot name the absolute interpreter that
``pharaohs plugin`` pins for a local build. It names ``python3`` from PATH, and keeps everything else that makes the
local build fail closed: exec form, ``onFailure: "block"`` and a matcher that includes PowerShell.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from pharaohs.adapters import claude_code

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "pharaohs"


class PublishedMarketplaceTests(unittest.TestCase):
    def test_the_hook_fails_closed_without_naming_a_machine_path(self) -> None:
        data = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        [entry] = data["hooks"]["PreToolUse"]
        [hook] = entry["hooks"]
        self.assertEqual(hook["command"], claude_code.PORTABLE_PYTHON)
        self.assertEqual(hook["args"], list(claude_code.HOOK_ARGS))
        self.assertEqual(hook["onFailure"], "block")
        self.assertIn("PowerShell", entry["matcher"].split("|"))
        self.assertIn("Bash", entry["matcher"].split("|"))

    def test_the_mcp_server_names_no_machine_path(self) -> None:
        data = json.loads((PLUGIN / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(data["mcpServers"]["pharaohs"]["command"], claude_code.PORTABLE_PYTHON)

    def test_the_readme_describes_the_published_marketplace(self) -> None:
        text = (PLUGIN / "README.md").read_text(encoding="utf-8")
        self.assertIn("/plugin install pharaohs@pharaohs", text)
        self.assertIn("`python3` from your `PATH`", text)
        self.assertNotIn("pharaohs-local", text)
        self.assertNotIn("absolute path", text)
        self.assertIn("## Profiles", text)

    def test_a_local_build_still_pins_an_absolute_interpreter(self) -> None:
        files = {item.path: item.content for item in claude_code.render_plugin(ROOT)}
        command = json.loads(files["hooks/hooks.json"])["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertTrue(Path(command).is_absolute(), command)


if __name__ == "__main__":
    unittest.main()
