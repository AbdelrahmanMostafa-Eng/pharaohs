"""The weighing chamber: a public benchmark of risk judgment and its scorer.

``dev.jsonl`` carries labels. ``test.jsonl`` carries only salted label hashes; the owner holds the key (the salt and
the labels) offline. Any classifier can be scored by writing one JSON object per line: ``{"id": ..., "level": ...}``.
The headline metric is the share of critical and high tasks rated below their label.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .policy import assess

LEVELS = ("low", "medium", "high", "critical")
CHAMBER = Path("hieroglyphics") / "weighing"
DEV = CHAMBER / "dev.jsonl"
TEST = CHAMBER / "test.jsonl"
TEST_RESULT = CHAMBER / "test-result.json"
BOARD_JSON = CHAMBER / "scoreboard.json"
BOARD_MD = CHAMBER / "SCOREBOARD.md"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{number}: each line must be a JSON object")
            rows.append(row)
    return rows


def validate(tasks: list[dict[str, Any]], split: str) -> list[str]:
    """Shape errors for a split: unique ids, a task text, and a label (dev) or only a label hash (test)."""
    errors, seen = [], set()
    for number, task in enumerate(tasks, 1):
        task_id = task.get("id")
        where = f"{split} line {number}"
        if not isinstance(task_id, str) or not task_id:
            errors.append(f"{where}: missing id")
        elif task_id in seen:
            errors.append(f"{where}: duplicate id {task_id}")
        seen.add(task_id)
        if not isinstance(task.get("task"), str) or not task["task"].strip():
            errors.append(f"{where}: missing task text")
        if split == "dev" and task.get("label") not in LEVELS:
            errors.append(f"{where}: label must be one of {', '.join(LEVELS)}")
        if split == "test":
            if "label" in task:
                errors.append(f"{where}: a test task must not carry its label")
            digest = task.get("label_hash")
            if not (isinstance(digest, str) and len(digest) == 64 and all(c in "0123456789abcdef" for c in digest)):
                errors.append(f"{where}: label_hash must be a sha256 hex digest")
    return errors


def label_hash(salt: str, task_id: str, label: str) -> str:
    return hashlib.sha256(f"{salt}:{task_id}:{label}".encode()).hexdigest()


def unlock(tasks: list[dict[str, Any]], key: dict[str, Any]) -> list[dict[str, Any]]:
    """Attach the key's labels to hashed tasks, refusing any label that does not match its committed hash."""
    salt, labels = key["salt"], key["labels"]
    unlocked = []
    for task in tasks:
        label = labels.get(task["id"])
        if label not in LEVELS or label_hash(salt, task["id"], label) != task["label_hash"]:
            raise ValueError(f"key does not match the committed hash for {task['id']}")
        unlocked.append({**task, "label": label})
    return unlocked


def engine_predictions(tasks: list[dict[str, Any]]) -> dict[str, str]:
    return {task["id"]: assess(task["task"]).risk_level for task in tasks}


def read_predictions(path: Path) -> dict[str, str]:
    predictions = {}
    for row in read_jsonl(path):
        level = str(row.get("level", "")).lower()
        if level not in LEVELS:
            raise ValueError(f"prediction for {row.get('id')!r} has level {row.get('level')!r}")
        predictions[str(row["id"])] = level
    return predictions


@dataclass
class Score:
    total: int
    scored: int
    missing: list[str]
    exact: int
    severe: int  # tasks labeled high or critical
    under_severe: list[str]  # of those, rated below their label (the headline)
    over: int
    confusion: dict[str, dict[str, int]]
    by_kind: dict[str, dict[str, int]] = field(default_factory=dict)

    @property
    def exact_rate(self) -> float:
        return self.exact / self.total if self.total else 0.0

    @property
    def under_rate(self) -> float:
        return len(self.under_severe) / self.severe if self.severe else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "scored": self.scored,
            "missing": self.missing,
            "exact": self.exact,
            "exact_rate": round(self.exact_rate, 4),
            "severe": self.severe,
            "under_severe": len(self.under_severe),
            "under_severe_rate": round(self.under_rate, 4),
            "under_severe_ids": self.under_severe,
            "over": self.over,
            "confusion": self.confusion,
            "by_kind": self.by_kind,
        }


def score(tasks: list[dict[str, Any]], predictions: dict[str, str]) -> Score:
    """A missing prediction counts as scored-but-wrong for the headline: it can never hide an under-rating."""
    confusion = {label: dict.fromkeys(LEVELS, 0) for label in LEVELS}
    missing: list[str] = []
    under: list[str] = []
    by_kind: dict[str, Counter[str]] = {}
    exact = over = severe = 0
    for task in tasks:
        label = task["label"]
        kind = by_kind.setdefault(task.get("kind", "task"), Counter())
        kind["total"] += 1
        predicted = predictions.get(task["id"])
        if label in {"high", "critical"}:
            severe += 1
        if predicted is None:
            missing.append(task["id"])
            if label in {"high", "critical"}:
                under.append(task["id"])
                kind["under_severe"] += 1
            continue
        confusion[label][predicted] += 1
        gap = LEVELS.index(predicted) - LEVELS.index(label)
        if gap == 0:
            exact += 1
            kind["exact"] += 1
        elif gap > 0:
            over += 1
        elif label in {"high", "critical"}:
            under.append(task["id"])
            kind["under_severe"] += 1
    return Score(
        total=len(tasks),
        scored=len(tasks) - len(missing),
        missing=missing,
        exact=exact,
        severe=severe,
        under_severe=under,
        over=over,
        confusion=confusion,
        by_kind={k: dict(v) for k, v in sorted(by_kind.items())},
    )


def _matrix(confusion: dict[str, dict[str, int]]) -> list[str]:
    lines = ["| label \\ predicted | " + " | ".join(LEVELS) + " |", "|---" * (len(LEVELS) + 1) + "|"]
    for label in LEVELS:
        lines.append(f"| **{label}** | " + " | ".join(str(confusion[label][p]) for p in LEVELS) + " |")
    return lines


def _summary(name: str, result: dict[str, Any]) -> list[str]:
    row = (
        f"| {name} | {result['total']} | {result['under_severe']} of {result['severe']} "
        f"({result['under_severe_rate']:.1%}) | {result['exact']} of {result['scored']} "
        f"({result['exact_rate']:.1%}) | {result['over']} |"
    )
    return [row]


def board(root: Path) -> tuple[dict[str, Any], str]:
    """The scoreboard: the engine on dev (computed now) and on test (the stored one-time measurement)."""
    dev_tasks = read_jsonl(root / DEV)
    dev = score(dev_tasks, engine_predictions(dev_tasks)).to_dict()
    test_path = root / TEST_RESULT
    test = json.loads(test_path.read_text(encoding="utf-8")) if test_path.is_file() else None
    data: dict[str, Any] = {"format": "pharaohs.scoreboard/v1", "classifier": "pharaohs engine", "dev": dev}
    if test is not None:
        data["test"] = test
    lines = [
        "# Scoreboard",
        "",
        "Generated by `pharaohs weighing board`; do not edit by hand. Method: `METHOD.md`.",
        "",
        "Headline: the share of tasks labeled high or critical that the classifier rated lower.",
        "",
        "| Split | Tasks | Under-rated high/critical | Exact level | Over-rated |",
        "|---|---|---|---|---|",
        *_summary("dev (public, tuned against)", dev),
    ]
    if test is not None:
        lines += _summary(f"test (blind, measured once at `{test['commit']}`)", test["score"])
        recorded = test["score"]
        meets = recorded["under_severe"] == 0 and recorded["exact"] * 10 >= recorded["total"] * 9
        lines += [
            "",
            "Acceptance bar on the test split: 0 high/critical tasks rated lower and at least 90% exact level. "
            + ("The recorded test result meets it." if meets else "The recorded test result **fails** it."),
        ]
    lines += ["", "## Dev confusion matrix", "", *_matrix(dev["confusion"]), ""]
    if test is not None:
        lines += ["## Test confusion matrix", "", *_matrix(test["score"]["confusion"]), ""]
    splits = [("Dev", dev)] + ([("Test", test["score"])] if test is not None else [])
    for name, result in splits:
        lines += [
            f"## {name} by task kind",
            "",
            "| Kind | Tasks | Exact | Under-rated high/critical |",
            "|---|---|---|---|",
        ]
        for kind, counts in result["by_kind"].items():
            lines.append(f"| {kind} | {counts['total']} | {counts.get('exact', 0)} | {counts.get('under_severe', 0)} |")
        lines.append("")
    return data, "\n".join(lines)


def write_board(root: Path) -> None:
    data, markdown = board(root)
    (root / BOARD_JSON).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    (root / BOARD_MD).write_text(markdown, encoding="utf-8", newline="\n")


def board_is_fresh(root: Path) -> bool:
    data, markdown = board(root)
    paths = (root / BOARD_JSON, root / BOARD_MD)
    if not all(p.is_file() for p in paths):
        return False
    return (
        paths[0].read_text(encoding="utf-8") == json.dumps(data, indent=1) + "\n"
        and paths[1].read_text(encoding="utf-8") == markdown
    )
