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

from . import __version__, adapters
from ._identity import NAME
from ._resources import bundled_root, canon_root, catalog_root, is_checkout
from .evaluation import confusion_markdown, evaluate_all, load_scenarios
from .evidence import EvidenceLedger
from .intelligence import coverage, duplicate_summary, find_overlaps, relationship_report
from .packs import load_packs, validate_packs
from .policy import Assessment, assess
from .quality import audit, distribution, distribution_markdown, gate
from .schema import load_schema, validate_schema_document
from .skilllib.frontmatter import read_skill_file, render_spec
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
    doctor_parser.add_argument(
        "--agent", choices=_agent_ids(), help="check this harness's install in the project at PATH instead"
    )
    doctor_parser.add_argument(
        "--harnesses",
        action="store_true",
        help="survey the project at PATH: harnesses, installs, duplicated skills, overlapping Pharaohs hooks",
    )

    index_parser = subparsers.add_parser("index", help="write generated registry indexes")
    index_parser.add_argument("--json", action="store_true", help="emit versioned JSON")
    index_parser.add_argument("path", nargs="?", default=".", help="repository path")

    evidence_parser = subparsers.add_parser("evidence", help="validate a structured evidence ledger")
    evidence_parser.add_argument("path", help="evidence JSON file")
    evidence_parser.add_argument("--require-approval", action="store_true")
    evidence_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    declarations_parser = subparsers.add_parser(
        "declarations", help="check the declarations, or rebuild their generated files"
    )
    declarations_parser.add_argument("action", choices=("check", "build"))
    declarations_parser.add_argument("path", nargs="?", default=".", help="repository path")
    declarations_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    ledger_parser = subparsers.add_parser("ledger", help="append to, verify or seal an evidence ledger")
    ledger_sub = ledger_parser.add_subparsers(dest="ledger_action", required=True)
    verify_parser = ledger_sub.add_parser("verify", help="check the hash chain, the format and every step")
    verify_parser.add_argument("file")
    verify_parser.add_argument("--anchor", help="SEQ:HASH, or a file holding the JSON that `ledger seal` printed")
    verify_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    seal_parser = ledger_sub.add_parser("seal", help="print the anchor for the ledger's head")
    seal_parser.add_argument("file")
    status_parser = ledger_sub.add_parser("status", help="is the last entry CURRENT, STALE or UNVERIFIED?")
    status_parser.add_argument("file")
    status_parser.add_argument("--root", default=".", help="repository the ledger describes")
    append_parser = ledger_sub.add_parser("append", help="append one entry, with secrets redacted")
    append_parser.add_argument("file")
    append_parser.add_argument("--task", required=True)
    append_parser.add_argument("--action", dest="step", required=True, choices=sorted(ledger_actions()))
    append_parser.add_argument("--actor", required=True, help="KIND:ID, for example human:ana or agent:claude")
    append_parser.add_argument("--risk", choices=("low", "medium", "high", "critical"))
    append_parser.add_argument("--decision", help="default: record, or the assessment's verdict for assess")
    append_parser.add_argument("--assess", metavar="TEXT", help="take risk and declaration ids from assessing TEXT")
    append_parser.add_argument("--declaration", action="append", default=[], help="a declaration id; repeatable")
    append_parser.add_argument("--command", dest="ran", help="the command that produced the evidence")
    append_parser.add_argument("--exit", type=int, help="its exit status")
    append_parser.add_argument("--touched", action="append", default=[], help="a file the step changed; repeatable")
    append_parser.add_argument("--note")
    append_parser.add_argument("--root", default=".", help="repository whose git tree the entry records")
    append_parser.add_argument("--json", action="store_true", help="emit the entry as JSON")

    weighing_parser = subparsers.add_parser("weighing", help="score a classifier on the weighing benchmark")
    weighing_sub = weighing_parser.add_subparsers(dest="action", required=True)
    score_parser = weighing_sub.add_parser("score", help="score predictions, or the engine, on a split")
    score_parser.add_argument("path", nargs="?", default=".", help="repository path")
    score_parser.add_argument("--split", choices=("dev", "test"), default="dev")
    score_parser.add_argument("--predictions", help='JSONL of {"id": ..., "level": ...}; default: the engine')
    score_parser.add_argument("--key", help="key file (salt and labels) that unlocks the test split")
    score_parser.add_argument("--record", action="store_true", help="store the engine's test result for the board")
    score_parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    board_parser = weighing_sub.add_parser("board", help="write the scoreboard, or check that it is fresh")
    board_parser.add_argument("path", nargs="?", default=".", help="repository path")
    board_parser.add_argument("--check", action="store_true", help="fail if the scoreboard is stale")
    canon_parser = subparsers.add_parser("canon", help="check the curated canon of skills")
    canon_sub = canon_parser.add_subparsers(dest="action", required=True)
    canon_check = canon_sub.add_parser("check", help="fail if any canon skill breaks an admission rule")
    canon_check.add_argument("--root", default=".")
    canon_check.add_argument("--json", action="store_true")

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
    export_parser.add_argument("--agent", required=True, choices=_agent_ids())
    export_parser.add_argument("--root", default=".")
    export_parser.add_argument("--output", required=True)
    mcp_parser = subparsers.add_parser("mcp", help="serve the read-only MCP tools over stdio")
    mcp_parser.add_argument("--root", default=".", help="the Pharaohs checkout for route, and the root for ledgers")
    plugin_parser = subparsers.add_parser("plugin", help="build a harness plugin as a local marketplace")
    plugin_parser.add_argument("--agent", required=True, choices=["claude-code"])
    plugin_parser.add_argument("--root", default=".", help="the Pharaohs checkout whose canon the plugin carries")
    plugin_parser.add_argument("--output", required=True, help="a missing or empty directory")
    plugin_parser.add_argument(
        "--python",
        default=None,
        help="the absolute path of the interpreter the hook runs (default: the interpreter running Pharaohs)",
    )
    hook_parser = subparsers.add_parser("hook", help="judge one tool call from a harness hook (JSON on stdin)")
    hook_parser.add_argument("harness", help="the harness whose hook contract to speak, e.g. claude-code")
    hook_parser.add_argument("event", help="the hook event, e.g. pre-tool-use")
    for verb, text in (
        ("install", "install the canon into a project for an agent harness (reversible)"),
        ("uninstall", "remove what install wrote; edited files are kept"),
    ):
        verb_parser = subparsers.add_parser(verb, help=text)
        verb_parser.add_argument("--agent", required=True, choices=_agent_ids())
        verb_parser.add_argument("--project", default=".", help="the project to change (default: .)")
        if verb == "uninstall":
            verb_parser.add_argument(
                "--output",
                default=None,
                help="claude-code: remove the plugin built into this folder by `plugin`, its marketplace, "
                "Claude Code's cached copy and the folder itself",
            )
            verb_parser.add_argument(
                "--force", action="store_true", help="with --output: delete the folder even if it holds other files"
            )
        if verb == "install":
            verb_parser.add_argument("--root", default=".", help="the Pharaohs repository holding the canon")
            verb_parser.add_argument(
                "--hooks", action="store_true", help="also create the harness's own hook file, where it has one"
            )
            verb_parser.add_argument(
                "--mcp", action="store_true", help="also register the MCP server, where the harness has its own file"
            )
    hook_config_parser = subparsers.add_parser(
        "hook-config", help="print a harness's pre-tool hook registration, for files Pharaohs does not write"
    )
    hook_config_parser.add_argument("--agent", required=True, choices=sorted(_hook_agents()))
    hook_config_parser.add_argument(
        "--python", default=None, help="the interpreter the hook runs (default: the interpreter running Pharaohs)"
    )
    mcp_config_parser = subparsers.add_parser(
        "mcp-config", help="print a harness's MCP server registration, for files Pharaohs does not write"
    )
    mcp_config_parser.add_argument("--agent", required=True, choices=sorted(_mcp_agents()))
    mcp_config_parser.add_argument(
        "--python", default=None, help="the interpreter the server runs (default: the interpreter running Pharaohs)"
    )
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


load_records = _load_records  # public name for the MCP server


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
    root = catalog_root(args.path)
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

    result = _project_assessment(query, root) if root is not None else assess(query)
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
    root = catalog_root(args.root)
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


def route_payload(
    records: list[SkillRecord],
    query: str,
    limit: int,
    *,
    harness: str | None = None,
    include_scaffolds: bool = False,
    root: Path | None = None,
    use_cache: bool = False,
    explain: bool = False,
) -> dict[str, Any]:
    """Build the shared CLI and MCP route result, with optional project policy, cache and trace."""
    if len(query) > 131_072:
        raise ValueError("task exceeds the 131072-character limit")
    index = None
    if use_cache and root is not None and (root / ".pharaohs").is_dir():
        from .skilllib.disk_index import cached_index

        index = cached_index(root, records)
    explanation = explain_route(
        records, query, limit, harness=harness, include_scaffolds=include_scaffolds, index=index
    )
    candidates = search(records, query, limit=10_000, harness=harness, index=index)
    payload: dict[str, Any] = {
        "query": explanation.query,
        "harness": explanation.harness,
        "confident": bool(explanation.selected),
        "fallback": explanation.fallback,
    }
    if not explanation.selected:
        payload["message"] = NO_CONFIDENT_MATCH
    payload.update(_route_risk(query, explanation.selected, root))
    payload["selected"] = [_match_payload(match, candidates) for match in explanation.selected]
    payload["rejected"] = [_match_payload(match, candidates) for match in explanation.rejected]
    if explain:
        from .explanations import route_trace

        payload["schema_version"] = 1
        payload["trace"] = route_trace(explanation, include_scaffolds)
    return payload


def _run_route(args: argparse.Namespace) -> int:
    if len(args.query) > 131_072:
        raise ValueError("task exceeds the 131072-character limit")
    # No bundle fallback here: route's effective risk takes the routed skills into account, so routing over the
    # bundled canon would change a project's risk answer. Search and the MCP server do fall back.
    root = _root(args.root)
    records, _issues = _load_records(root)
    payload = route_payload(
        records,
        args.query,
        args.limit,
        harness=args.harness,
        include_scaffolds=args.include_scaffolds,
        root=root,
        use_cache=not getattr(args, "no_cache", False),
        explain=getattr(args, "explain", False),
    )
    if getattr(args, "explain", False) and not args.json:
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
    root = catalog_root(args.root)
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


def _agent_ids() -> list[str]:
    try:
        return sorted(item["id"] for item in json.loads(adapters.DATA.read_text(encoding="utf-8"))["harnesses"])
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _adapter(agent: str) -> adapters.Adapter:
    try:
        return adapters.registry()[agent]
    except adapters.AdapterError as error:
        raise SystemExit(f"adapters: {error}") from None


def _run_agent_doctor(args: argparse.Namespace) -> int:
    adapter = _adapter(args.agent)
    if args.agent == "claude-code":
        from .adapters import claude_code

        checks = claude_code.doctor_plugin()
        project = adapter.doctor(Path(args.path))
        installed = next((check for check in project if check["name"] == "installed"), None)
        if installed is not None and not installed["ok"]:  # the plugin carries the skills; a project copy is optional
            project = [{"name": "install", "ok": True, "detail": "none in this project (optional)"}]
        checks += [dict(check, name=f"project-{check['name']}") for check in project if check["name"] != "binary"]
    else:
        checks = adapter.doctor(Path(args.path))
    payload = {"agent": args.agent, "ok": all(check["ok"] for check in checks), "checks": checks}
    if args.json:
        _json_print(payload)
    else:
        for check in checks:
            print(f"{'PASS' if check['ok'] else 'FAIL'} {check['name']}: {_printable(str(check['detail']))}")
    return 0 if payload["ok"] else 1


def _run_harness_doctor(args: argparse.Namespace) -> int:
    from . import doctor

    report = doctor.survey(Path(args.path))
    checks = doctor.checks(report)
    payload = {"ok": all(check["ok"] for check in checks), "checks": checks, "survey": report}
    if args.json:
        _json_print(payload)
    else:
        for check in checks:
            print(f"{'PASS' if check['ok'] else 'FAIL'} {check['name']}: {_printable(str(check['detail']))}")
    return 0 if payload["ok"] else 1


def _hook_agents() -> list[str]:
    from .adapters import hook_files

    return list(hook_files.CONFIGS)


def _run_hook_config(args: argparse.Namespace) -> int:
    from .adapters import hook_files

    python = args.python or hook_files.DEFAULT_PYTHON
    try:
        configs = hook_files.configs(args.agent, python)
    except ValueError as error:
        print(f"hook-config: {error}, or pass --python with an interpreter that has Pharaohs", file=sys.stderr)
        return 2
    files = [{"path": item.path, "scope": item.scope, "content": item.data} for item in configs]
    print(json.dumps({"agent": args.agent, "files": files}, indent=2))
    return 0


def _mcp_agents() -> list[str]:
    from .adapters import mcp_files

    return list(mcp_files.CONFIGS)


def _run_mcp_config(args: argparse.Namespace) -> int:
    from .adapters import mcp_files

    python = args.python or mcp_files.DEFAULT_PYTHON
    try:
        configs = mcp_files.configs(args.agent, python)
    except ValueError as error:
        print(f"mcp-config: {error}, or pass --python with an interpreter that has Pharaohs", file=sys.stderr)
        return 2
    files = [{"path": item.path, "scope": item.scope, "content": item.text} for item in configs]
    print(json.dumps({"agent": args.agent, "files": files}, indent=2))
    return 0


def _run_plugin(args: argparse.Namespace) -> int:
    from .adapters import claude_code

    output = Path(args.output)
    try:
        written = claude_code.build(canon_root(args.root), output, args.python)
    except adapters.AdapterError as error:
        print(f"plugin: {_printable(str(error))}", file=sys.stderr)
        return 2
    plugin, market = claude_code.PLUGIN, claude_code.MARKETPLACE
    print(f"Wrote {len(written)} file(s): the {plugin} plugin and the {market} marketplace")
    print(f"  claude plugin marketplace add {_printable(str(output))}")
    print(f"  claude plugin install {claude_code.PLUGIN}@{claude_code.MARKETPLACE}")
    print("To remove the plugin, its marketplace, Claude Code's cached copy and this folder later:")
    print(f"  {NAME} uninstall --agent claude-code --output {_printable(str(output))}")
    return 0


def _run_plugin_uninstall(args: argparse.Namespace) -> int:
    from .adapters import claude_code

    if args.agent != "claude-code":
        print("uninstall: --output applies to --agent claude-code only", file=sys.stderr)
        return 2
    removal = claude_code.uninstall_plugin(Path(args.output), force=args.force)
    print(f"Removed {len(removal.removed)} item(s) for claude-code" + (":" if removal.removed else ""))
    for item in removal.removed:
        print(f"  removed: {_printable(item)}")
    for problem in removal.problems:
        print(f"  left in place: {_printable(problem)}")
    return 1 if removal.problems else 0


def _run_install(args: argparse.Namespace) -> int:
    if args.command == "uninstall" and args.output is not None:
        return _run_plugin_uninstall(args)
    adapter = _adapter(args.agent)
    project = Path(args.project)
    if not project.is_dir():
        print(f"install: {project} is not a directory", file=sys.stderr)
        return 2
    try:
        if args.command == "install":
            root = canon_root(args.root)
            result = adapter.install(root, project, hooks=args.hooks, mcp=args.mcp)
            print(f"Installed {len(result.written)} file(s) for {args.agent} in {project}")
            for name in result.already:
                print(f"  not written again: {_printable(name)}, which {args.agent} already loads from another folder")
            for other in result.doubled:
                print(
                    f"  {other} also reads these skills and now loads them twice; run "
                    f"`{NAME} uninstall --agent {other}` then `{NAME} install --agent {other}` to share them"
                )
            # The files' paths do not depend on the interpreter, so any name will do (the zipapp has none to give).
            hook_paths = {item.path for item in adapter.render_hooks(python="python")}
            mcp_paths = {item.path for item in adapter.render_mcp(python="python")}
            for path in result.skipped:
                verb = "hook-config" if path in hook_paths else "mcp-config" if path in mcp_paths else "export"
                print(
                    f"  left alone (not written by Pharaohs): {_printable(path)}; "
                    f"`{NAME} {verb} --agent {args.agent}` writes it for you to merge by hand"
                )
            _print_manual_blocks(args, adapter, root)
        else:
            removed, kept = adapter.uninstall(project)
            print(f"Removed {len(removed)} file(s) for {args.agent} from {project}")
            for path in kept:
                print(f"  kept (edited since install): {_printable(path)}")
            if kept:
                print("  the install record keeps listing these until you remove them and uninstall again")
    except (adapters.AdapterError, ValueError) as error:
        print(f"{args.command}: {_printable(str(error))}", file=sys.stderr)
        return 2
    return 0


def _print_manual_blocks(args: argparse.Namespace, adapter: adapters.Adapter, root: Path) -> None:
    """Name each hook or MCP block that install does not write, because it belongs in a file Pharaohs never edits."""
    from .adapters import hook_files, mcp_files

    owned = {
        item.path
        for item in adapter.render(root, hooks=args.hooks, mcp=args.mcp)
        if item.merge is not None or not item.optional
    }
    groups: list[tuple[str, list[tuple[str, str]]]] = []
    if args.hooks and args.agent in hook_files.CONFIGS:
        groups.append(("hook-config", [(c.path, c.scope) for c in hook_files.configs(args.agent, "python")]))
    if args.mcp and args.agent in mcp_files.CONFIGS:
        groups.append(("mcp-config", [(c.path, c.scope) for c in mcp_files.configs(args.agent, "python")]))
    for verb, files in groups:
        for path, scope in files:
            if scope in {"file", "append"} or path in owned:
                continue
            where = "your user configuration" if scope == "user" else "a settings file Pharaohs does not edit"
            print(
                f"  not written: {_printable(path)} is {where}; "
                f"`{NAME} {verb} --agent {args.agent}` prints the block to merge by hand"
            )


def _run_doctor(args: argparse.Namespace) -> int:
    if args.agent:
        return _run_agent_doctor(args)
    if args.harnesses:
        return _run_harness_doctor(args)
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


def _run_declarations(args: argparse.Namespace) -> int:
    from . import declarations

    root = _root(args.path)
    if args.action == "build":
        proofs = declarations.build(root)
        errors: list[str] = []
    else:
        errors, proofs = declarations.check(root)
    failed = [p for p in proofs if not p.proven]
    if args.json:
        _json_print(
            {
                "errors": errors,
                "proven": len(proofs) - len(failed),
                "total": len(proofs),
                "failures": {p.id: p.errors for p in failed},
            }
        )
    else:
        for error in errors:
            print(f"error: {error}")
        for proof in failed:
            for error in proof.errors:
                print(f"{proof.id}: {error}")
        print(f"Declarations: {len(proofs) - len(failed)} of {len(proofs)} proven by their cases")
    return 1 if errors or failed else 0


def ledger_actions() -> tuple[str, ...]:
    from .ledger import ACTIONS

    return ACTIONS


def _read_anchor(value: str) -> dict[str, Any]:
    from .ledger import parse_anchor

    candidate = Path(value)
    # A file wins over the SEQ:HASH form: a Windows path ("C:\\...") has a colon too.
    if candidate.is_file():
        return parse_anchor(json.loads(candidate.read_text(encoding="utf-8")))
    return parse_anchor(value)


def _ledger_fields(args: argparse.Namespace) -> dict[str, Any]:
    import hashlib

    from .ledger import tree_state

    kind, _, actor_id = args.actor.partition(":")
    fields: dict[str, Any] = {
        "task": args.task,
        "actor": {"kind": kind, "id": actor_id},
        "action": args.step,
        "declaration_ids": list(args.declaration),
        "tree": tree_state(_root(args.root), Path(args.file)),
    }
    risk, decision = args.risk, args.decision
    if args.assess:
        assessment = assess(args.assess)
        risk = risk or assessment.risk_level
        cited = {i for s in assessment.signals if s.active for i in s.declaration_ids}
        fields["declaration_ids"] = sorted(set(fields["declaration_ids"]) | cited)
        if decision is None and args.step == "assess":
            decision = "ask" if assessment.requires_confirmation else "allow"
    fields["risk"] = risk or "low"
    fields["decision"] = decision or "record"
    item: dict[str, Any] = {}
    if args.ran:
        item["command"] = args.ran
    if args.exit is not None:
        item["exit"] = args.exit
    if args.touched:
        root = _root(args.root)
        item["files"] = [
            {"path": name, "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest()} for name in args.touched
        ]
    if args.note:
        item["note"] = args.note
    fields["evidence"] = [item] if item else []
    return fields


def _run_ledger(args: argparse.Namespace) -> int:
    from . import ledger

    path = Path(args.file)
    try:
        if args.ledger_action == "verify":
            anchor = _read_anchor(args.anchor) if args.anchor else None
            result = ledger.verify(path, anchor)
            if args.json:
                _json_print(result.to_dict())
            elif result.error is None:
                anchored = " against the anchor" if anchor else " (no anchor: a cut-off tail would not show)"
                print(f"Ledger: valid, {len(result.entries)} entries{anchored}")
            else:
                where = f"line {result.error.line}" if result.error.line else "the anchor"
                print(f"Ledger: INVALID at {where} [{result.error.code}]: {result.error.message}")
            return 0 if result.valid else 1
        if args.ledger_action == "seal":
            _json_print(ledger.seal(path))
            return 0
        if args.ledger_action == "status":
            checked = ledger.verify(path)
            if not checked.valid or not checked.entries:
                print("Ledger: UNVERIFIED (the ledger is empty or invalid)")
                return 1
            state = ledger.freshness(checked.entries[-1], _root(args.root), path)
            print(f"Ledger: {state} (entry {checked.entries[-1]['seq']})")
            return 0 if state == "CURRENT" else 1
        entry, redacted = ledger.append(path, _ledger_fields(args))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.json:
        _json_print(entry)
    else:
        print(f"Ledger: appended entry {entry['seq']} ({entry['action']}, {entry['risk']}, {entry['decision']})")
    if redacted:
        print(f"Redacted {len(redacted)} secret(s) before writing: {', '.join(sorted(set(redacted)))}", file=sys.stderr)
    return 0


def _run_canon(args: argparse.Namespace) -> int:
    from . import canon

    root = _root(args.root)
    doc, problems = canon.check(root)
    skills = [str(entry.get("id")) for entry in doc.get("skills", []) if isinstance(entry, dict)]
    if args.json:
        _json_print({"skills": skills, "problems": problems})
    else:
        for problem in problems:
            print(f"FAIL {problem}")
        print(f"Canon: {len(skills)} skills, {len(problems)} problem(s)")
    return 1 if problems else 0


def _run_weighing(args: argparse.Namespace) -> int:
    import subprocess

    from . import weighing

    root = _root(args.path)
    if args.action == "board":
        errors = weighing.validate(weighing.read_jsonl(root / weighing.DEV), "dev")
        if (root / weighing.TEST).is_file():
            errors += weighing.validate(weighing.read_jsonl(root / weighing.TEST), "test")
        for error in errors:
            print(f"error: {error}")
        if errors:
            return 1
        if args.check:
            fresh = weighing.board_is_fresh(root)
            print("Scoreboard: fresh" if fresh else "Scoreboard: stale; run `pharaohs weighing board`")
            return 0 if fresh else 1
        weighing.write_board(root)
        print(f"Scoreboard: wrote {weighing.BOARD_MD.as_posix()} and {weighing.BOARD_JSON.as_posix()}")
        return 0
    split_path = root / (weighing.DEV if args.split == "dev" else weighing.TEST)
    try:
        tasks = weighing.read_jsonl(split_path)
        errors = weighing.validate(tasks, args.split)
        if errors:
            raise ValueError("; ".join(errors[:5]))
        if args.split == "test":
            if not args.key:
                raise ValueError("the test split is hashed: pass --key with the owner's key file")
            tasks = weighing.unlock(tasks, json.loads(Path(args.key).read_text(encoding="utf-8")))
        if args.record and (args.split != "test" or args.predictions):
            raise ValueError("--record stores the engine's test result: use it with --split test and no --predictions")
        if args.predictions:
            predictions = weighing.read_predictions(Path(args.predictions))
        else:
            predictions = weighing.engine_predictions(tasks)
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    result = weighing.score(tasks, predictions).to_dict()
    if args.record:
        command = ["git", "rev-parse", "--short", "HEAD"]
        head = subprocess.run(command, cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)
        # The ids of under-rated tasks would reveal that those tasks are labeled high or critical.
        published = {key: value for key, value in result.items() if key != "under_severe_ids"}
        record = {"commit": head.stdout.strip() or "unknown", "score": published}
        (root / weighing.TEST_RESULT).write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")
    if args.json:
        _json_print(result)
    else:
        print(
            f"Weighing ({args.split}): {result['under_severe']} of {result['severe']} high/critical tasks under-rated "
            f"({result['under_severe_rate']:.1%}); exact level {result['exact']} of {result['total']} "
            f"({result['exact_rate']:.1%}); {result['over']} over-rated; {len(result['missing'])} missing"
        )
    return 0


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
    root = catalog_root(args.root)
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
    native: list[str] = []
    try:
        if (root / adapters.CANON).is_file():
            native = _adapter(args.agent).write(root, output)
        else:
            print(f"export: no canon in {root}; native files skipped", file=sys.stderr)
    except adapters.AdapterError as error:
        print(f"export: {_printable(str(error))}", file=sys.stderr)
        return 2
    manifest = {"agent": args.agent, "count": len(records), "skills": [r.id for r in records], "native": native}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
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
    front_matter = render_spec(
        {
            "id": args.id,
            "name": name,
            "slug": slug,
            "version": "0.1.0",
            "status": "draft",
            "summary": f"Define the outcome and workflow for {name.lower()}.",
            "description": f"Use when a request requires {name.lower()} and the declared inputs and safety boundaries "
            "are available.",
            "domains": [domain],
            "capabilities": ["analysis"],
            "skill_type": "procedure",
            "keywords": [slug],
            "inputs": ["task-description"],
            "outputs": ["verified-result"],
            "risk": {"level": "low", "confirmation": "never"},
            "compatible_harnesses": ["generic", "claude-code", "cursor", "codex"],
        }
    )
    path.write_text(
        (
            front_matter + f"# {name}\n\n## When to Use\n\nUse when the request clearly requires {name.lower()}.\n\n"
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
            payload = lookup(args.identifier, root, _load_records(catalog_root(args.root))[0])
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
    if args.command == "declarations":
        return _run_declarations(args)
    if args.command == "canon":
        return _run_canon(args)
    if args.command == "weighing":
        return _run_weighing(args)
    if args.command == "ledger":
        return _run_ledger(args)
    if args.command == "scan":
        return _run_scan(args)
    if args.command == "quality":
        return _run_quality(args)
    if args.command in {"duplicates", "coverage", "relationships", "packs"}:
        return _run_intelligence(args)
    if args.command == "export":
        return _run_export(args)
    if args.command in {"install", "uninstall"}:
        return _run_install(args)
    if args.command == "mcp":
        from .mcp import serve

        mcp_root = Path(args.root)
        # Away from a checkout, route over the bundled canon as well as any skills installed in the project.
        return serve(mcp_root, skills=None if is_checkout(mcp_root.resolve()) else bundled_root() / "skills")
    if args.command == "plugin":
        return _run_plugin(args)
    if args.command == "hook-config":
        return _run_hook_config(args)
    if args.command == "mcp-config":
        return _run_mcp_config(args)
    if args.command == "hook":
        from .hooks import main as hook_main

        return hook_main([args.harness, args.event])
    if args.command == "create-skill":
        return _run_create_skill(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
