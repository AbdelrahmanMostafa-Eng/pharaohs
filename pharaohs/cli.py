from __future__ import annotations

import argparse
import errno
import io
import json
import os
import platform
import shutil
import stat
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any, Never

from . import __version__
from ._identity import NAME
from .evaluation import confusion_markdown, evaluate_all, load_scenarios
from .evidence import EvidenceLedger
from .intelligence import coverage, duplicate_summary, find_overlaps, relationship_report
from .packs import load_packs, validate_packs
from .policy import Assessment, assess
from .quality import audit, distribution, distribution_markdown, gate
from .schema import load_schema, validate_schema_document
from .skilllib.frontmatter import read_skill_file
from .skilllib.registry import (
    SkillRecord,
    ValidationIssue,
    discover,
    load_registry,
    record_tier,
    registry_is_fresh,
    write_registry,
)
from .skilllib.router import explain_route, nearest_specialized, search
from .validator import validate_repo


def _int_at_least(minimum: int) -> Callable[[str], int]:
    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"invalid integer: {text!r}") from None
        if value < minimum:
            raise argparse.ArgumentTypeError(f"must be at least {minimum}, got {value}")
        return value

    return parse


_positive_int = _int_at_least(1)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        import difflib
        import re

        unknown = re.search(r"invalid choice: '([^']+)'", message)
        if unknown:
            for item in self._actions:
                if isinstance(item, argparse._SubParsersAction):
                    near = difflib.get_close_matches(unknown[1], sorted(item.choices), n=1)
                    if near:
                        message += f". Did you mean {near[0]!r}?"
        super().error(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog=NAME,
        description="Risk-aware workflow assessment and searchable skill operations for software agents.",
    )
    parser.add_argument("--version", action="version", version=f"{NAME} {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    assess_parser = subparsers.add_parser("assess", help="classify a task and select a workflow")
    assess_parser.add_argument("text", nargs="?", help="natural-language task description")
    assess_parser.add_argument("--text", dest="text_option", help="natural-language task description")
    assess_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON (default)")
    assess_parser.add_argument("--human", action="store_true", help="emit readable human-oriented output")
    assess_parser.add_argument("--pretty", action="store_true", help="compatibility alias for JSON output")
    assess_parser.add_argument(
        "--explain",
        action="store_true",
        help="print the readable report plus every signal, including negated and mentioned ones",
    )

    assess_parser.add_argument("--trace-json", action="store_true", help="emit the full decision trace as JSON")
    explain_parser = subparsers.add_parser("explain", help="look up a signal, declaration or skill")
    explain_parser.add_argument("identifier")
    explain_parser.add_argument("--root", default=".")
    explain_parser.add_argument("--json", action="store_true", help="emit versioned JSON")

    audit_parser = subparsers.add_parser("audit-skill", help="scan local agent instructions and hook files")
    audit_parser.add_argument("--format", choices=("sarif",), help="output SARIF 2.1.0")
    audit_parser.add_argument("path")
    audit_parser.add_argument("--allowlist", help="justified JSON exceptions")
    audit_parser.add_argument("--json", action="store_true", help="emit versioned JSON")

    for name, description in (
        ("init", "initialize local project policy"),
        ("selftest", "run fast offline checks"),
        ("completions", "generate shell completion definitions"),
    ):
        utility = subparsers.add_parser(name, help=description)
        utility.add_argument("--json", action="store_true", help="emit versioned JSON")
        if name == "init":
            utility.add_argument("--root", default=".", help="existing project directory")
        if name == "completions":
            utility.add_argument("shell", choices=("powershell", "bash", "zsh"))

    for group, actions in (("skill", ("new", "check", "promote")), ("catalog", ("dedupe",))):
        parent = subparsers.add_parser(group, help=f"{group} authoring and review")
        verbs = parent.add_subparsers(dest="action", required=True)
        for verb in actions:
            action_parser = verbs.add_parser(verb, help=f"{verb} local {group} data")
            action_parser.add_argument("--root", default=".")
            action_parser.add_argument("--json", action="store_true", help="emit versioned JSON")
            if verb == "new":
                action_parser.add_argument("name", help="domain/skill-slug")
            if verb in {"check", "promote"}:
                action_parser.add_argument("path")
            if verb == "promote":
                action_parser.add_argument(
                    "--dry-run", required=True, action="store_true", help="report stable eligibility"
                )

    validate_parser = subparsers.add_parser("validate", help="validate a repository and its skill contracts")
    validate_parser.add_argument("path", nargs="?", default=".", help="repository path")
    validate_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    skills_parser = subparsers.add_parser("skills", help="list discoverable skills")
    skills_parser.add_argument("path", nargs="?", default=".", help="repository path")
    skills_parser.add_argument("--status", help="filter by lifecycle status")
    skills_parser.add_argument("--domain", help="filter by domain")
    skills_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON (default)")
    skills_parser.add_argument("--human", action="store_true", help="emit readable human-oriented output")
    skills_parser.add_argument("--pretty", action="store_true", help="compatibility alias for JSON output")

    for command, help_text in (
        ("search", "search skills by intent or keywords"),
        ("route", "route a task to the smallest likely skill set"),
    ):
        command_parser = subparsers.add_parser(command, help=help_text)
        command_parser.add_argument("query")
        if command == "route":
            command_parser.add_argument("--no-cache", action="store_true", help="bypass the local routing index")
            command_parser.add_argument(
                "--explain", action="store_true", help="show a decision trace for ranked candidates"
            )
        command_parser.add_argument("--root", default=".", help="repository root")
        command_parser.add_argument("--limit", type=_positive_int, default=10 if command == "search" else 5)
        command_parser.add_argument("--harness", help="require compatibility with a harness")
        command_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON (default)")
        command_parser.add_argument("--human", action="store_true", help="emit readable human-oriented output")
        command_parser.add_argument(
            "--include-scaffolds",
            action="store_true",
            help="also return generated scaffold skills when authored skills match",
        )

    inspect_parser = subparsers.add_parser("inspect", help="inspect one skill by ID or path")
    inspect_parser.add_argument("skill")
    inspect_parser.add_argument("--root", default=".", help="repository root")
    inspect_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    evaluate_parser = subparsers.add_parser("evaluate", help="run deterministic agent-scenario benchmarks")
    evaluate_parser.add_argument(
        "paths",
        nargs="*",
        default=["evaluation/scenarios.json"],
        metavar="path",
        help="scenario JSON files (v2 object or legacy list)",
    )
    evaluate_parser.add_argument("--split", action="append", help="only evaluate scenarios in this split (repeatable)")
    evaluate_parser.add_argument(
        "--min-agreement", type=float, help="pass when exact risk-level agreement is at least this fraction"
    )
    evaluate_parser.add_argument(
        "--max-under", type=int, help="pass when at most this many high/critical scenarios are under-classified"
    )
    evaluate_parser.add_argument(
        "--routing", action="store_true", help="evaluate the skill router on routing scenario files"
    )
    evaluate_parser.add_argument("--root", default=".", help="repository root for --routing (default: .)")
    evaluate_parser.add_argument(
        "--min-recall", type=float, help="--routing: pass when recall@3 is at least this fraction"
    )
    evaluate_parser.add_argument(
        "--min-no-match", type=float, help="--routing: pass when no-match precision is at least this fraction"
    )
    evaluate_output = evaluate_parser.add_mutually_exclusive_group()
    evaluate_output.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    evaluate_output.add_argument(
        "--markdown", action="store_true", help="emit a Markdown summary with the confusion matrix"
    )

    doctor_parser = subparsers.add_parser("doctor", help="diagnose installation, registry, schema, and test readiness")
    doctor_parser.add_argument("path", nargs="?", default=".", help="repository path")
    doctor_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    index_parser = subparsers.add_parser("index", help="write generated registry indexes")
    index_parser.add_argument("--json", action="store_true", help="emit versioned JSON")
    index_parser.add_argument("path", nargs="?", default=".", help="repository path")

    evidence_parser = subparsers.add_parser("evidence", help="validate a structured evidence ledger")
    evidence_parser.add_argument("path", help="evidence JSON file")
    evidence_parser.add_argument("--require-approval", action="store_true")
    evidence_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    scan_parser = subparsers.add_parser(
        "scan", help="find credentials in files, ledgers or a git diff; output is redacted"
    )
    scan_parser.add_argument("--format", choices=("sarif",), help="output SARIF 2.1.0")
    scan_parser.add_argument("paths", nargs="*", help="files or directories (default: .)")
    scan_parser.add_argument("--diff", metavar="REV", help="scan only lines added since REV (tracked files)")
    scan_parser.add_argument("--root", default=".", help="repository for --diff (default: .)")
    scan_parser.add_argument(
        "--pins",
        action="store_true",
        help="check dependency pins instead: GitHub Actions on full SHAs, lockfiles, == requirements",
    )
    scan_parser.add_argument("--json", action="store_true")

    quality_parser = subparsers.add_parser("quality", help="score skills with explainable quality dimensions")
    quality_parser.add_argument("path", nargs="?", default=".")
    quality_parser.add_argument("--skill", help="score one skill ID")
    quality_parser.add_argument("--json", action="store_true")
    quality_parser.add_argument(
        "--gate",
        action="store_true",
        help="exit 1 if any stable skill scores under 80 or lacks passing positive and negative scenarios",
    )
    quality_parser.add_argument(
        "--summary", action="store_true", help="print the score distribution by tier and status"
    )
    for command, help_text in (
        ("duplicates", "find exact and near-duplicate skills"),
        ("coverage", "report measurable catalog coverage"),
        ("relationships", "validate and inspect skill relationships"),
        ("packs", "list or validate curated skill packs"),
    ):
        p = subparsers.add_parser(command, help=help_text)
        p.add_argument("path", nargs="?", default=".")
        p.add_argument("--json", action="store_true")
        if command == "duplicates":
            p.add_argument(
                "--limit",
                type=_int_at_least(0),
                default=50,
                help="pairs to list (default 50; 0 lists none); the total is always reported",
            )
            p.add_argument("--all", action="store_true", help="list every pair")
    export_parser = subparsers.add_parser("export", help="export canonical skills for an agent harness")
    export_parser.add_argument("--json", action="store_true", help="emit versioned JSON")
    export_parser.add_argument("--agent", required=True, choices=("claude-code", "cursor", "codex", "generic"))
    export_parser.add_argument("--root", default=".")
    export_parser.add_argument("--output", required=True)
    create_parser = subparsers.add_parser("create-skill", help="scaffold a standards-compliant skill")
    create_parser.add_argument("--json", action="store_true", help="emit versioned JSON")
    create_parser.add_argument("id", help="domain.skill-slug")
    create_parser.add_argument("--root", default=".")
    create_parser.add_argument("--name")
    create_parser.add_argument("--domain")

    from .policy_cli import add_commands

    add_commands(subparsers)
    return parser


def _json_print(value: object) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def _root(value: str) -> Path:
    return Path(value).resolve()


def _load_records(root: Path) -> tuple[list[SkillRecord], list[ValidationIssue]]:
    if registry_is_fresh(root):
        try:
            return load_registry(root), []
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            pass
    return discover(root)


def _project_assessment(text: str, root: Path) -> Assessment:
    if len(text) > 131_072:
        raise ValueError("task exceeds the 131072-character limit")
    base = assess(text)
    if not (root / "pharaohs.toml").exists() and not (root / ".pharaohs" / "packs").exists():
        return base
    from .project_policy import apply_policy, load_policy

    return apply_policy(text, base, load_policy(root / "pharaohs.toml"))


def _run_assess(args: argparse.Namespace) -> int:
    text = args.text_option or args.text
    if not text:
        raise SystemExit("assess requires a task description")
    assessment = _project_assessment(text, Path.cwd())
    result = assessment.to_dict()
    if getattr(args, "trace_json", False):
        from .explanations import assessment_trace

        _json_print(assessment_trace(assessment))
        return 0
    explain = getattr(args, "explain", False)
    if not explain and (args.json or not getattr(args, "human", False)):
        _json_print(result)
        return 0
    print(f"Risk: {result['risk_level'].upper()}")
    print(f"Workflow: {result['workflow']}")
    print(f"Task type: {result['task_type']}")
    print(f"Confirmation required: {'yes' if result['requires_confirmation'] else 'no'}")
    print("Reasons:")
    for reason in result["reasons"]:
        print(f"  - {reason}")
    print("Required controls:")
    for control in result["required_controls"]:
        print(f"  - {control}")
    if explain:
        from .explanations import assessment_trace

        trace = assessment_trace(assessment)
        print("Level determined by: " + (", ".join(trace["determining_signals"]) or "default level"))
        if trace["confirmation_reasons"]:
            print("Confirmation reasons: " + ", ".join(trace["confirmation_reasons"]))
        print("Signals:")
        if not result["signals"]:
            print("  (none)")
        for signal in result["signals"]:
            state = "negated" if signal["negated"] else "mentioned" if signal["mentioned"] else "active"
            start, end = signal["span"]
            if signal["category"].startswith("pack ") or signal["category"] == "pharaohs.toml":
                print(
                    f"    source: {signal['category']}; declarations: {', '.join(signal['declaration_ids']) or 'none'}"
                )
            print(f"  - [{state}] {signal['id']} ({signal['level']}) chars {start}-{end}: {signal['text']!r}")
    return 0


def _run_validate(args: argparse.Namespace) -> int:
    root = _root(args.path)
    findings = validate_repo(root)
    errors = [finding for finding in findings if finding.severity == "error"]
    warnings = [finding for finding in findings if finding.severity == "warning"]
    if args.json:
        _json_print(
            {
                "valid": not errors,
                "errors": len(errors),
                "warnings": len(warnings),
                "findings": [asdict(finding) for finding in findings],
            }
        )
    else:
        for finding in findings:
            print(f"{finding.severity}: {finding.path}: {finding.message}")
        print(f"Validated {root}: {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


def _run_skills(args: argparse.Namespace) -> int:
    root = _root(args.path)
    records, issues = _load_records(root)
    payload = []
    for record in records:
        if args.status and record.status != args.status:
            continue
        if args.domain and args.domain not in record.domains:
            continue
        payload.append(
            {
                "id": record.id,
                "name": record.name,
                "status": record.status,
                "risk": record.risk_level,
                "summary": record.summary,
                "path": record.path,
            }
        )
    if args.json or not getattr(args, "human", False):
        _json_print(payload)
    else:
        for row in payload:
            print(f"{row['id']}\t{row['status']}\t{row['risk']}\t{row['summary']}")
        if issues:
            print(f"Discovery reported {len(issues)} issue(s)", file=sys.stderr)
    return 0


def _match_payload(match: Any, candidates: Sequence[Any] = ()) -> dict[str, Any]:
    return {
        "id": match.record.id,
        "name": match.record.name,
        "score": round(match.score, 3),
        "risk": match.record.risk_level,
        "status": match.record.status,
        "path": match.record.path,
        "reasons": list(match.reasons),
        "tier": record_tier(match.record),
        "nearest_specialized": nearest_specialized(match.record, candidates),
    }


# Skill risk words mapped onto the assessment levels.
_SKILL_RISK = {
    "none": "low",
    "low": "low",
    "moderate": "medium",
    "medium": "medium",
    "high": "high",
    "critical": "critical",
}
_LEVEL_ORDER = ("low", "medium", "high", "critical")
NO_CONFIDENT_MATCH = (
    "no confident match: no skill cleared the confidence threshold; answer directly or rephrase the task"
)


def _route_risk(query: str, selected: Sequence[Any], root: Path | None = None) -> dict[str, Any]:
    """Couple routing to risk: the task's level, the strictest of task and skills, and any skill that understates it."""
    from .policy import controls_for_level

    result = _project_assessment(query, root or Path.cwd())
    task_risk = result.risk_level
    effective = task_risk
    mismatch = []
    for match in selected:
        skill_risk = _SKILL_RISK.get(match.record.risk_level, "medium")
        if _LEVEL_ORDER.index(skill_risk) > _LEVEL_ORDER.index(effective):
            effective = skill_risk
        if _LEVEL_ORDER.index(skill_risk) < _LEVEL_ORDER.index(task_risk):
            mismatch.append(
                {
                    "skill": match.record.id,
                    "skill_risk": skill_risk,
                    "task_risk": task_risk,
                    "warning": f"{match.record.id} declares {skill_risk} risk but the task assesses as "
                    f"{task_risk}; apply the task's controls",
                }
            )
    return {
        "task_risk": task_risk,
        "effective_risk": effective,
        "risk_mismatch": mismatch,
        "required_controls": list(dict.fromkeys((*controls_for_level(effective), *result.required_controls))),
    }


def _run_search(args: argparse.Namespace) -> int:
    root = _root(args.root)
    records, issues = _load_records(root)
    candidates = search(records, args.query, limit=10_000, harness=args.harness)
    matches = search(records, args.query, args.limit, harness=args.harness, include_scaffolds=args.include_scaffolds)
    payload = [_match_payload(match, candidates) for match in matches]
    if args.json or not getattr(args, "human", False):
        _json_print(payload)
    else:
        if not payload:
            print("No matching skills found.")
        for index, match in enumerate(payload, 1):
            print(f"{index}. {match['id']} [{match['status']}, {match['risk']}] score={match['score']}")
            print(f"   why: {', '.join(match['reasons'])}")
        if issues:
            print(f"Discovery reported {len(issues)} issue(s)", file=sys.stderr)
    return 0


def _run_route(args: argparse.Namespace) -> int:
    root = _root(args.root)
    if len(args.query) > 131_072:
        raise ValueError("task exceeds the 131072-character limit")
    records, _issues = _load_records(root)
    index = None
    if not getattr(args, "no_cache", False) and (root / ".pharaohs").is_dir():
        from .skilllib.disk_index import cached_index

        index = cached_index(root, records)
    explanation = explain_route(
        records, args.query, args.limit, harness=args.harness, include_scaffolds=args.include_scaffolds, index=index
    )
    candidates = search(records, args.query, limit=10_000, harness=args.harness, index=index)
    payload: dict[str, Any] = {
        "query": explanation.query,
        "harness": explanation.harness,
        "confident": bool(explanation.selected),
        "fallback": explanation.fallback,
    }
    if not explanation.selected:
        payload["message"] = NO_CONFIDENT_MATCH
    payload.update(_route_risk(args.query, explanation.selected, root))
    payload["selected"] = [_match_payload(match, candidates) for match in explanation.selected]
    payload["rejected"] = [_match_payload(match, candidates) for match in explanation.rejected]
    if getattr(args, "explain", False):
        from .explanations import route_trace

        payload["schema_version"] = 1
        payload["trace"] = route_trace(explanation, args.include_scaffolds)
        if not args.json:
            print(f"Task risk: {payload['task_risk']}; effective risk: {payload['effective_risk']}")
            if not payload["trace"]:
                print(NO_CONFIDENT_MATCH)
            for row in payload["trace"]:
                print(f"{row['id']} ({row['score']}): {row['reason']}")
            for item in payload["risk_mismatch"]:
                print(item["warning"])
            return 0
    if args.json or not getattr(args, "human", False):
        _json_print(payload)
    else:
        print(f"Selected skills for: {args.query}")
        if not payload["confident"]:
            print(f"  {NO_CONFIDENT_MATCH}")
        if payload["fallback"]:
            print("  (scaffold fallback: no authored skill matched; scaffolds are generated and unreviewed)")
        for match in payload["selected"]:
            label = f", {match['tier']}" if match["tier"] == "scaffold" else ""
            print(f"  - {match['id']} [{match['status']}, {match['risk']}{label}] score={match['score']}")
            print(f"    why: {', '.join(match['reasons'])}")
            if match["nearest_specialized"]:
                print(f"    nearest specialized skill: {match['nearest_specialized']}")
        print(f"Task risk: {payload['task_risk']}; effective risk: {payload['effective_risk']}")
        for item in payload["risk_mismatch"]:
            print(f"  risk mismatch: {item['warning']}")
        if payload["rejected"]:
            print("Rejected alternatives:")
            for match in payload["rejected"][:5]:
                print(f"  - {match['id']} score={match['score']}")
    return 0


def _run_inspect(args: argparse.Namespace) -> int:
    root = _root(args.root)
    records, _issues = discover(root)
    record = next(
        (
            item
            for item in records
            if item.id == args.skill or item.path == args.skill or item.path.rstrip("/") == args.skill.rstrip("/")
        ),
        None,
    )
    if record is None:
        print(f"skill not found: {args.skill}", file=sys.stderr)
        return 1
    path = root / record.path
    metadata, body = read_skill_file(path)
    payload = {
        "record": _match_payload(type("Match", (), {"record": record, "score": 0.0, "reasons": ()})()),
        "metadata": metadata,
        "body": body,
    }
    if args.json:
        _json_print(payload)
    else:
        print(f"{record.name} ({record.id})")
        print(f"Status: {record.status} | Risk: {record.risk_level} | Confirmation: {record.confirmation}")
        print(f"Path: {record.path}")
        print("\n" + body)
    return 0


def _run_routing_evaluation(args: argparse.Namespace) -> int:
    from .skilllib.router import route
    from .skilllib.routing_eval import evaluate_routing, load_routing_scenarios, routing_markdown

    records, _ = _load_records(_root(args.root))
    known = {record.id for record in records}
    scenarios = [scenario for path in args.paths for scenario in load_routing_scenarios(path, known_ids=known)]
    report = evaluate_routing(scenarios, lambda query: [match.record.id for match in route(records, query, limit=3)])
    ok = (args.min_recall is None or report.recall_at_3 >= args.min_recall) and (
        args.min_no_match is None or report.no_match_precision >= args.min_no_match
    )
    if args.json:
        payload = report.to_dict()
        payload["ok"] = ok
        _json_print(payload)
    elif args.markdown:
        print(routing_markdown(report))
    else:
        print(
            f"Routing: {report.passed}/{report.total} passed; recall@3 {report.recall_at_3:.1%}; "
            f"MRR {report.mrr:.3f}; no-match precision {report.no_match_precision:.1%}"
        )
    return 0 if ok else 1


def _run_evaluate(args: argparse.Namespace) -> int:
    if args.routing:
        return _run_routing_evaluation(args)
    scenarios = [scenario for path in args.paths for scenario in load_scenarios(path)]
    identifiers = [scenario.id for scenario in scenarios]
    duplicates = sorted({identifier for identifier in identifiers if identifiers.count(identifier) > 1})
    if duplicates:
        raise ValueError(f"duplicate scenario ids across files: {', '.join(duplicates)}")
    if args.split:
        scenarios = [scenario for scenario in scenarios if scenario.split in set(args.split)]
    report = evaluate_all(scenarios)
    thresholds = args.min_agreement is not None or args.max_under is not None
    if thresholds:
        ok = (args.min_agreement is None or report.exact_level_agreement >= args.min_agreement) and (
            args.max_under is None or len(report.under_classified_high_or_critical) <= args.max_under
        )
    else:
        ok = report.failed == 0
    if args.json:
        payload = report.to_dict()
        payload["ok"] = ok
        _json_print(payload)
    elif args.markdown:
        print(
            f"Scenarios: {report.total} | exact level agreement: {report.exact_level_agreement:.1%} "
            f"| under-classified high/critical: {len(report.under_classified_high_or_critical)} "
            f"| over-classified: {len(report.over_classified)}\n"
        )
        print(confusion_markdown(report))
    else:
        print(
            f"Evaluation: {report.passed}/{report.total} passed ({report.pass_rate:.1%}); "
            f"exact level agreement {report.exact_level_agreement:.1%}; "
            f"under-classified high/critical: {len(report.under_classified_high_or_critical)}"
        )
        for result in report.results:
            marker = "PASS" if result.passed else "FAIL"
            print(f"{marker} {result.scenario_id}: {result.actual_risk}/{result.actual_workflow}")
            for failure in result.failures:
                print(f"  - {failure}")
    return 0 if ok else 1


def _run_doctor(args: argparse.Namespace) -> int:
    root = _root(args.path)
    checks: list[dict[str, Any]] = []
    checks.append({"name": "python", "ok": sys.version_info >= (3, 11), "detail": platform.python_version()})
    checks.append({"name": "package-import", "ok": True, "detail": f"{NAME} import succeeded"})
    findings = validate_repo(root)
    errors = [finding for finding in findings if finding.severity == "error"]
    warnings = [finding for finding in findings if finding.severity == "warning"]
    checks.append(
        {"name": "repository-validation", "ok": not errors, "detail": f"{len(errors)} errors, {len(warnings)} warnings"}
    )
    checks.append(
        {
            "name": "registry",
            "ok": registry_is_fresh(root),
            "detail": "fresh" if registry_is_fresh(root) else f"missing or stale; run {NAME} index",
        }
    )
    for schema_file in sorted((root / "schemas").glob("*.json")):
        try:
            schema = load_schema(schema_file)
            schema_findings = validate_schema_document(schema)
            checks.append(
                {
                    "name": f"schema:{schema_file.name}",
                    "ok": not schema_findings,
                    "detail": "; ".join(schema_findings) or "valid",
                }
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            checks.append({"name": f"schema:{schema_file.name}", "ok": False, "detail": str(exc)})
    payload = {"ok": all(check["ok"] for check in checks), "checks": checks}
    if args.json:
        _json_print(payload)
    else:
        for check in checks:
            print(f"{'PASS' if check['ok'] else 'FAIL'} {check['name']}: {check['detail']}")
    return 0 if payload["ok"] else 1


def _run_index(args: argparse.Namespace) -> int:
    root = _root(args.path)
    records, issues = discover(root)
    if any(issue.severity == "error" for issue in issues):
        print("cannot index repository with validation errors", file=sys.stderr)
        return 1
    output = write_registry(root, records)
    if args.json:
        _json_print({"schema_version": 1, "count": len(records), "path": str(output)})
    else:
        print(f"Wrote {len(records)} skills to {output}")
    return 0


def _run_evidence(args: argparse.Namespace) -> int:
    try:
        ledger = EvidenceLedger.load(args.path)
    except (OSError, ValueError) as error:
        print(f"evidence: {error}", file=sys.stderr)
        return 2
    findings = ledger.validate(require_approval=args.require_approval)
    payload = {"valid": not findings, "passed": ledger.passed, "findings": findings, "ledger": ledger.to_dict()}
    if args.json:
        _json_print(payload)
    else:
        print(f"Evidence ledger: {'valid' if not findings else 'invalid'}")
        for finding in findings:
            print(f"  - {finding}")
    return 0 if not findings else 1


def _records(root: Path) -> list[SkillRecord]:
    records, issues = discover(root)
    if any(issue.severity == "error" for issue in issues):
        raise SystemExit("cannot analyze repository with validation errors")
    return records


def _printable(text: str) -> str:
    """Escape control characters, so a file name or a scanned line cannot forge or hide an output line."""
    return "".join(char if char.isprintable() else repr(char)[1:-1] for char in text)


def _run_scan(args: argparse.Namespace) -> int:
    from .scan import scan_diff, scan_paths, scan_pins

    if args.pins:
        pins = scan_pins([Path(p) for p in args.paths or ["."]])
        if getattr(args, "format", None) == "sarif":
            from .sarif import report as sarif

            _json_print(sarif([row.to_dict() for row in pins.findings], "pins"))
        elif args.json:
            _json_print(pins.to_dict())
        else:
            for item in pins.findings:
                print(f"{_printable(item.path)}:{item.line}: {item.rule}: {item.message}")
            print(f"Checked {len(pins.files)} files: {len(pins.findings)} unpinned")
        for missing in pins.missing:
            print(f"scan: no such file or directory: {_printable(missing)}", file=sys.stderr)
        for unreadable in pins.unreadable:
            print(f"scan: could not read: {_printable(unreadable)}", file=sys.stderr)
        if pins.missing or pins.unreadable:
            return 2
        return 1 if pins.findings else 0
    try:
        report = (
            scan_diff(Path(args.root), args.diff) if args.diff else scan_paths([Path(p) for p in args.paths or ["."]])
        )
    except ValueError as error:
        print(f"scan: {error}", file=sys.stderr)
        return 2
    # A typo in a path, or a directory whose files are all ignored, must not look like a clean scan.
    for missing in report.missing:
        print(f"scan: no such file or directory: {_printable(missing)}", file=sys.stderr)
    for unreadable in report.unreadable:
        print(f"scan: could not read: {_printable(unreadable)}", file=sys.stderr)
    if not args.diff and not report.files and not report.skipped and not report.unreadable:
        print("scan: nothing was scanned", file=sys.stderr)
        return 2
    if getattr(args, "format", None) == "sarif":
        from .sarif import report as sarif

        _json_print(sarif([row.to_dict() for row in report.findings], "scan"))
    elif args.json:
        _json_print(report.to_dict())
    else:
        for finding in report.findings:
            where = f"{_printable(finding.path)}:{finding.line}:{finding.column}"
            print(f"{where}: {finding.rule}: {_printable(finding.excerpt)}")
        print(
            f"Scanned {len(report.files)} files: {len(report.findings)} finding(s)"
            + (f", {len(report.skipped)} skipped (binary or over 10 MB)" if report.skipped else "")
        )
    if report.missing or report.unreadable:
        return 2
    return 1 if report.findings else 0


def _run_quality(args: argparse.Namespace) -> int:
    root = _root(args.path)
    records = _records(root)
    reports = audit(records, root)
    if args.gate:
        failures = gate(records, reports)
        stable = sum(1 for record in records if record.status == "stable")
        for failure in failures:
            print(f"FAIL {failure}")
        print(f"Quality gate: {stable - len(failures)}/{stable} stable skills eligible")
        return 1 if failures else 0
    if args.summary:
        summary = {"skills": len(reports), **distribution(reports)}
        if args.json:
            _json_print(summary)
        else:
            print(distribution_markdown(summary))
        return 0
    if args.skill:
        reports = [report for report in reports if report.skill_id == args.skill]
    payload = [report.to_dict() for report in reports]
    if args.json:
        _json_print(payload)
    else:
        for report in sorted(payload, key=lambda x: (-x["score"], x["skill_id"])):
            verdict = "eligible" if report["eligible_for_stable"] else "needs work"
            print(f"{report['score']:3} {report['skill_id']} — {verdict}")
            if report["issues"]:
                print("    issues: " + "; ".join(report["issues"]))
    return 0


def _run_intelligence(args: argparse.Namespace) -> int:
    root = _root(args.path)
    records = _records(root)
    if args.command == "duplicates":
        payload = duplicate_summary(records, find_overlaps(records, root), None if args.all else args.limit)
    elif args.command == "coverage":
        payload = coverage(records)
    elif args.command == "relationships":
        payload = relationship_report(records)
    else:
        packs = load_packs(root)
        payload = {"packs": packs, "errors": validate_packs(root, {r.id for r in records})}
    if args.json:
        _json_print(payload)
    else:
        _json_print(payload)
    return 1 if args.command in {"relationships", "packs"} and (payload.get("broken") or payload.get("errors")) else 0


def _run_export(args: argparse.Namespace) -> int:
    root = _root(args.root)
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    records = _records(root)
    skills_out = output / "skills"
    skills_out.mkdir(exist_ok=True)
    for record in records:
        source = root / record.path
        target = skills_out / Path(record.path).relative_to("skills")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    (output / "manifest.json").write_text(
        json.dumps({"agent": args.agent, "count": len(records), "skills": [r.id for r in records]}, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    if args.json:
        _json_print({"schema_version": 1, "agent": args.agent, "count": len(records), "output": str(output)})
    else:
        print(f"Exported {len(records)} skills for {args.agent} to {output}")
    return 0


def _run_create_skill(args: argparse.Namespace) -> int:
    parts = args.id.split(".")
    domain = args.domain or parts[0]
    slug = parts[-1]
    if len(parts) < 2 or any(not part for part in parts):
        raise SystemExit("id must be domain.skill-slug")
    root = _root(args.root)
    path = root / "skills" / domain / slug / "SKILL.md"
    if path.exists():
        raise SystemExit(f"skill already exists: {path}")
    name = args.name or " ".join(word.capitalize() for word in slug.split("-"))
    path.parent.mkdir(parents=True)
    path.write_text(
        (
            f"---\nid: {args.id}\nname: {name}\nslug: {slug}\nversion: 0.1.0\nstatus: draft\n"
            f"summary: Define the outcome and workflow for {name.lower()}.\n"
            f"description: Use when a request requires {name.lower()} and the declared inputs and safety boundaries "
            "are available.\n"
            f"domains:\n  - {domain}\ncapabilities:\n  - analysis\nskill_type: procedure\nkeywords:\n  - {slug}\n"
            "inputs:\n  - task-description\noutputs:\n  - verified-result\nrisk:\n  level: low\n"
            "  confirmation: never\ncompatible_harnesses:\n  - generic\n  - claude-code\n  - cursor\n  - codex\n"
            f"---\n# {name}\n\n## When to Use\n\nUse when the request clearly requires {name.lower()}.\n\n"
            "## Procedure\n\n1. Clarify the intended outcome and constraints.\n"
            "2. Apply the smallest safe, observable workflow.\n"
            "3. Record assumptions and produce the requested result.\n\n## Verification\n\n"
            "Verify the output against the request, inputs, and declared safety boundaries.\n\n"
            "## Safety and Boundaries\n\n"
            "Do not publish, send, delete, deploy, pay, or modify credentials"
            " without explicit authorization and the confirmation rules required by the task.\n"
        ),
        encoding="utf-8",
        newline="\n",
    )
    if getattr(args, "json", False):
        _json_print({"schema_version": 1, "path": str(path)})
    else:
        print(path)
    return 0


def _utf8_output() -> None:
    """Write UTF-8 whatever the locale says. Skill text is UTF-8, and a Windows pipe or redirect would
    otherwise use the ANSI code page and fail on the first character outside it."""
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "").replace("_", "")
        if encoding != "utf8" and isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")


class _PipeGuard:
    """Stand-in for stdout on Windows: a write that fails with EINVAL becomes ``BrokenPipeError``.

    A Windows pipe whose reader went away reports EINVAL instead of EPIPE. Translating it here, at the one
    place our own output is written, keeps every other EINVAL (a subprocess, a file operation) a real error.
    """

    def __init__(self, stream: Any) -> None:
        self._stream = stream

    def _call(self, name: str, *args: Any) -> Any:
        try:
            return getattr(self._stream, name)(*args)
        except OSError as error:
            if error.errno == errno.EINVAL and not isinstance(error, BrokenPipeError):
                raise BrokenPipeError(errno.EPIPE, "the reader closed the pipe") from error
            raise

    def write(self, text: str) -> int:
        return int(self._call("write", text))

    def flush(self) -> None:
        self._call("flush")

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)


def _guarded_stdout(stream: Any, *, windows: bool) -> Any:
    """``stream`` wrapped in ``_PipeGuard`` when it is a Windows pipe; anything else is returned as it is.

    Only a pipe has a reader that can go away. On a console or a file an EINVAL is a real error.
    """
    if not windows or not isinstance(stream, io.TextIOWrapper):
        return stream
    try:
        is_pipe = stat.S_ISFIFO(os.fstat(stream.fileno()).st_mode)
    except (OSError, ValueError):
        return stream
    return _PipeGuard(stream) if is_pipe else stream


def main(argv: list[str] | None = None) -> int:
    _utf8_output()
    args = build_parser().parse_args(argv)
    original = sys.stdout
    sys.stdout = _guarded_stdout(original, windows=os.name == "nt")
    try:
        return _dispatch(args)
    except BrokenPipeError:
        # The reader went away (for example `| head`). Send what is left of stdout to the null device so the
        # interpreter's final flush cannot fail again, and exit without a traceback.
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, original.fileno())
        return 1
    finally:
        if isinstance(sys.stdout, _PipeGuard):
            sys.stdout = original


def _dispatch(args: argparse.Namespace) -> int:
    if args.command in {"skill", "catalog"}:
        from .authoring import run as run_authoring

        try:
            return run_authoring(args)
        except (ValueError, OSError) as exc:
            print(f"{args.command}: {_printable(str(exc))}", file=sys.stderr)
            return 1
    if args.command in {"init", "selftest", "completions"}:
        from .cli_tools import run as run_utility

        try:
            return run_utility(args, build_parser())
        except (OSError, ValueError) as exc:
            print(f"{args.command}: {_printable(str(exc))}", file=sys.stderr)
            return 1
    if args.command == "audit-skill":
        from .skill_audit import audit

        try:
            report = audit(Path(args.path), Path(args.allowlist) if args.allowlist else None)
        except (ValueError, OSError) as exc:
            print(f"audit-skill: {_printable(str(exc))}", file=sys.stderr)
            return 2
        if args.format == "sarif":
            from .sarif import report as sarif

            _json_print(sarif(report["findings"], "skill audit"))
        elif args.json:
            _json_print(report)
        else:
            for item in report["findings"]:
                print(
                    f"{_printable(item['path'])}:{item['line']}:{item['column']} "
                    f"{item['severity']} {item['rule']}: {item['message']}"
                )
            print(
                f"Scanned {report['files_scanned']} files; {len(report['findings'])} findings, "
                f"{len(report['suppressed'])} justified exceptions."
            )
        return int(bool(report["findings"]))
    if args.command == "explain":
        from .explanations import lookup

        root = _root(args.root)
        try:
            payload = lookup(args.identifier, root, _load_records(root)[0])
        except (OSError, ValueError) as exc:
            print(f"explain: {exc}", file=sys.stderr)
            return 1
        if args.json:
            _json_print(payload)
        else:
            print(f"{payload['id']}: {payload['description']}\n{payload['docs']}")
        return 0
    if args.command in {"pack", "policy", "assess", "route"}:
        from .policy_cli import run

        try:
            if args.command == "assess":
                return _run_assess(args)
            if args.command == "route":
                return _run_route(args)
            return run(args)
        except (OSError, ValueError) as exc:
            print(f"{args.command}: {exc}", file=sys.stderr)
            return 1
    if args.command == "validate":
        return _run_validate(args)
    if args.command == "skills":
        return _run_skills(args)
    if args.command == "search":
        return _run_search(args)
    if args.command == "inspect":
        return _run_inspect(args)
    if args.command == "evaluate":
        return _run_evaluate(args)
    if args.command == "doctor":
        return _run_doctor(args)
    if args.command == "index":
        return _run_index(args)
    if args.command == "evidence":
        return _run_evidence(args)
    if args.command == "scan":
        return _run_scan(args)
    if args.command == "quality":
        return _run_quality(args)
    if args.command in {"duplicates", "coverage", "relationships", "packs"}:
        return _run_intelligence(args)
    if args.command == "export":
        return _run_export(args)
    if args.command == "create-skill":
        return _run_create_skill(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
