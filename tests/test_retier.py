"""tools/retier_catalog.py: dry-run report, then an apply that touches only risk lines (plan task 1.7)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

from pharaohs.skilllib.registry import discover
from pharaohs.skilllib.riskcheck import understates_risk

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("retier_catalog", ROOT / "tools" / "retier_catalog.py")
assert _SPEC is not None and _SPEC.loader is not None
retier = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(retier)


def _skill(identifier: str, name: str, summary: str, risk: str = "low", confirmation: str = "never") -> str:
    domain, slug = identifier.split(".")
    return (
        f"---\nid: {identifier}\nname: {name}\nslug: {slug}\nversion: 0.1.0\nstatus: experimental\n"
        f"summary: {summary}\ndescription: Use when a request needs {name.lower()}.\n"
        f"domains:\n  - {domain}\ncapabilities:\n  - analysis\nskill_type: procedure\nkeywords:\n  - {slug}\n"
        f"inputs:\n  - request\noutputs:\n  - result\nrisk:\n  level: {risk}\n  confirmation: {confirmation}\n"
        f"compatible_harnesses:\n  - generic\n---\n# {name}\n\n## When to Use\n\nUse for {name.lower()}.\n\n"
        "## Verification\n\nCheck the result.\n"
    )


FIXTURES = {
    "data.run-database-migration": ("Run Database Migration", "Run a schema migration against the database."),
    "operations.deploy-service": ("Deploy Service", "Deploy the service to the target environment."),
    "writing.format-markdown-tables": ("Format Markdown Tables", "Align the columns of Markdown tables."),
}


def _repo(directory: str) -> Path:
    root = Path(directory)
    for identifier, (name, summary) in FIXTURES.items():
        domain, slug = identifier.split(".")
        path = root / "skills" / domain / slug / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(_skill(identifier, name, summary), encoding="utf-8")
    return root


def _snapshot(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in sorted(root.rglob("SKILL.md"))}


def _run(*argv: str) -> int:
    with contextlib.redirect_stdout(io.StringIO()):
        return retier.main(list(argv))


class RetierTests(unittest.TestCase):
    def test_dry_run_reports_and_changes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory)
            before = _snapshot(root)
            report = root / "out"
            self.assertEqual(_run("--root", str(root), "--report", str(report)), 0)
            self.assertEqual(_snapshot(root), before)
            payload = json.loads((report / "dry-run.json").read_text(encoding="utf-8"))
            markdown = (report / "dry-run.md").read_text(encoding="utf-8")
        ids = {item["id"] for item in payload["changes"]}
        self.assertEqual(ids, {"data.run-database-migration", "operations.deploy-service"})
        self.assertEqual(payload["total"], 2)
        self.assertIn("data or schema change", markdown)
        self.assertIn("operational or infrastructure impact", markdown)

    def test_apply_touches_only_risk_lines(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory)
            before = _snapshot(root)
            self.assertEqual(_run("--root", str(root), "--report", str(root / "out"), "--apply"), 0)
            after = _snapshot(root)
            records, _ = discover(root)
        changed_lines = set()
        for path, text in before.items():
            for old, new in zip(text.splitlines(), after[path].splitlines(), strict=True):
                if old != new:
                    changed_lines.add((old.split(":")[0], new.split(":")[0]))
        self.assertEqual(changed_lines, {("  level", "  level"), ("  confirmation", "  confirmation")})
        self.assertEqual(
            after["skills/writing/format-markdown-tables/SKILL.md"],
            before["skills/writing/format-markdown-tables/SKILL.md"],
        )
        self.assertEqual([record.id for record in records if understates_risk(record)], [])
        migrated = next(record for record in records if record.id == "data.run-database-migration")
        self.assertEqual((migrated.risk_level, migrated.confirmation), ("high", "explicit"))

    def test_apply_keeps_its_own_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory)
            _run("--root", str(root), "--report", str(root / "out"), "--apply")
            _run("--root", str(root), "--report", str(root / "out"))
            applied = json.loads((root / "out" / "applied.json").read_text(encoding="utf-8"))
            dry = json.loads((root / "out" / "dry-run.json").read_text(encoding="utf-8"))
        self.assertEqual((applied["total"], dry["total"]), (2, 0))

    def test_apply_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory)
            _run("--root", str(root), "--report", str(root / "out"), "--apply")
            once = _snapshot(root)
            _run("--root", str(root), "--report", str(root / "out"), "--apply")
            self.assertEqual(_snapshot(root), once)

    def test_apply_refuses_an_unexpected_risk_block(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory)
            path = root / "skills" / "operations" / "deploy-service" / "SKILL.md"
            path.write_text(
                path.read_text(encoding="utf-8").replace(
                    "risk:\n  level: low\n  confirmation: never", "risk:\n  confirmation: never\n  level: low"
                ),
                encoding="utf-8",
            )
            before = _snapshot(root)
            self.assertEqual(_run("--root", str(root), "--report", str(root / "out"), "--apply"), 1)
            self.assertEqual(_snapshot(root), before)
            # A refused apply changed nothing, so it must not leave a record saying it did.
            self.assertFalse((root / "out" / "applied.json").exists())
            self.assertFalse((root / "out" / "applied.md").exists())

    def test_apply_keeps_crlf_line_endings(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _repo(directory)
            path = root / "skills" / "operations" / "deploy-service" / "SKILL.md"
            original = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            path.write_bytes(original)
            self.assertEqual(_run("--root", str(root), "--report", str(root / "out"), "--apply"), 0)
            after = path.read_bytes()
        changed = [
            (old, new) for old, new in zip(original.split(b"\r\n"), after.split(b"\r\n"), strict=True) if old != new
        ]
        self.assertNotIn(b"\n", after.replace(b"\r\n", b""))
        self.assertEqual(len(changed), 2)
        self.assertTrue(all(new.startswith((b"  level:", b"  confirmation:")) for _, new in changed))


if __name__ == "__main__":
    unittest.main()
