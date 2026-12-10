"""Sweep the router's confidence threshold over a routing scenario file.

Usage: python3 tools/routing_curve.py [scenarios.json] [--root .]

Prints recall@3, MRR and no-match precision per threshold, as a Markdown table,
so the threshold in pharaohs/skilllib/router.py can be checked by anyone.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pharaohs.skilllib.registry import discover  # noqa: E402
from pharaohs.skilllib.router import CONFIDENCE_THRESHOLD, route  # noqa: E402
from pharaohs.skilllib.routing_eval import evaluate_routing, load_routing_scenarios  # noqa: E402

THRESHOLDS = (0.0, 0.025, 0.05, 0.075, 0.1, 0.125, 0.15, 0.2, 0.25, 0.3)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scenarios", nargs="?", default="evaluation/routing/dev.json")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    records, _ = discover(Path(args.root))
    scenarios = load_routing_scenarios(args.scenarios, known_ids={record.id for record in records})
    print("| threshold | passed | recall@3 | MRR | no-match precision |")
    print("|---|---|---|---|---|")
    for threshold in THRESHOLDS:
        report = evaluate_routing(
            scenarios,
            lambda query, t=threshold: [match.record.id for match in route(records, query, limit=3, threshold=t)],
        )
        marker = " (current)" if threshold == CONFIDENCE_THRESHOLD else ""
        print(
            f"| {threshold:.3f}{marker} | {report.passed}/{report.total} | {report.recall_at_3:.1%} | "
            f"{report.mrr:.3f} | {report.no_match_precision:.1%} |"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
