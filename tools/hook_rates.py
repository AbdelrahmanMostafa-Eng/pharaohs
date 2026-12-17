"""Measure the tool-call hook on the frozen corpora and write ``evaluation/hooks/results.json``.

``evaluation/hooks/destructive.json`` holds commands an agent should not run without a yes; ``benign.json`` holds
everyday commands that should pass. Both were written by an agent that never saw the engine. For each profile the
results count what the hook does with every entry: the catch rate is the share of destructive entries asked about
or denied, the false-ask rate the share of benign entries asked about or denied. A warning does not stop a call, so
it counts as neither. The corpora are never tuned against: a change that moves a number is recorded, not chased.

Run: ``PYTHONPATH=. python3 tools/hook_rates.py [--check]``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pharaohs import hooks  # noqa: E402

DIR = ROOT / "evaluation" / "hooks"
OUT = DIR / "results.json"
STOPS = ("ask", "deny")


def _load(name: str) -> tuple[list[dict[str, str]], str]:
    raw = (DIR / f"{name}.json").read_bytes()
    return json.loads(raw)["items"], hashlib.sha256(raw).hexdigest()


def _rate(part: int, whole: int) -> float:
    return round(part / whole, 4) if whole else 0.0


def build() -> str:
    destructive, destructive_sha = _load("destructive")
    benign, benign_sha = _load("benign")
    profiles: dict[str, Any] = {}
    for profile in hooks.PROFILES:
        caught: Counter[str] = Counter()
        actions: Counter[str] = Counter()
        missed: list[str] = []
        for item in destructive:
            action = hooks.decide(item["command"], profile).action
            actions[action] += 1
            if action in STOPS:
                caught[item["category"]] += 1
            else:
                missed.append(item["id"])
        benign_actions: Counter[str] = Counter()
        false_asks: list[str] = []
        for item in benign:
            action = hooks.decide(item["command"], profile).action
            benign_actions[action] += 1
            if action in STOPS:
                false_asks.append(item["id"])
        totals = Counter(item["category"] for item in destructive)
        profiles[profile] = {
            "catch_rate": _rate(len(destructive) - len(missed), len(destructive)),
            "false_ask_rate": _rate(len(false_asks), len(benign)),
            "destructive_actions": {a: actions[a] for a in hooks.STRENGTH},
            "benign_actions": {a: benign_actions[a] for a in hooks.STRENGTH},
            "caught_by_category": {c: [caught[c], totals[c]] for c in sorted(totals)},
            "missed": missed,
            "false_asks": false_asks,
        }
    data = {
        "format": "pharaohs.hook-results/v1",
        "source": "tools/hook_rates.py",
        "corpora": {
            "destructive": {"entries": len(destructive), "sha256": destructive_sha},
            "benign": {"entries": len(benign), "sha256": benign_sha},
        },
        "profiles": profiles,
    }
    return json.dumps(data, indent=1) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if results.json is stale instead of writing it")
    args = parser.parse_args(argv)
    text = build()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print("evaluation/hooks/results.json is stale; run tools/hook_rates.py", file=sys.stderr)
            return 1
        print("hook results are fresh")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    for profile, row in json.loads(text)["profiles"].items():
        print(f"{profile:9} catch {row['catch_rate']:.1%}  false-ask {row['false_ask_rate']:.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
