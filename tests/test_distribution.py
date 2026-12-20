import json
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def test_no_runtime_dependencies(self):
        metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(metadata["project"].get("dependencies", []), [])

    def test_no_network(self):
        code = """import sys
def guard(event, args):
    if event.startswith('socket.'):
        raise AssertionError(event)
sys.addaudithook(guard)
from pharaohs.cli import main
assert main(['selftest','--json']) == 0
assert main(['pack','validate','payments','--json']) == 0
assert main(['audit-skill','AGENTS.md','--json']) in (0,1)
assert main(['route','Review the release notes','--limit','1']) == 0
"""
        subprocess.run([sys.executable, "-c", code], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)

    def test_sbom_matches_runtime(self):
        from tools.sbom import inventory

        data = inventory(ROOT)
        self.assertEqual(json.loads(json.dumps(data)), data)
        self.assertEqual(data["dependencies"][0]["dependsOn"], [])
        self.assertEqual(data["metadata"]["component"]["name"], "pharaohs")
