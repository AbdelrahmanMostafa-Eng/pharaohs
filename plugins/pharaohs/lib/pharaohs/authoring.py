"""Author and review skills using the current catalog and Phase 1 gates."""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from .project_policy import local_path
from .quality import SKILL_SCENARIO_FORMAT, STABLE_MIN_SCORE, score_skill
from .skilllib.frontmatter import read_skill_file
from .skilllib.registry import SkillRecord, discover, validate_skill


def scaffold(root: Path, name: str) -> dict[str, Any]:
    if not re.fullmatch(r"(?:_core|[a-z][a-z0-9-]*)/[a-z][a-z0-9-]*", name):
        raise ValueError("use domain/skill-slug")
    domain, slug = name.split("/")
    skill_id = f"{domain}.{slug}"
    from .cli import _run_create_skill

    skill = local_path(str(root / "skills" / domain / slug / "SKILL.md"))
    cases = local_path(str(root / "evaluation" / "skills" / (skill_id + ".json")))
    if cases.exists() or skill.parent.exists():
        raise ValueError(f"skill or scenario file already exists for {skill_id}")
    cases.parent.mkdir(parents=True, exist_ok=True)
    # Reserve the case file exclusively. An interrupted scaffold remains ineligible for promotion.
    with cases.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(
            {"format": SKILL_SCENARIO_FORMAT, "skill": skill_id, "positive": [], "negative": []}, stream, indent=2
        )
        stream.write("\n")
    import contextlib
    import io

    try:
        with contextlib.redirect_stdout(io.StringIO()):
            _run_create_skill(argparse.Namespace(id=skill_id, domain=domain, name=None, root=str(root), json=False))
    except BaseException:
        cases.unlink()
        raise
    return {
        "schema_version": 1,
        "id": skill_id,
        "files": [skill.relative_to(root).as_posix(), cases.relative_to(root).as_posix()],
    }


def review(path: Path, root: Path) -> dict[str, Any]:
    target = (path / "SKILL.md" if path.is_dir() else path).resolve()
    if not target.is_relative_to(root / "skills"):
        raise ValueError("skill must be in the specified project catalog")
    issues = [i.message for i in validate_skill(target, root=root)]
    records, discovery = discover(root)
    relative = target.relative_to(root).as_posix()
    issues.extend(i.message for i in discovery if i.path == relative)
    record = next((r for r in records if r.path == relative), None)
    score = 0
    if record:
        report = score_skill(record, root, records)
        score = report.score
        issues.extend(report.issues)
        if score < STABLE_MIN_SCORE:
            issues.append(f"quality score {score} is below {STABLE_MIN_SCORE}")
        if report.dimensions["risk_honesty"] < 15:
            issues.append("risk metadata understates the assessed risk")
    else:
        issues.append("skill is absent from the validated catalog")
    return {
        "schema_version": 1,
        "path": relative,
        "eligible": not issues,
        "score": score,
        "missing": sorted(set(issues)),
    }


def clusters(records: list[SkillRecord], root: Path) -> list[list[str]]:
    sets = {}
    frequency: Counter[tuple[str, ...]] = Counter()
    for r in records:
        _, body = read_skill_file(root / r.path)
        words = re.findall(r"\w+", body.casefold())
        shingles = {tuple(words[i : i + 4]) for i in range(len(words) - 3)}
        if shingles:
            sets[r.id] = shingles
            frequency.update(shingles)
    parent = {key: key for key in sets}

    def leader(key: str) -> str:
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    postings: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for key, shingles in sorted(sets.items()):
        # For Jaccard >= 0.85, two ordered sets share a token in their prefixes.
        prefix = sorted(shingles, key=lambda sh: (frequency[sh], sh))[
            : len(shingles) - math.ceil(0.85 * len(shingles)) + 1
        ]
        candidates = {other for sh in prefix for other in postings[sh]}
        for other in candidates:
            if leader(key) == leader(other):
                continue
            previous = sets[other]
            if 100 * len(previous & shingles) >= 85 * len(previous | shingles):
                parent[leader(other)] = leader(key)
        for sh in prefix:
            postings[sh].append(key)
    groups: dict[str, list[str]] = defaultdict(list)
    for key in sorted(sets):
        groups[leader(key)].append(key)
    return sorted(group for group in groups.values() if len(group) > 1)


def run(args: argparse.Namespace) -> int:
    root = local_path(args.root).resolve()
    if args.command == "catalog":
        groups = clusters(discover(root)[0], root)
        result = {
            "schema_version": 1,
            "cluster_count": len(groups),
            "skills_in_clusters": sum(map(len, groups)),
            "clusters": [{"count": len(group), "examples": group[:5]} for group in groups],
        }
    elif args.action == "new":
        result = scaffold(root, args.name)
    else:
        result = review(root / local_path(args.path), root)
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(result.get("eligible") is False)
