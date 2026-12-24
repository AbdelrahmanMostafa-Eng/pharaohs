"""Command-line entry points for local policy management."""

from __future__ import annotations

import argparse
import json
from typing import Any


def add_commands(subparsers: Any) -> None:
    for group, commands in {
        "pack": ("list", "validate", "enable", "disable"),
        "policy": ("check", "explain", "diff"),
    }.items():
        parent = subparsers.add_parser(group, help=f"manage local {group} configuration")
        actions = parent.add_subparsers(dest="action", required=True)
        for name in commands:
            parser = actions.add_parser(name, help=f"{name} local {group} data")
            parser.add_argument("--json", action="store_true", help="print versioned JSON")
            parser.add_argument("--root", default=".", help="project directory")
            if group == "pack" and name != "list":
                parser.add_argument("pack", help="pack ID or local file (an ID for disable)")
            if group == "policy" and name != "diff":
                parser.add_argument("--file", help="local TOML policy (default: project pharaohs.toml)")
            if name == "explain":
                parser.add_argument("task", help="task to assess")
            if name == "diff":
                parser.add_argument("old")
                parser.add_argument("new")
                parser.add_argument("--tasks", required=True, help="JSON file containing sample tasks")


def run(args: argparse.Namespace) -> int:
    from .policy import assess
    from .project_policy import (
        apply_policy,
        builtin_packs,
        check,
        load_policy,
        local_path,
        read_document,
        resolve_pack,
        set_pack,
    )

    root = local_path(args.root)
    result: dict[str, Any]
    if args.command == "pack":
        if args.action == "list":
            result = {"available": sorted(builtin_packs()), "enabled": list(load_policy(root / "pharaohs.toml").packs)}
        elif args.action == "validate":
            pack = resolve_pack(args.pack, root)
            result = {"id": pack["id"], "passed": len(pack["tests"])}
        else:
            result = {"id": set_pack(root, args.pack, args.action == "enable")}
    elif args.action == "diff":
        old, new = (load_policy(root / local_path(name), optional=False) for name in (args.old, args.new))
        sample = check(json.loads(read_document(root / local_path(args.tasks))), "policy-tasks")
        changes = []
        for text in sample["tasks"]:
            base = assess(text)
            before, after = (apply_policy(text, base, side) for side in (old, new))
            changes.append(
                {
                    "task": text,
                    "before": before.risk_level,
                    "after": after.risk_level,
                    "added_controls": sorted(set(after.required_controls) - set(before.required_controls)),
                    "removed_controls": sorted(set(before.required_controls) - set(after.required_controls)),
                    "confirmation_before": before.requires_confirmation,
                    "confirmation_after": after.requires_confirmation,
                }
            )
        result = {"tasks": changes}
    else:
        path = root / local_path(args.file or "pharaohs.toml")
        policy = load_policy(path, optional=args.file is None)
        result = {"settings": policy.settings, "packs": list(policy.packs), "rules": len(policy.rules)}
        if args.action == "explain":
            result = apply_policy(args.task, assess(args.task), policy).to_dict()
    payload = {"schema_version": 1, "command": f"{args.command} {args.action}", "result": result}
    if args.json:
        print(json.dumps(payload, sort_keys=True, indent=2))
    else:
        print(f"{args.command} {args.action}")
        print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False))
    return 0
