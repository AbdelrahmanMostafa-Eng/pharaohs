"""Score the pre-BM25 router (commit 494ba14) on evaluation/routing/dev.json.

Run from a worktree of 494ba14 with the current routing_eval.py and dev set copied in:
    PYTHONPATH=. python3 old_route_eval.py
"""
import json
from pathlib import Path
from aegisforge.cli import _load_records
from aegisforge.skilllib.router import route
from aegisforge.skilllib.routing_eval import evaluate_routing, load_routing_scenarios

records, _ = _load_records(Path("."))
known = {r.id for r in records}
scenarios = load_routing_scenarios("evaluation/routing/dev.json", known_ids=known)
report = evaluate_routing(scenarios, lambda q: [m.record.id for m in route(records, q, limit=3)])
d = report.to_dict()
print(json.dumps({k: d[k] for k in d if k in ("total", "passed", "recall_at_3", "mrr", "no_match_precision", "false_no_match")}, indent=1))
