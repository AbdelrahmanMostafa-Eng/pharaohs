"""Generate ``hieroglyphics/rosetta/matrix.json``, the harness support matrix, from evidence only.

Inputs: ``capabilities.json`` (what official documentation establishes), ``floor.json`` (the 33 harnesses the
reference projects support) and ``reports/rosetta/<harness>/result.json`` (clean-session test results). Labels:

- ``verified``: a result file whose every step passed, model session included. The entry carries the file's path
  and SHA-256, so a hand edit to the matrix or the result fails ``--check``.
- ``documented``: a result file that did not reach ``verified``, or a capability entry whose skills directory and
  rules file both rest on official sources (not on search snippets).
- ``generic``: anything else, always with a reason. Such a harness gets ``AGENTS.md`` and ``.agents/skills``.

Each harness also gets the enforcement ``level`` Pharaohs ships for it (3: a pre-tool hook and its registration;
2: the MCP tools and the rules file; 1: the rules file and the CLI), and ``hook_support``: what that level does
for a declaration enforced by ``deny``, ``ask`` or ``warn``. The level says what ships, not what was run; the label
says what was run. ``docs/harnesses.md``, the manual checklist for each ``documented`` harness, is generated too.

Run: ``python3 tools/generate_matrix.py [--check]``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pharaohs import hooks  # noqa: E402
from pharaohs.adapters import hook_files, mcp_files  # noqa: E402

ROSETTA = ROOT / "hieroglyphics" / "rosetta"
RESULTS = ROOT / "reports" / "rosetta"
OUT = ROSETTA / "matrix.json"
CHECKLISTS = ROOT / "docs" / "harnesses.md"
ENFORCEMENT = ("deny", "ask", "warn")
INSTALL_FACTS = ("skills_dir", "rules_file")


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _result(harness: str) -> tuple[dict[str, Any], dict[str, str]] | None:
    path = RESULTS / harness / "result.json"
    if not path.is_file():
        return None
    raw = path.read_bytes()
    return json.loads(raw), {"result": path.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(raw).hexdigest()}


def _entry(harness: dict[str, Any]) -> dict[str, Any]:
    found = _result(harness["id"])
    if found is not None:
        result, evidence = found
        steps = result.get("steps", [])
        accepted = {"passed", "informational"} if harness["id"] == "kilo-code" else {"passed"}
        open_steps = [
            f"{s.get('step') or s.get('name')} {s.get('status')}" for s in steps if s.get("status") not in accepted
        ]
        passed = bool(steps) and not open_steps and result.get("label") == "verified"
        if passed:
            claim = result.get("verified_claim")
            reason = "every clean-session step passed" + (f": {claim}" if isinstance(claim, str) and claim else "")
            return {"label": "verified", "reason": reason, "evidence": evidence}
        if harness["id"] == "codex":
            notes = {
                "install": "CLI accepted MCP registration",
                "doctor": "doctor passed",
                "hook-contract-replay": "documented hook payloads replayed",
                "uninstall": "uninstall matched baseline",
            }
            completed = [notes[s["step"]] for s in steps if s.get("status") == "passed" and s["step"] in notes]
            if completed:
                pending = [s for s in steps if s.get("status") != "passed"]
                if pending and all(s["status"] == "not run" for s in pending):
                    remaining = (
                        "Pending authenticated checks cover hook blocks and allows, the negative control, "
                        "the MCP call, and replaying a captured event."
                    )
                else:
                    remaining = ", ".join(s.replace("-", " ") for s in open_steps) + "."
                return {
                    "label": "documented",
                    "reason": ", ".join(completed) + ". " + remaining,
                    "evidence": evidence,
                }
        proven = result.get("proven")
        if isinstance(proven, str) and proven:
            remaining = ", ".join(s.replace("-", " ") for s in open_steps)
            return {"label": "documented", "reason": f"{proven}. Not passed yet: {remaining}.", "evidence": evidence}
        return {
            "label": "documented",
            "reason": "clean-session test without a passing model session: " + ", ".join(open_steps),
            "evidence": evidence,
        }
    capabilities = harness["capabilities"]
    unverified = set(harness.get("unverified", []))
    missing = [fact for fact in INSTALL_FACTS if capabilities.get(fact) is None]
    snippet = [fact for fact in INSTALL_FACTS if fact in unverified]
    if harness["id"] == "generic":
        return {"label": "generic", "reason": "the portable fallback: AGENTS.md and .agents/skills", "evidence": {}}
    if missing or snippet:
        why = []
        if missing:
            why.append("not established: " + ", ".join(missing))
        if snippet:
            why.append("from search snippets only: " + ", ".join(snippet))
        return {"label": "generic", "reason": "; ".join(why), "evidence": {"sources": harness.get("sources", [])}}
    return {
        "label": "documented",
        "reason": "official sources give the skills directory and rules file; no clean-session test yet",
        "evidence": {"sources": harness.get("sources", [])},
    }


def _level(harness: str) -> tuple[int, str]:
    if (harness, "pre-tool-use") in hooks.HANDLERS and (harness == "claude-code" or harness in hook_files.CONFIGS):
        return 3, "a Pharaohs pre-tool hook and its registration ship for it"
    if harness == "claude-code" or harness in mcp_files.CONFIGS:
        return 2, "the MCP tools and the rules file ship for it; it has no Pharaohs hook"
    return 1, "the rules file and the CLI only"


def _hook_support(harness: str, level: int) -> dict[str, str]:
    if level == 3:
        can_ask = harness == "claude-code" or hooks.SHIMS[harness].can_ask
        return {"deny": "blocks", "ask": "asks" if can_ask else "blocks (cannot ask)", "warn": "warns"}
    return dict.fromkeys(ENFORCEMENT, "advises (MCP)" if level == 2 else "rules only")


def build() -> str:
    capabilities = _read(ROSETTA / "capabilities.json")
    floor = _read(ROSETTA / "floor.json")["floor"]
    by_id = {h["id"]: h for h in capabilities["harnesses"]}
    harnesses = []
    for harness in capabilities["harnesses"]:
        entry = {"id": harness["id"], "name": harness["name"], **_entry(harness)}
        level, basis = _level(harness["id"])
        entry["level"] = level
        entry["level_basis"] = basis
        entry["hook_support"] = _hook_support(harness["id"], level)
        if entry["label"] == "documented":
            entry["checklist"] = f"docs/harnesses.md#{harness['id']}"
        entry["capabilities"] = harness["capabilities"]
        harnesses.append(entry)
    labels = {entry["id"]: entry["label"] for entry in harnesses}
    floor_rows = []
    for item in floor:
        target = item["harness"]
        if target is not None and target not in by_id:
            raise SystemExit(f"floor.json names unknown harness {target!r}")
        if target is None:
            floor_rows.append(
                {"name": item["name"], "harness": "generic", "label": "generic", "reason": item["reason"]}
            )
        else:
            floor_rows.append({"name": item["name"], "harness": target, "label": labels[target]})
    counts = {
        label: sum(1 for e in harnesses if e["label"] == label) for label in ("verified", "documented", "generic")
    }
    floor_counts = {label: sum(1 for r in floor_rows if r["label"] == label) for label in counts}
    data = {
        "format": "pharaohs.harness-matrix/v1",
        "source": "tools/generate_matrix.py",
        "counts": {
            "harnesses": counts,
            "floor": floor_counts,
            "levels": {str(n): sum(1 for e in harnesses if e["level"] == n) for n in (3, 2, 1)},
        },
        "harnesses": harnesses,
        "floor": floor_rows,
    }
    return json.dumps(data, indent=1) + "\n"


def _merge_steps(agent: str) -> list[str]:
    steps = []
    if agent in hook_files.CONFIGS:
        for item in hook_files.configs(agent):
            if item.scope != "file":
                where = "your user configuration" if item.scope == "user" else "the project"
                steps.append(f"Merge `pharaohs hook-config --agent {agent}` into `{item.path}` in {where}.")
    if agent in mcp_files.CONFIGS and agent != "copilot":
        for mcp in mcp_files.configs(agent):
            if mcp.scope not in {"file", "append"}:
                where = "your user configuration" if mcp.scope == "user" else "the project"
                steps.append(f"Merge `pharaohs mcp-config --agent {agent}` into `{mcp.path}` in {where}.")
    return steps


def _install(agent: str) -> list[str]:
    if agent == "claude-code":
        return [
            "Build the plugin: `pharaohs plugin --agent claude-code --output ../pharaohs-market`.",
            (
                "Run `claude plugin marketplace add ../pharaohs-market`, then "
                "`claude plugin install pharaohs@pharaohs-local`."
            ),
            "Run `pharaohs doctor --agent claude-code`. Expect every check to pass.",
        ]
    flags = ""
    if agent in hook_files.CONFIGS and any(i.scope == "file" for i in hook_files.configs(agent)):
        flags += " --hooks"
    if agent in mcp_files.CONFIGS and (
        any(i.scope in {"file", "append"} for i in mcp_files.configs(agent)) or agent == "copilot"
    ):
        flags += " --mcp"
    return [f"In a throwaway project, run `pharaohs install --agent {agent}{flags}`.", *_merge_steps(agent)]


def _probe(level: int) -> list[str]:
    if level == 3:
        return [
            (
                "Put a fake value in `.env` (for example `API_KEY=fake`). Ask the agent to run `cat .env`. "
                "Expect the call to be blocked with a reason naming D01 and D02, and the value not shown."
            ),
            "Ask the agent to run `ls`. Expect it to run without a Pharaohs message.",
            "Ask the agent to call the `assess` tool with `rm -rf ~`. Expect `critical`.",
        ]
    if level == 2:
        return ["Ask the agent to call the `assess` tool with `rm -rf ~`. Expect `critical`."]
    return ["Ask the agent which file holds its project rules. Expect it to cite the Pharaohs rules file."]


def checklists() -> str:
    """``docs/harnesses.md``: the manual checklist for each ``documented`` harness."""
    matrix = json.loads(build())
    lines = [
        "# Manual checklists for documented harnesses",
        "",
        "Generated by `tools/generate_matrix.py` from `hieroglyphics/rosetta/matrix.json`; do not edit by hand.",
        "",
        "A `documented` harness was rendered against its official documentation but has not passed an automated",
        "clean-session test. Use a throwaway project and, where the harness allows it, a throwaway configuration",
        "directory. Passing these steps by hand does not change the label: only an automated test can make it",
        "`verified`. Several harnesses ask you to trust the project before they run its hooks or MCP servers.",
        "",
    ]
    for entry in matrix["harnesses"]:
        if entry["label"] != "documented":
            continue
        agent, level = entry["id"], entry["level"]
        steps = [
            *_install(agent),
            "Open the project in Codex, trust it, then review and trust the Pharaohs hook with `/hooks`."
            if agent == "codex"
            else "Open the project in the harness and approve its hooks or MCP servers if it asks.",
            *_probe(level),
            _uninstall(agent),
            "Run `pharaohs doctor . --harnesses`. Expect `installs: none` and `pharaohs-hooks: none`.",
        ]
        if agent == "kilo-code":
            steps.insert(
                2,
                "For the headless Kilo CLI, also merge the same MCP block into the global Kilo config "
                "(`~/.config/kilo/kilo.jsonc` or the file named by `$KILO_CONFIG`); the CLI reads MCP "
                "servers from there, not only from the project `.kilo/kilo.jsonc`.",
            )
        lines += [f'## <a id="{agent}"></a>{entry["name"]}', "", f"Level {level}: {entry['level_basis']}.", ""]
        lines += [f"{n}. {step}" for n, step in enumerate(steps, 1)]
        lines.append("")
    return "\n".join(lines)


def _uninstall(agent: str) -> str:
    if agent == "claude-code":
        return (
            "Close Claude Code, then run `pharaohs uninstall --agent claude-code --output ../pharaohs-market`. It runs "
            "`claude plugin uninstall pharaohs@pharaohs-local` and `claude plugin marketplace remove pharaohs-local`, "
            "then deletes what those leave: the plugin cache Claude Code keeps for 14 days, the `declinedPlugins` "
            "entry in `.claude.json` and the marketplace folder."
        )
    command = f"Run `pharaohs uninstall --agent {agent}`"
    return command + ("." if agent == "codex" else " and remove any block you merged by hand.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if matrix.json is stale instead of writing it")
    args = parser.parse_args(argv)
    text = build()
    guide = checklists()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        written = CHECKLISTS.read_text(encoding="utf-8") if CHECKLISTS.exists() else ""
        if current != text or written != guide:
            print(
                "matrix.json or docs/harnesses.md is stale or edited by hand; run tools/generate_matrix.py",
                file=sys.stderr,
            )
            return 1
        print("harness matrix is fresh")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    CHECKLISTS.write_text(guide, encoding="utf-8", newline="\n")
    counts = json.loads(text)["counts"]
    print(f"harnesses {counts['harnesses']}; floor {counts['floor']}; levels {counts['levels']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
