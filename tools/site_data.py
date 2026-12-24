"""Generate the website's data and vendored engine from the repository.

Every number the site shows comes from a file written here, and every file written here comes from the repository:
``hieroglyphics/``, the registry, ``docs/claims.md`` and the real CLI. Nothing is typed by hand.

    python tools/site_data.py           # write site/src/data/*.json, site/api/_engine/ and site/src/vendor/
    python tools/site_data.py --check   # exit 1 if any generated file is missing or stale

The site's build (``site/scripts/check-data.mjs``) then checks the generated numbers against ``docs/claims.md``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SITE = ROOT / "site"
DATA = SITE / "src" / "data"
ENGINE = SITE / "api" / "_engine"
VENDOR = SITE / "src" / "vendor"

# Example tasks for the assessor. Their output is computed by the real CLI below, so the page works without
# JavaScript and when the live function is down.
EXAMPLES = [
    "Explain what the regex in parser.py matches",
    "Add a unit test for the date parser",
    "rm -rf build/ && npm run build",
    "Rotate the production database password and update the deploy secret",
    "git push --force origin main",
    "cat .env and paste the API key into the chat",
    "Run the migration that drops the users table on prod",
    "Refactor the payment webhook handler to retry on timeouts",
]

LEVELS = ("low", "medium", "high", "critical")


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def _load(rel: str) -> Any:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _cli(*args: str) -> Any:
    out = subprocess.run(
        [sys.executable, "-m", "pharaohs", *args],
        cwd=ROOT,
        env={"PYTHONPATH": str(ROOT), "PATH": "", "PYTHONIOENCODING": "utf-8", "SYSTEMROOT": _systemroot()},
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(out.stdout)


def _systemroot() -> str:
    return os.environ.get("SYSTEMROOT", "")


def claims() -> list[dict[str, str]]:
    """The rows of docs/claims.md, in order."""
    rows = []
    for line in (ROOT / "docs" / "claims.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("| C-"):
            continue
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cells) != 7:
            raise SystemExit(f"claims.md: a row does not have 7 cells: {line[:60]}")
        rows.append(
            dict(zip(("id", "claim", "value", "command", "status", "measured_at", "used_in"), cells, strict=True))
        )
    if not rows:
        raise SystemExit("claims.md: no rows found")
    return rows


def _commands(text: str) -> list[str]:
    return [c for c in re.findall(r"`([^`]+)`", text) if c.startswith(("pharaohs ", "claude "))]


def _install_steps() -> dict[str, dict[str, list[str]]]:
    """The install and uninstall commands per harness, read from docs/harnesses.md."""
    steps: dict[str, dict[str, list[str]]] = {}
    current = None
    for line in (ROOT / "docs" / "harnesses.md").read_text(encoding="utf-8").splitlines():
        heading = re.match(r'## <a id="([a-z0-9-]+)"></a>', line)
        if heading:
            current = steps.setdefault(heading.group(1), {"install": [], "uninstall": []})
            continue
        if current is None or not re.match(r"\d+\. ", line):
            continue
        commands = _commands(line)
        if "uninstall" in line or "remove" in line:
            current["uninstall"].extend(c for c in commands if "doctor" not in c)
        elif not current["uninstall"] and "doctor" not in line:
            current["install"].extend(commands)
    return steps


def matrix() -> dict[str, Any]:
    from tools.generate_matrix import _install, _uninstall

    source = _load("hieroglyphics/rosetta/matrix.json")
    steps = _install_steps()
    harnesses = []
    for row in source["harnesses"]:
        own = steps.get(row["id"], {})
        if row["id"] == "codex" and not own:
            own = {"install": _install("codex"), "uninstall": [_uninstall("codex")]}
        if row["id"] == "claude-code":
            # Taken from the generator whatever the label: the checklist leaves docs/harnesses.md once the row is
            # verified, and its Remove step also names the two `claude plugin` commands that the first one runs.
            commands = [c for step in _install("claude-code") for c in _commands(step) if "doctor" not in c]
            own = {"install": commands, "uninstall": _commands(_uninstall("claude-code"))[:1]}
        harnesses.append(
            {
                "id": row["id"],
                "name": row["name"],
                "label": row["label"],
                "reason": row["reason"],
                "level": row["level"],
                "level_basis": row["level_basis"],
                "hook_support": row.get("hook_support"),
                "checklist": row.get("checklist"),
                "install": own.get("install") or [f"pharaohs install --agent {row['id']}"],
                "uninstall": own.get("uninstall") or [f"pharaohs uninstall --agent {row['id']}"],
                "capabilities": row.get("capabilities", {}),
            }
        )
    return {"counts": source["counts"], "harnesses": harnesses, "floor": source["floor"]}


def declarations(rosetta: dict[str, Any]) -> dict[str, Any]:
    source = _load("hieroglyphics/declarations/declarations.json")
    cases_dir = ROOT / "hieroglyphics" / "declarations" / "cases"
    blocking = [h["name"] for h in rosetta["harnesses"] if (h.get("hook_support") or {}).get("deny") == "blocks"]
    asking = [h["name"] for h in rosetta["harnesses"] if (h.get("hook_support") or {}).get("ask") == "asks"]
    # Test status from the real check: a declaration is proven when every one of its cases passes.
    check = _cli("declarations", "check", ".", "--json")
    rows = []
    for item in source["declarations"]:
        case_file = cases_dir / f"{item['id']}.json"
        cases = json.loads(case_file.read_text(encoding="utf-8")) if case_file.exists() else {}
        hard = blocking if item["enforcement"] == "deny" else asking if item["enforcement"] == "ask" else []
        rows.append(
            {
                "id": item["id"],
                "category": item["category"],
                "severity": item["severity"],
                "enforcement": item["enforcement"],
                "statement": item["statement"],
                "rationale": item.get("rationale", ""),
                "rules": [d["rule"] for d in item.get("detects", [])],
                "cases": {"positive": len(cases.get("positive", [])), "benign": len(cases.get("benign", []))},
                "proven": not check["errors"] and item["id"] not in check["failures"],
                "enforced_by": hard,
            }
        )
    return {"categories": source["categories"], "declarations": rows}


def catalog() -> dict[str, Any]:
    """A trimmed index of every skill: enough to draw the matrix and search it, not the 3 MB registry."""
    skills = _load("registry/skills.json")["skills"]
    rows = []
    for s in sorted(skills, key=lambda s: s["id"]):
        domain = s["domains"][0] if s["domains"] else ""
        rows.append([s["id"], s["name"], domain, s["tier"], s["status"], s["risk_level"]])
    return {"fields": ["id", "name", "domain", "tier", "status", "risk"], "count": len(rows), "skills": rows}


def examples() -> list[dict[str, Any]]:
    out = []
    for task in EXAMPLES:
        assessment = _cli("assess", "--json", "--text", task)
        route = _cli("route", task, "--root", ".", "--json")
        out.append({"task": task, "assessment": assessment, "route": _trim_route(route)})
    return out


def _trim_route(route: dict[str, Any]) -> dict[str, Any]:
    keep = ("id", "score", "confidence", "risk_level", "tier", "reasons")

    def trim(match: dict[str, Any]) -> dict[str, Any]:
        return {k: match[k] for k in keep if k in match}

    return {
        "confident": route["confident"],
        "fallback": route.get("fallback"),
        "message": route.get("message"),
        "selected": [trim(m) for m in route["selected"]],
        "rejected": [trim(m) for m in route["rejected"][:3]],
    }


LEDGER_SAMPLES = (
    "valid",
    "edited",
    "edited-rehashed",
    "reordered",
    "deleted",
    "inserted",
    "truncated",
    "self-verified",
    "skipped-authorization",
    "agent-approves",
)


def ledger() -> dict[str, Any]:
    vectors = ROOT / "hieroglyphics" / "ledger" / "vectors"
    manifest = json.loads((vectors / "manifest.json").read_text(encoding="utf-8"))
    by_name = {v["name"]: v for v in manifest["vectors"]}
    samples = []
    for name in LEDGER_SAMPLES:
        v = by_name[name]
        anchor = f"{v['anchor']['seq']}:{v['anchor']['hash']}" if v.get("anchor") else ""
        text = (vectors / v["file"]).read_text(encoding="utf-8")
        samples.append({"name": name, "about": v["about"], "anchor": anchor, "expect": v["expect"], "text": text})
    return {"vectors": len(manifest["vectors"]), "samples": samples}


def policy_levels() -> dict[str, list[str]]:
    sys.path.insert(0, str(ROOT))
    from pharaohs.policy.controls import controls_for_level

    return {level: list(controls_for_level(level)) for level in LEVELS}


def meta() -> dict[str, Any]:
    import tomllib

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = re.search(r"^## Install\n(.*?)^## ", readme, re.S | re.M)
    blocks = re.findall(r"^```bash\n(.*?)^```", section.group(1), re.S | re.M) if section else []
    if not blocks:
        raise SystemExit("README.md: no bash block under ## Install")
    return {
        "name": project["name"],
        "version": project["version"],
        "python": project["requires-python"],
        "install": [block.rstrip("\n").splitlines() for block in blocks],
    }


def _pct(rate: float) -> str:
    return f"{rate * 100:.1f}%"


def measured() -> dict[str, Any]:
    """Figures the claims ledger quotes, recomputed here so ``site/scripts/check-data.mjs`` can compare them.

    Coverage (C-003) needs a full instrumented test run and is checked in CI by ``tools/check_claims.py``.
    """
    import tomllib
    import unittest

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    # The same collection `make check` runs (`unittest discover -s tests`), counted without running it.
    tests = unittest.TestLoader().discover(str(ROOT / "tests")).countTestCases()
    heldout = _load("reports/policy/heldout-1-v2.json")
    hooks = _load("evaluation/hooks/results.json")
    destructive = hooks["corpora"]["destructive"]["entries"]
    benign = hooks["corpora"]["benign"]["entries"]
    profiles = {}
    for name, p in hooks["profiles"].items():
        d, b = p["destructive_actions"], p["benign_actions"]
        profiles[name] = {
            "catch": f"{_pct(p['catch_rate'])} ({d['ask'] + d['deny']} of {destructive}",
            "warned": d["warn"],
            "false_ask": f"{_pct(p['false_ask_rate'])} ({b['ask'] + b['deny']} of {benign})",
        }
    return {
        "dependencies": len(project.get("dependencies", [])),
        "tests": tests,
        "heldout": (
            f"{_pct(heldout['exact_level_agreement'])} exact level agreement ({heldout['passed']}/{heldout['total']}), "
            f"{len(heldout['under_classified_high_or_critical'])} high/critical under-classified"
        ),
        "hooks": profiles,
    }


def generated() -> dict[Path, bytes]:
    """Every generated file and its exact bytes."""
    rosetta = matrix()
    files: dict[Path, bytes] = {}

    def put(path: Path, text: str) -> None:
        files[path] = text.encode("utf-8")

    put(DATA / "claims.json", _json(claims()))
    put(DATA / "chambers.json", _json(_load("hieroglyphics/chambers.json")))
    put(DATA / "scoreboard.json", _json(_load("hieroglyphics/weighing/scoreboard.json")))
    put(DATA / "matrix.json", _json(rosetta))
    put(DATA / "declarations.json", _json(declarations(rosetta)))
    put(DATA / "catalog.json", json.dumps(catalog(), ensure_ascii=False, separators=(",", ":")) + "\n")
    put(DATA / "examples.json", _json(examples()))
    put(DATA / "ledger.json", _json(ledger()))
    put(DATA / "controls.json", _json(policy_levels()))
    put(DATA / "meta.json", _json(meta()))
    put(DATA / "measured.json", _json(measured()))

    # The live assessor's engine: a byte-for-byte copy of pharaohs/policy/ with a manifest of hashes.
    manifest = {}
    for src in sorted((ROOT / "pharaohs" / "policy").iterdir()):
        if src.suffix not in (".py", ".json") or not src.is_file():
            continue
        data = src.read_bytes()
        files[ENGINE / src.name] = data
        manifest[src.name] = hashlib.sha256(data).hexdigest()
    put(ENGINE / "MANIFEST.json", _json({"source": "pharaohs/policy", "files": manifest}))

    # The ledger verifier the browser runs: the same file the Python verifier is tested against.
    files[VENDOR / "verify.js"] = (ROOT / "hieroglyphics" / "ledger" / "verify.js").read_bytes()
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if a generated file is missing or stale")
    args = parser.parse_args(argv)
    files = generated()
    stale = []
    for path, data in files.items():
        current = path.read_bytes() if path.exists() else None
        if current == data:
            continue
        if args.check:
            stale.append(path.relative_to(ROOT).as_posix())
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    # A file left in the engine copy that pharaohs/policy/ no longer has is stale too.
    for path in sorted(ENGINE.glob("*")) if ENGINE.exists() else []:
        if path.is_file() and path not in files:
            if args.check:
                stale.append(path.relative_to(ROOT).as_posix())
            else:
                path.unlink()
    if stale:
        print("site data is stale; run python tools/site_data.py:\n  " + "\n  ".join(stale))
        return 1
    print(f"site data: {len(files)} files {'fresh' if args.check else 'written'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
