import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from test_cli import VALID_SKILL

from pharaohs.cli import main
from pharaohs.schema import validate_payload

ROOT = Path(__file__).resolve().parents[1]


class ExistingOutputContracts(unittest.TestCase):
    def test_phase_one_formats(self):
        defs = json.loads((ROOT / "schemas/cli/phase-1-outputs.schema.json").read_bytes())["$defs"]
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            root = Path(tmp)
            for name in ("AGENTS.md", "README.md", "LICENSE", "CONTRIBUTING.md", "pyproject.toml"):
                shutil.copyfile(ROOT / name, root / name)
            shutil.copytree(ROOT / "schemas", root / "schemas")
            path = root / "skills/testing/example-skill/SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text(VALID_SKILL, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["index", "."]), 0)
            cases = {
                "validate": ["validate"],
                "skills": ["skills"],
                "search": ["search", "testing"],
                "route": ["route", "testing"],
                "inspect": ["inspect", "testing.example-skill"],
                "evaluate": ["evaluate", str(ROOT / "evaluation/scenarios.json")],
                "doctor": ["doctor"],
                "evidence": ["evidence", str(ROOT / "examples/evidence/verified-change.json")],
                "scan": ["scan", "AGENTS.md"],
                "scan-pins": ["scan", "--pins", "AGENTS.md"],
                "quality": ["quality"],
                "quality-summary": ["quality", "--summary"],
                "duplicates": ["duplicates"],
                "coverage": ["coverage"],
                "relationships": ["relationships"],
                "packs": ["packs"],
            }
            routing = ROOT / "evaluation/routing/dev.json"
            actual = json.loads(routing.read_bytes())
            item = actual["scenarios"][0].copy()
            item.update(id="q", query="testing", expected=["testing.example-skill"])
            data = {"format": actual["format"], "scenarios": [item]}
            (root / "routing.json").write_text(json.dumps(data), encoding="utf-8")
            cases["evaluate-routing"] = ["evaluate", "--routing", "routing.json"]
            self.assertEqual(set(cases), set(defs))
            for name, args in cases.items():
                with self.subTest(command=name):
                    stream = io.StringIO()
                    with contextlib.redirect_stdout(stream):
                        main([*args, "--json"])
                    self.assertEqual(validate_payload(json.loads(stream.getvalue()), defs[name]), [])
