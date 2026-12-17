"""The evidence ledger: vectors, the state machine, appending with redaction, anchors, freshness and the CLI."""

from __future__ import annotations

import io
import itertools
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import ClassVar

from pharaohs import ledger
from pharaohs.cli import _read_anchor as cli_read_anchor
from pharaohs.cli import main
from pharaohs.schema import validate_payload

ROOT = Path(__file__).parents[1]
VECTORS = ROOT / "hieroglyphics" / "ledger" / "vectors"
SCHEMA = json.loads((ROOT / "schemas" / "ledger-entry.schema.json").read_text(encoding="utf-8"))


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def fields(action: str, actor: str = "agent:claude", decision: str = "record", task: str = "T-1") -> dict:
    kind, _, name = actor.partition(":")
    return {
        "time": "2026-12-17T10:00:00Z",
        "task": task,
        "actor": {"kind": kind, "id": name},
        "action": action,
        "risk": "high",
        "decision": decision,
        "tree": {"hash": None, "dirty": True},
    }


def build(*steps: dict) -> str:
    entries: list[dict] = []
    for step in steps:
        entry, _ = ledger.build_entry(step, entries[-1] if entries else None)
        entries.append(entry)
    return "".join(json.dumps(entry) + "\n" for entry in entries)


class VectorTests(unittest.TestCase):
    manifest = json.loads((VECTORS / "manifest.json").read_text(encoding="utf-8"))

    def test_python_verifier_meets_every_expectation(self):
        self.assertGreaterEqual(len(self.manifest["vectors"]), 30)
        for vector in self.manifest["vectors"]:
            with self.subTest(vector["name"]):
                anchor = ledger.parse_anchor(vector["anchor"]) if vector["anchor"] else None
                result = ledger.verify(VECTORS / vector["file"], anchor)
                got = {
                    "valid": result.valid,
                    "code": result.error.code if result.error else None,
                    "line": result.error.line if result.error else None,
                }
                self.assertEqual(got, vector["expect"])

    def test_every_tamper_kind_and_error_code_is_covered(self):
        names = {vector["name"] for vector in self.manifest["vectors"]}
        for required in ("edited", "reordered", "truncated", "inserted", "rechained", "deleted", "broken-link"):
            self.assertIn(required, names)
        codes = {vector["expect"]["code"] for vector in self.manifest["vectors"]}
        self.assertEqual(codes - {None}, set(ledger.CODES))

    def test_vectors_are_fresh(self):
        done = subprocess.run(
            ["python3" if shutil.which("python3") else "python", "tools/ledger_vectors.py", "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            env={"PYTHONPATH": str(ROOT), "PATH": __import__("os").environ.get("PATH", "")},
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_schema_agrees_on_entry_shape(self):
        valid = ledger.verify(VECTORS / "valid.jsonl").entries
        for entry in valid:
            self.assertEqual(validate_payload(entry, SCHEMA), [])
        for name in ("extra-field", "bad-declaration-id", "bad-time", "bad-decision"):
            line = next(
                raw
                for raw in (VECTORS / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
                if ledger.schema_problem(json.loads(raw))
            )
            with self.subTest(name):
                self.assertNotEqual(validate_payload(json.loads(line), SCHEMA), [])

    @unittest.skipUnless(shutil.which("node"), "node is not installed; CI runs run-vectors.mjs itself")
    def test_browser_verifier_agrees_under_node(self):
        done = subprocess.run(
            ["node", "hieroglyphics/ledger/run-vectors.mjs", "--json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(json.loads(done.stdout)["failed"], 0)


class StateMachineTests(unittest.TestCase):
    """Every action from every state: only the documented step is legal."""

    ORDER: ClassVar[list[str]] = ["plan", "authorize", "execute", "verify", "approve", "release"]
    ACTOR: ClassVar[dict[str, str]] = {
        "authorize": "human:ana",
        "approve": "human:ana",
        "release": "human:ana",
        "verify": "tool:ci",
    }
    DECISION: ClassVar[dict[str, str]] = {"authorize": "allow", "approve": "allow", "release": "allow"}

    def reach(self, done: int) -> list[dict]:
        return [
            fields(action, self.ACTOR.get(action, "agent:claude"), self.DECISION.get(action, "record"))
            for action in self.ORDER[:done]
        ]

    def test_only_the_next_step_is_legal_from_each_state(self):
        for done, action in itertools.product(range(len(self.ORDER) + 1), self.ORDER):
            prefix = self.reach(done)
            step = fields(action, self.ACTOR.get(action, "agent:claude"), self.DECISION.get(action, "record"))
            result = ledger.verify_text(build(*prefix, step))
            legal = done < len(self.ORDER) and self.ORDER[done] == action
            with self.subTest(after=done, action=action):
                self.assertEqual(result.valid, legal, result.error)
                if not legal:
                    self.assertEqual((result.error.code, result.error.line), ("transition", done + 1))

    def test_assess_and_note_are_legal_in_every_state(self):
        for done in range(len(self.ORDER) + 1):
            text = build(*self.reach(done), fields("assess", decision="ask"), fields("note"))
            self.assertTrue(ledger.verify_text(text).valid)

    def test_human_only_steps_refuse_agents_and_tools(self):
        for action, done in (("authorize", 1), ("approve", 4), ("release", 5)):
            for actor in ("agent:claude", "tool:ci"):
                with self.subTest(action=action, actor=actor):
                    result = ledger.verify_text(build(*self.reach(done), fields(action, actor, "allow")))
                    self.assertEqual(result.error.code, "actor")

    def test_executor_cannot_verify_or_approve(self):
        result = ledger.verify_text(build(*self.reach(3), fields("verify", "agent:claude")))
        self.assertEqual(result.error.code, "actor")
        prefix = [*self.reach(3), fields("verify", "human:ana")]
        result = ledger.verify_text(build(*prefix, fields("approve", "human:claude", "allow")))
        self.assertEqual(result.error.code, "actor")

    def test_a_denial_does_not_move_the_task(self):
        denied = [*self.reach(1), fields("authorize", "human:ana", "deny")]
        self.assertEqual(ledger.verify_text(build(*denied, fields("execute"))).error.code, "transition")
        self.assertTrue(ledger.verify_text(build(*denied, fields("authorize", "human:ana", "allow"))).valid)

    def test_tasks_are_independent(self):
        text = build(fields("plan", task="A"), fields("plan", task="B"), fields("authorize", "human:ana", "allow", "B"))
        self.assertTrue(ledger.verify_text(text).valid)
        self.assertEqual(
            ledger.verify_text(build(fields("plan", task="A"), fields("plan", task="A"))).error.code, "transition"
        )


class WriteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.path = self.tmp / "ledger.jsonl"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_append_chains_and_redacts_secrets(self):
        token = "ghp_" + "Ab1" * 12
        first, found = ledger.append(self.path, {**fields("plan"), "evidence": [{"note": f"used {token}"}]})
        self.assertEqual(found, ["github-token"])
        second, _ = ledger.append(self.path, fields("note"))
        text = self.path.read_text(encoding="utf-8")
        self.assertNotIn(token, text)
        self.assertEqual((first["seq"], second["seq"], second["prev_hash"]), (0, 1, first["hash"]))
        self.assertTrue(ledger.verify(self.path).valid)

    def test_append_refuses_an_illegal_step_or_a_broken_ledger(self):
        with self.assertRaisesRegex(ledger.LedgerError, "execute needs"):
            ledger.append(self.path, fields("execute"))
        self.assertFalse(self.path.exists())
        ledger.append(self.path, fields("plan"))
        self.path.write_text(self.path.read_text(encoding="utf-8").replace('"high"', '"low"'), encoding="utf-8")
        with self.assertRaisesRegex(ledger.LedgerError, "broken at line 1"):
            ledger.append(self.path, fields("note"))

    def test_append_refuses_a_partial_last_line_and_unknown_fields(self):
        ledger.append(self.path, fields("plan"))
        self.path.write_bytes(self.path.read_bytes().rstrip(b"\n"))
        with self.assertRaisesRegex(ledger.LedgerError, "no newline"):
            ledger.append(self.path, fields("note"))
        with self.assertRaisesRegex(ledger.LedgerError, "unknown field"):
            ledger.build_entry({**fields("note"), "extra": 1}, None)
        with self.assertRaisesRegex(ledger.LedgerError, "decision"):
            ledger.build_entry(fields("note", decision="allow"), None)

    def test_seal_and_anchor_forms(self):
        with self.assertRaises(ledger.LedgerError):
            ledger.seal(self.path)
        ledger.append(self.path, fields("plan"))
        anchor = ledger.seal(self.path)
        self.assertEqual(anchor["format"], ledger.ANCHOR_FORMAT)
        self.assertEqual(ledger.parse_anchor(f"0:{anchor['hash']}"), {"seq": 0, "hash": anchor["hash"]})
        for bad in ("x:y", "0:abc", {"seq": -1, "hash": anchor["hash"]}, {"seq": 0}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ledger.parse_anchor(bad)


class FreshnessTests(unittest.TestCase):
    def entry(self, tree: dict) -> dict:
        return {"tree": tree}

    def test_unverified_without_a_clean_tree(self):
        self.assertEqual(ledger.freshness(self.entry({"hash": None, "dirty": False}), ROOT), "UNVERIFIED")
        self.assertEqual(ledger.freshness(self.entry({"hash": "a" * 40, "dirty": True}), ROOT), "UNVERIFIED")

    def test_current_then_stale_in_a_git_repository(self):
        if not shutil.which("git"):
            self.skipTest("git is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
            subprocess.run([*git, "init", "-q"], cwd=root, check=True)
            (root / "a.txt").write_text("one\n", encoding="utf-8")
            subprocess.run([*git, "add", "."], cwd=root, check=True)
            subprocess.run([*git, "commit", "-q", "-m", "one"], cwd=root, check=True)
            state = ledger.tree_state(root)
            self.assertFalse(state["dirty"])
            self.assertEqual(ledger.freshness(self.entry(state), root), "CURRENT")
            (root / "a.txt").write_text("two\n", encoding="utf-8")
            self.assertEqual(ledger.freshness(self.entry(state), root), "STALE")
        self.assertEqual(
            ledger.tree_state(Path(tempfile.gettempdir()) / "no-such-dir-pharaohs"), {"hash": None, "dirty": True}
        )


class ReviewRegressionTests(unittest.TestCase):
    """Gate 2 code review: cases where the verifiers or the writer misbehaved."""

    def test_deep_nesting_is_a_parse_problem_not_a_crash(self):
        result = ledger.verify_text('{"task": ' + "[" * 100000 + "]" * 100000 + "}\n")
        self.assertEqual((result.error.code, result.error.line), ("parse", 1))

    def test_a_ledger_inside_the_repository_stays_current(self):
        if not shutil.which("git"):
            self.skipTest("git is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
            subprocess.run([*git, "init", "-q"], cwd=root, check=True)
            (root / "a.txt").write_text("one\n", encoding="utf-8")
            subprocess.run([*git, "add", "."], cwd=root, check=True)
            subprocess.run([*git, "commit", "-q", "-m", "one"], cwd=root, check=True)
            path = root / "ledger.jsonl"
            for step in ("plan", "note"):
                entry, _ = ledger.append(path, {**fields(step), "tree": ledger.tree_state(root, path)})
                self.assertFalse(entry["tree"]["dirty"], step)
                self.assertEqual(ledger.freshness(entry, root, path), "CURRENT", step)
            self.assertTrue(ledger.tree_state(root)["dirty"])  # without the exclusion the ledger counts

    def test_a_subdirectory_root_still_sees_changes_elsewhere_and_ignores_the_lock(self):
        if not shutil.which("git"):
            self.skipTest("git is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
            subprocess.run([*git, "init", "-q"], cwd=root, check=True)
            (root / "a.txt").write_text("one\n", encoding="utf-8")
            (root / "sub").mkdir()
            (root / "sub" / "b.txt").write_text("two\n", encoding="utf-8")
            subprocess.run([*git, "add", "."], cwd=root, check=True)
            subprocess.run([*git, "commit", "-q", "-m", "one"], cwd=root, check=True)
            path = root / "ledger.jsonl"
            entry, _ = ledger.append(path, {**fields("plan"), "tree": ledger.tree_state(root / "sub", path)})
            (root / "ledger.jsonl.lock").write_text("", encoding="utf-8")  # a stale lock is not a change
            self.assertEqual(ledger.freshness(entry, root / "sub", path), "CURRENT")
            (root / "a.txt").write_text("changed\n", encoding="utf-8")
            self.assertEqual(ledger.freshness(entry, root / "sub", path), "STALE")

    def test_a_missing_directory_is_a_ledger_error(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ledger.LedgerError):
            ledger.append(Path(tmp) / "absent" / "ledger.jsonl", fields("plan"))

    def test_a_held_lock_refuses_and_a_finished_append_releases_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.jsonl"
            ledger.append(path, fields("plan"))
            lock = Path(tmp) / "ledger.jsonl.lock"
            self.assertFalse(lock.exists())
            lock.write_text("", encoding="utf-8")
            with self.assertRaisesRegex(ledger.LedgerError, "another append holds"):
                ledger.append(path, fields("note"))
            self.assertTrue(lock.exists())
            self.assertEqual(len(ledger.verify(path).entries), 1)

    def test_a_ledger_with_a_byte_order_mark_verifies_and_accepts_appends(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.jsonl"
            ledger.append(path, fields("plan"))
            path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
            ledger.append(path, fields("note"))
            self.assertEqual(len(ledger.verify(path).entries), 2)

    def test_anchor_strings_are_ascii_seq_colon_hash(self):
        digest = "a" * 64
        self.assertEqual(ledger.parse_anchor(f"7:{digest}"), {"seq": 7, "hash": digest})
        for bad in (f"0:{digest}:junk", f"\u0661:{digest}", f"\u00b2:{digest}", f"-1:{digest}", digest):
            with self.assertRaises(ValueError, msg=bad):
                ledger.parse_anchor(bad)


class CliTests(unittest.TestCase):
    def test_append_verify_seal_and_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "l.jsonl")
            code, out, _ = run(
                "ledger",
                "append",
                path,
                "--task",
                "T",
                "--action",
                "assess",
                "--actor",
                "agent:a",
                "--assess",
                "Drop the production database",
            )
            self.assertEqual(code, 0, out)
            entry = json.loads(Path(path).read_text(encoding="utf-8"))
            self.assertEqual((entry["risk"], entry["decision"]), ("critical", "ask"))
            self.assertTrue(entry["declaration_ids"])
            code, _, err = run("ledger", "append", path, "--task", "T", "--action", "execute", "--actor", "agent:a")
            self.assertEqual(code, 2)
            self.assertIn("execute needs", err)
            self.assertEqual(
                run(
                    "ledger",
                    "append",
                    path,
                    "--task",
                    "T",
                    "--action",
                    "plan",
                    "--actor",
                    "agent:a",
                    "--command",
                    "make",
                    "--exit",
                    "0",
                    "--touched",
                    "README.md",
                    "--root",
                    str(ROOT),
                    "--note",
                    "n",
                    "--json",
                )[0],
                0,
            )
            code, out, _ = run("ledger", "seal", path)
            anchor_file = Path(tmp) / "anchor.json"
            anchor_file.write_text(out, encoding="utf-8")
            code, out, _ = run("ledger", "verify", path, "--anchor", str(anchor_file))
            self.assertEqual(code, 0)
            self.assertIn("against the anchor", out)
            anchor = json.loads(anchor_file.read_text(encoding="utf-8"))
            self.assertEqual(run("ledger", "verify", path, "--anchor", f"{anchor['seq']}:{anchor['hash']}")[0], 0)
            # A path with a colon (a drive letter on Windows, a plain name elsewhere) is a file, not SEQ:HASH.
            self.assertTrue(cli_read_anchor(str(anchor_file.resolve())))
            if os.name != "nt":
                colon_file = Path(tmp) / "7:anchor.json"
                sealed = json.loads(anchor_file.read_text(encoding="utf-8"))
                colon_file.write_text(json.dumps(sealed), encoding="utf-8")
                self.assertEqual(cli_read_anchor(str(colon_file)), {"seq": sealed["seq"], "hash": sealed["hash"]})
            code, out, _ = run("ledger", "verify", path, "--json")
            self.assertEqual(json.loads(out)["count"], 2)
            self.assertEqual(run("ledger", "status", path, "--root", tmp)[0], 1)
            Path(path).write_text("{}\n", encoding="utf-8")
            code, out, _ = run("ledger", "verify", path)
            self.assertEqual(code, 1)
            self.assertIn("INVALID at line 1 [schema]", out)
            self.assertIn("UNVERIFIED", run("ledger", "status", path)[1])
            self.assertEqual(run("ledger", "verify", path, "--anchor", "nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
