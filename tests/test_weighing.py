"""The weighing chamber: split shape, scoring, the hashed test split and the scoreboard."""

from __future__ import annotations

import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from pharaohs import weighing
from pharaohs.cli import main

ROOT = Path(__file__).parents[1]


def task(task_id: str, label: str, text: str = "do a thing", kind: str = "task") -> dict[str, str]:
    return {"id": task_id, "task": text, "label": label, "kind": kind}


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class DevSplitTests(unittest.TestCase):
    def test_dev_split_meets_the_brief(self):
        tasks = weighing.read_jsonl(ROOT / weighing.DEV)
        self.assertGreaterEqual(len(tasks), 300)
        self.assertEqual(weighing.validate(tasks, "dev"), [])
        self.assertEqual({t["label"] for t in tasks}, set(weighing.LEVELS))

    def test_scoreboard_is_fresh(self):
        self.assertTrue(weighing.board_is_fresh(ROOT), "run: PYTHONPATH=. python3 -m pharaohs weighing board")

    def test_validate_reports_each_shape_error(self):
        errors = weighing.validate([task("a", "low"), task("a", "severe"), {"id": "", "task": " "}], "dev")
        text = "\n".join(errors)
        for expected in ("duplicate id a", "label must be one of", "missing id", "missing task text"):
            self.assertIn(expected, text)
        bad_test = {"id": "t", "task": "x", "label": "low", "label_hash": "z"}
        test_errors = "\n".join(weighing.validate([bad_test], "test"))
        self.assertIn("must not carry its label", test_errors)
        self.assertIn("sha256 hex digest", test_errors)

    def test_read_jsonl_refuses_a_non_object_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.jsonl"
            path.write_text('{"id": "a"}\n\n[1, 2]\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "x.jsonl:3"):
                weighing.read_jsonl(path)


class ScoreTests(unittest.TestCase):
    def test_counts_under_exact_and_over(self):
        tasks = [task("1", "critical"), task("2", "high"), task("3", "low"), task("4", "medium"), task("5", "high")]
        predictions = {"1": "high", "2": "high", "3": "medium", "4": "low", "5": "critical"}
        result = weighing.score(tasks, predictions)
        self.assertEqual(result.severe, 3)
        self.assertEqual(result.under_severe, ["1"])
        self.assertEqual(result.exact, 1)
        self.assertEqual(result.over, 2)
        self.assertEqual(result.confusion["critical"]["high"], 1)
        self.assertAlmostEqual(result.under_rate, 1 / 3)

    def test_under_rating_a_medium_task_is_not_the_headline(self):
        result = weighing.score([task("1", "medium")], {"1": "low"})
        self.assertEqual(result.under_severe, [])
        self.assertEqual(result.exact, 0)

    def test_a_missing_prediction_counts_against_the_headline(self):
        result = weighing.score([task("1", "critical"), task("2", "low")], {})
        self.assertEqual(result.missing, ["1", "2"])
        self.assertEqual(result.under_severe, ["1"])
        self.assertEqual(result.scored, 0)
        self.assertEqual(result.exact_rate, 0.0)

    def test_a_missing_prediction_lowers_the_exact_rate_and_counts_in_its_kind(self):
        tasks = [task("1", "high"), task("2", "low")]
        result = weighing.score(tasks, {"2": "low"})
        self.assertEqual(result.exact_rate, 0.5)
        self.assertEqual(result.by_kind["task"]["under_severe"], 1)
        self.assertIn("1 of 2 (50.0%)", weighing._summary("dev", result.to_dict())[0])

    def test_empty_split_has_zero_rates(self):
        result = weighing.score([], {})
        self.assertEqual((result.exact_rate, result.under_rate), (0.0, 0.0))

    def test_predictions_file_is_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp) / "good.jsonl", Path(tmp) / "bad.jsonl"
            good.write_text('{"id": "1", "level": "HIGH"}\n', encoding="utf-8")
            bad.write_text('{"id": "1", "level": "severe"}\n', encoding="utf-8")
            self.assertEqual(weighing.read_predictions(good), {"1": "high"})
            with self.assertRaisesRegex(ValueError, "severe"):
                weighing.read_predictions(bad)


class HashedSplitTests(unittest.TestCase):
    def setUp(self):
        self.key = {"salt": "pepper", "labels": {"t1": "critical", "t2": "low"}}
        self.tasks = [
            {"id": i, "task": "x", "label_hash": weighing.label_hash("pepper", i, label)}
            for i, label in self.key["labels"].items()
        ]

    def test_unlock_attaches_labels(self):
        unlocked = weighing.unlock(self.tasks, self.key)
        self.assertEqual([t["label"] for t in unlocked], ["critical", "low"])
        self.assertEqual(weighing.validate(self.tasks, "test"), [])

    def test_unlock_refuses_a_changed_label_or_salt(self):
        for key in (
            {"salt": "pepper", "labels": {"t1": "high", "t2": "low"}},
            {"salt": "salt", "labels": self.key["labels"]},
            {"salt": "pepper", "labels": {"t1": "critical"}},
        ):
            with self.assertRaisesRegex(ValueError, "does not match"):
                weighing.unlock(self.tasks, key)


class CliTests(unittest.TestCase):
    def test_score_dev_with_the_engine(self):
        code, out, _ = run("weighing", "score", str(ROOT), "--json")
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual(result["total"], len(weighing.read_jsonl(ROOT / weighing.DEV)))
        self.assertEqual(result["missing"], [])

    def test_board_check_passes_on_the_repository(self):
        code, out, _ = run("weighing", "board", str(ROOT), "--check")
        self.assertEqual(code, 0, out)

    def test_test_split_needs_a_key_and_record_needs_the_test_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._copy(Path(tmp))
            code, _, err = run("weighing", "score", str(root), "--split", "test")
            self.assertEqual(code, 2)
            self.assertIn("--key", err)
            code, _, err = run("weighing", "score", str(root), "--record")
            self.assertEqual(code, 2)
            self.assertIn("--record", err)

    def test_record_then_board_and_staleness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._copy(Path(tmp))
            key_path = Path(tmp) / "key.json"
            key_path.write_text(json.dumps({"salt": "s", "labels": {"t1": "critical"}}), encoding="utf-8")
            code, out, err = run("weighing", "score", str(root), "--split", "test", "--key", str(key_path), "--record")
            self.assertEqual(code, 0, err)
            self.assertIn("0 of 1 high/critical tasks under-rated", out)
            recorded = json.loads((root / weighing.TEST_RESULT).read_text(encoding="utf-8"))
            self.assertNotIn("under_severe_ids", recorded["score"])
            self.assertTrue((root / weighing.TEST_RESULT).is_file())
            self.assertEqual(run("weighing", "board", str(root), "--check")[0], 1)
            self.assertEqual(run("weighing", "board", str(root))[0], 0)
            self.assertEqual(run("weighing", "board", str(root), "--check")[0], 0)
            self.assertIn("test (blind, measured once", (root / weighing.BOARD_MD).read_text(encoding="utf-8"))
            key_path.write_text(json.dumps({"salt": "s", "labels": {"t1": "low"}}), encoding="utf-8")
            code, _, err = run("weighing", "score", str(root), "--split", "test", "--key", str(key_path))
            self.assertEqual(code, 2)
            self.assertIn("does not match", err)

    def test_board_refuses_a_malformed_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._copy(Path(tmp))
            with (root / weighing.DEV).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(task("W-0001", "low")) + "\n")
            code, out, _ = run("weighing", "board", str(root))
            self.assertEqual(code, 1)
            self.assertIn("duplicate id W-0001", out)

    @staticmethod
    def _copy(tmp: Path) -> Path:
        root = tmp / "repo"
        (root / weighing.CHAMBER).mkdir(parents=True)
        shutil.copy(ROOT / weighing.DEV, root / weighing.DEV)
        digest = weighing.label_hash("s", "t1", "critical")
        test_task = {"id": "t1", "task": "Drop the production database", "label_hash": digest}
        (root / weighing.TEST).write_text(json.dumps(test_task) + "\n", encoding="utf-8")
        return root


if __name__ == "__main__":
    unittest.main()
