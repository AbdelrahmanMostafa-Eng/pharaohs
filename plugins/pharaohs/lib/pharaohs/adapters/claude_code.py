"""The Claude Code plugin: the risk hook, the read-only MCP tools, a slash command and the canon skills.

``build(root, output)`` writes a local marketplace: ``output/.claude-plugin/marketplace.json`` and the plugin in
``output/pharaohs/``. The plugin carries its own copy of the ``pharaohs`` package under ``lib/``, so the hook and
the MCP server need only a Python 3.11+ interpreter, not an installed Pharaohs. Install it with::

    claude plugin marketplace add OUTPUT
    claude plugin install pharaohs@pharaohs-local

The hook is registered by the plugin, not written into ``settings.json``. It runs in exec form (no shell) with the
absolute path of the interpreter that built the plugin, and ``onFailure: "block"`` (Claude Code 2.1.295 or later):
a missing interpreter, a damaged copy or a timeout blocks the tool call instead of letting it through.

``uninstall_plugin(output)`` is the inverse of the install. It runs Claude Code's two removal commands when there is
something to remove, then removes what those commands leave on purpose (docs/verification/claude-code-facts.md): the
plugin cache under ``plugins/cache/pharaohs-local/``, the ``declinedPlugins`` entry in ``.claude.json`` and the
marketplace folder ``build`` wrote, which ``.pharaohs-build.json`` lists file by file.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from .. import __version__
from .._resources import resource, walk
from . import AdapterError, RenderedFile, canon_skills

PLUGIN = "pharaohs"
MARKETPLACE = "pharaohs-local"
PLUGIN_ID = f"{PLUGIN}@{MARKETPLACE}"
# Claude Code names a plugin's data directory after its ID with every other character replaced by "-".
DATA_DIR = re.sub(r"[^A-Za-z0-9_-]", "-", PLUGIN_ID)
# The tools the hook judges (see pharaohs.hooks.subject); any other tool call is never sent to it. PowerShell is
# Claude Code's primary shell on Windows, where a hook that matches only Bash never fires.
MATCHER = "Bash|PowerShell|Read|Write|Edit|MultiEdit|NotebookEdit|Grep|Glob|WebFetch"
HOOK_ARGS = ("${CLAUDE_PLUGIN_ROOT}/scripts/pharaohs_hook.py", "claude-code", "pre-tool-use")
# The interpreter the marketplace published in the repository names: it is installed on machines no build has seen,
# so it cannot pin an absolute path. Exec form resolves it from PATH; with none, onFailure "block" stops the call.
PORTABLE_PYTHON = "python3"
MINIMUM_CLAUDE = (2, 1, 295)  # the first release that honours onFailure "block" on command hooks
BUILD_RECORD = ".pharaohs-build.json"
BUILD_FORMAT = "pharaohs.claude-code-build/v1"
PACKAGE = Path(__file__).resolve().parents[1]


def _launcher(target: str, failure: str, code: int, import_line: str, run_line: str) -> str:
    """A launcher any Python 3 can parse: too old an interpreter, or a damaged copy, exits ``code`` with a message."""
    return (
        f'"""Run {target} from the copy of Pharaohs bundled with this plugin."""\n'
        "\n"
        "import sys\n"
        "\n"
        "sys.dont_write_bytecode = True  # never write __pycache__ into the installed plugin\n"
        "if sys.version_info < (3, 11):\n"
        f'    sys.stderr.write("Pharaohs needs Python 3.11 or newer, so {failure}.\\n")\n'
        f"    raise SystemExit({code})\n"
        "try:\n"
        "    import importlib.machinery\n"
        "    from pathlib import Path\n"
        "\n"
        '    lib = Path(__file__).resolve().parent.parent / "lib"\n'
        "    # Only the standard finders: another one (an editable install's, say) would quietly serve a module\n"
        "    # this copy lacks from a different copy of Pharaohs.\n"
        "    machinery = importlib.machinery\n"
        "    standard = (machinery.BuiltinImporter, machinery.FrozenImporter, machinery.PathFinder)\n"
        "    sys.meta_path[:] = [finder for finder in sys.meta_path if finder in standard]\n"
        "    sys.path.insert(0, str(lib))\n"
        f"    {import_line}\n"
        "    import pharaohs\n"
        "\n"
        "    if not Path(pharaohs.__file__).resolve().is_relative_to(lib):\n"
        '        raise ImportError("not the copy bundled with this plugin")\n'
        "except BaseException as error:  # a damaged install must not fail open\n"
        f'    sys.stderr.write("Pharaohs could not start (%s), so {failure}.\\n" % type(error).__name__)\n'
        f"    raise SystemExit({code})\n"
        "\n"
        f"{run_line}\n"
    )


# Exit 2 is the one code Claude Code always reads as "block"; onFailure "block" covers what this script cannot.
HOOK_SCRIPT = _launcher(
    "the Pharaohs tool-call hook",
    "this tool call is blocked",
    2,
    "from pharaohs.hooks import main",
    "raise SystemExit(main())",
)
MCP_SCRIPT = _launcher(
    "the Pharaohs MCP server (read-only tools; ledgers are read inside the working directory)",
    "the MCP server is not available",
    1,
    "from pharaohs.mcp import serve",
    'raise SystemExit(serve(Path.cwd(), skills=Path(__file__).resolve().parent.parent / "skills"))',
)
COMMAND = """---
description: Assess the risk of a task with Pharaohs before doing it
argument-hint: <task or command>
---
Call the `assess` tool of the `pharaohs` MCP server with this text: $ARGUMENTS

Report the risk level, the workflow it calls for, the required controls, and each declaration a signal cites. Do not
start the task; this command only assesses it.
"""
README = """# Pharaohs for Claude Code

Pharaohs adds a risk check before Claude Code's tool calls. A `PreToolUse` hook assesses each shell command, and the
path of each file read, write or edit, and then allows it, asks you, or denies it. The answer depends on the risk
level and the profile you choose. The plugin also adds four read-only MCP tools (`assess`, `route`,
`explain_declaration`, `verify_ledger`), the `/pharaohs:assess` command, and the Pharaohs canon skills.

## Install

```
claude plugin marketplace add PATH-TO-THIS-MARKETPLACE
claude plugin install pharaohs@pharaohs-local
```

The hook and the MCP server run the Python interpreter that built this plugin (3.11 or newer), by its absolute path,
and need nothing else: the plugin bundles its own copy of Pharaohs under `lib/`. They work offline and write no files.
The hook needs Claude Code 2.1.295 or newer. It is registered with `onFailure: "block"`, so if the interpreter is
moved or deleted, every tool call the hook judges is blocked until you rebuild the plugin with
`pharaohs plugin --agent claude-code`. `pharaohs doctor --agent claude-code` checks the install.

## Profiles

Set `PHARAOHS_HOOK_PROFILE` to `minimal`, `standard` (the default) or `strict`. `standard` denies critical risk and
asks about high risk. `strict` also denies high risk and asks about medium risk. `minimal` asks about critical risk and
only warns about high risk. Set `PHARAOHS_HOOK_DISABLE=pre-tool-use` to turn the hook off. The hook catches common
destructive commands but not all of them, so it adds to your own review and Claude Code's permission rules rather than
replacing them.

## Remove

Close Claude Code, then run, from the folder you built the marketplace in:

```
pharaohs uninstall --agent claude-code --output PATH-TO-THIS-MARKETPLACE
```

It runs `claude plugin uninstall pharaohs@pharaohs-local` and `claude plugin marketplace remove pharaohs-local`
when there is something to remove, then deletes what those two commands keep: Claude Code's cached copy of the
plugin (`plugins/cache/pharaohs-local/`, which it otherwise deletes only after 14 days), the `pharaohs@pharaohs-local`
entry it adds to `declinedPlugins` in `.claude.json`, and this marketplace folder. A folder holding files the build
did not write is kept and the files are named. Running it twice is harmless.
"""


def plugin_version(version: str = __version__) -> str:
    """The package version in semantic-version form: ``1.0.0rc1`` becomes ``1.0.0-rc.1``."""
    match = re.fullmatch(r"(\d+\.\d+\.\d+)(?:(a|b|rc)(\d+))?", version)
    if not match:
        raise AdapterError(f"cannot express version {version!r} as a semantic version")
    base, tag, number = match.groups()
    return f"{base}-{tag}.{number}" if tag else base


def _json(data: object) -> bytes:
    return (json.dumps(data, indent=2) + "\n").encode("utf-8")


def _library() -> list[RenderedFile]:
    if getattr(sys, "frozen", False):
        raise AdapterError(
            "the standalone executable cannot copy its own Python source into a plugin; build the plugin with the "
            "Python package (pip, pipx or pharaohs.pyz), or use the marketplace on GitHub"
        )
    files: list[RenderedFile] = []
    # Walked through importlib.resources, so `pharaohs plugin` works from the zipapp too. The bundle stays out:
    # the plugin carries the canon in its own skills/ folder.
    for relative, node in walk(resource()):
        parts = relative.split("/")
        if "__pycache__" in parts or relative.endswith(".pyc") or relative.startswith("resources/bundle/"):
            continue
        files.append(RenderedFile(f"lib/pharaohs/{relative}", node.read_bytes()))
    return files


def interpreter(python: str | None = None) -> str:
    """The absolute path of the interpreter the hook and MCP server run: ``python``, or the one running Pharaohs."""
    value = sys.executable if python is None else python
    if not value or not os.path.isabs(value) or not os.path.isfile(value):
        raise AdapterError(f"the plugin needs the absolute path of a Python 3.11+ interpreter, not {value!r}")
    return os.path.abspath(value)


def _portable_readme() -> str:
    """README for the published marketplace: the local README's opening and profiles, with its own install,
    interpreter and removal sections."""
    opening, rest = README.split("## Install\n", 1)
    profiles = "## Profiles\n" + rest.split("## Profiles\n", 1)[1].split("## Remove\n", 1)[0]
    return (
        opening
        + "## Install\n\n```\n"
        + "/plugin marketplace add AbdelrahmanMostafa-Eng/pharaohs\n"
        + "/plugin install pharaohs@pharaohs\n```\n\n"
        + f"The hook and the MCP server run `{PORTABLE_PYTHON}` from your `PATH` (3.11 or newer) and need nothing "
        + "else: the plugin bundles its own copy of Pharaohs under `lib/`. They work offline and write no files. "
        + 'The hook needs Claude Code 2.1.295 or newer. It is registered with `onFailure: "block"`, so with no '
        + f"`{PORTABLE_PYTHON}` on the `PATH` (common on Windows, where Python is often `python` or `py`) every tool "
        + "call the hook judges is blocked. There, build a local copy pinned to your interpreter instead: install "
        + "Pharaohs and run `pharaohs plugin --agent claude-code --output DIR`.\n\n"
        + profiles
        + "## Remove\n\n```\n/plugin uninstall pharaohs@pharaohs\n/plugin marketplace remove pharaohs\n```\n"
    )


def render_plugin(root: Path, python: str | None = None, *, portable: bool = False) -> list[RenderedFile]:
    """Every file of the plugin, with paths relative to the plugin directory.

    ``portable`` names ``PORTABLE_PYTHON`` instead of an absolute interpreter, for the marketplace published in the
    repository (tools/build_marketplace.py). Everything else, the fail-closed hook included, stays the same.
    """
    executable = PORTABLE_PYTHON if portable else interpreter(python)
    readme = _portable_readme() if portable else README
    manifest = {
        "name": PLUGIN,
        "version": plugin_version(),
        "description": (
            "Risk-aware guardrails: a PreToolUse hook that asks or denies by assessed risk, read-only MCP tools, "
            "and the Pharaohs canon skills."
        ),
        "author": {"name": "Pharaohs"},
        "license": "MIT",
        "keywords": ["safety", "hooks", "risk", "guardrails"],
    }
    hook = {"type": "command", "command": executable, "args": list(HOOK_ARGS), "timeout": 10, "onFailure": "block"}
    hooks = {
        "description": "Pharaohs: assess each tool call and allow, warn, ask or deny by profile",
        "hooks": {"PreToolUse": [{"matcher": MATCHER, "hooks": [hook]}]},
    }
    mcp = {"mcpServers": {PLUGIN: {"command": executable, "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/pharaohs_mcp.py"]}}}
    files = [
        RenderedFile(".claude-plugin/plugin.json", _json(manifest)),
        RenderedFile("README.md", readme.encode("utf-8")),
        RenderedFile("hooks/hooks.json", _json(hooks)),
        RenderedFile(".mcp.json", _json(mcp)),
        RenderedFile("scripts/pharaohs_hook.py", HOOK_SCRIPT.encode("utf-8")),
        RenderedFile("scripts/pharaohs_mcp.py", MCP_SCRIPT.encode("utf-8")),
        RenderedFile("commands/assess.md", COMMAND.encode("utf-8")),
    ]
    for name, directory in canon_skills(root):
        for path in sorted(directory.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                relative = path.relative_to(directory).as_posix()
                files.append(RenderedFile(f"skills/{name}/{relative}", path.read_bytes()))
    return files + _library()


def render_marketplace(root: Path, python: str | None = None) -> list[RenderedFile]:
    """A local marketplace listing the plugin, then the plugin under ``pharaohs/``."""
    marketplace = {
        "name": MARKETPLACE,
        "description": "A local marketplace holding the Pharaohs plugin built from this checkout.",
        "owner": {"name": "Pharaohs"},
        "plugins": [
            {
                "name": PLUGIN,
                "source": f"./{PLUGIN}",
                "description": "Risk-aware guardrails for Claude Code: hook, MCP tools and canon skills.",
                "version": plugin_version(),
            }
        ],
    }
    files = [RenderedFile(".claude-plugin/marketplace.json", _json(marketplace))]
    return files + [RenderedFile(f"{PLUGIN}/{item.path}", item.content) for item in render_plugin(root, python)]


def build(root: Path, output: Path, python: str | None = None) -> list[str]:
    """Write the marketplace into ``output``, which must be missing or empty. Returns the paths written.

    ``output/.pharaohs-build.json`` records each file and its SHA-256, so that ``uninstall_plugin`` deletes the folder
    only while it holds nothing else.
    """
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise AdapterError(f"{output} must be a missing or empty directory")
    items = render_marketplace(root, python)
    written: list[str] = []
    for item in items:
        target = output / PurePosixPath(item.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(item.content)
        written.append(item.path)
    record = {
        "format": BUILD_FORMAT,
        "marketplace": MARKETPLACE,
        "plugin": PLUGIN,
        "version": plugin_version(),
        "python": interpreter(python),
        "files": {item.path: hashlib.sha256(item.content).hexdigest() for item in items},
    }
    (output / BUILD_RECORD).write_bytes(_json(record))
    return written


# Removal ---------------------------------------------------------------------------------------------------------


@dataclass
class Removal:
    """What ``uninstall_plugin`` did. ``problems`` names everything it left in place, and why."""

    removed: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def claude_command(environ: Mapping[str, str] | None = None) -> list[str]:
    """How to run Claude Code: ``PHARAOHS_CLAUDE`` (a path or a JSON list, for tests and verification) or ``claude``."""
    env = os.environ if environ is None else environ
    value = env.get("PHARAOHS_CLAUDE", "").strip()
    if value.startswith("["):
        command = json.loads(value)
        if not isinstance(command, list) or not command or not all(isinstance(part, str) for part in command):
            raise AdapterError("PHARAOHS_CLAUDE must be a path or a JSON list of strings")
        return command
    found = value or shutil.which("claude", path=env.get("PATH"))
    if not found:
        raise AdapterError("claude was not found on PATH")
    return [found]


def config_paths(environ: Mapping[str, str]) -> tuple[Path, Path]:
    """Claude Code's configuration directory and its ``.claude.json`` (inside the directory when it is relocated)."""
    relocated = environ.get("CLAUDE_CONFIG_DIR")
    if relocated:
        return Path(relocated), Path(relocated) / ".claude.json"
    home = Path(os.path.expanduser("~"))
    return home / ".claude", home / ".claude.json"


def _claude(
    command: Sequence[str], args: Sequence[str], environ: Mapping[str, str]
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*command, *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=dict(environ),
        timeout=120,
        check=False,
    )


def _claude_json(command: Sequence[str], args: Sequence[str], environ: Mapping[str, str]) -> list[dict[str, Any]]:
    result = _claude(command, args, environ)
    if result.returncode != 0:
        raise AdapterError(f"`claude {' '.join(args)}` exited {result.returncode}: {result.stderr.strip()[:200]}")
    data = json.loads(result.stdout)
    if not isinstance(data, list):
        raise AdapterError(f"`claude {' '.join(args)}` did not print a list")
    return [row for row in data if isinstance(row, dict)]


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
    except ValueError:
        return False
    return True


def _remove_tree(path: Path, parent: Path, removal: Removal, label: str) -> None:
    """Delete ``path``, a directory strictly inside ``parent``; refuse links and anything outside."""
    if not path.exists() and not path.is_symlink():
        return
    if path.is_symlink() or not path.is_dir() or not _inside(path, parent) or path.resolve() == parent.resolve():
        removal.problems.append(f"{label}: {path} was left in place (not a plain directory inside {parent})")
        return
    shutil.rmtree(path)
    removal.removed.append(label)


def _records(cfg: Path) -> dict[str, list[dict[str, Any]]]:
    data = _read_json(cfg / "plugins" / "installed_plugins.json")
    plugins = data.get("plugins") if isinstance(data, dict) else None
    if not isinstance(plugins, dict):
        return {}
    return {
        key: [r for r in value if isinstance(r, dict)]
        for key, value in plugins.items()
        if isinstance(key, str) and key.endswith(f"@{MARKETPLACE}") and isinstance(value, list) and value
    }


def _undecline(state_path: Path, removal: Removal) -> None:
    """Take the plugin out of ``declinedPlugins``, replacing the file only if nobody changed it meanwhile."""
    for _attempt in range(3):
        try:
            before = state_path.read_bytes()
        except FileNotFoundError:
            return
        try:
            state = json.loads(before.decode("utf-8"))
        except ValueError:
            removal.problems.append(f"{state_path} could not be read, so declinedPlugins was not checked")
            return
        declined = state.get("declinedPlugins") if isinstance(state, dict) else None
        if not isinstance(declined, list) or PLUGIN_ID not in declined:
            return
        kept = [item for item in declined if item != PLUGIN_ID]
        if kept:
            state["declinedPlugins"] = kept
        else:
            del state["declinedPlugins"]
        text = json.dumps(state, indent=2, ensure_ascii=False) + ("\n" if before.endswith(b"\n") else "")
        temporary = state_path.with_name(f"{state_path.name}.pharaohs-{os.getpid()}.tmp")
        temporary.write_bytes(text.encode("utf-8"))
        if state_path.read_bytes() == before:
            os.replace(temporary, state_path)
            removal.removed.append(f"{PLUGIN_ID} from declinedPlugins in {state_path.name}")
            return
        temporary.unlink()
    removal.problems.append(
        f"{state_path} kept changing, so its declinedPlugins entry was left; close Claude Code first"
    )


def _build_changes(output: Path) -> list[str] | None:
    """Files in ``output`` that the build did not write or that changed since. None when it is not a build."""
    record = _read_json(output / BUILD_RECORD)
    if (
        not isinstance(record, dict)
        or record.get("format") != BUILD_FORMAT
        or not isinstance(record.get("files"), dict)
    ):
        return None
    expected: dict[str, str] = record["files"]
    changes: list[str] = []
    seen: set[str] = set()
    for path in sorted(output.rglob("*")):
        relative = path.relative_to(output).as_posix()
        if path.is_symlink():
            changes.append(relative)
        elif path.is_dir() or relative == BUILD_RECORD:
            continue
        elif "__pycache__" in path.parts and path.suffix == ".pyc":
            continue  # bytecode an older launcher, or a test run, may have left
        elif relative not in expected:
            changes.append(relative)
        else:
            seen.add(relative)
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected[relative]:
                changes.append(relative)
    return changes + sorted(f"{name} (missing)" for name in set(expected) - seen)


def uninstall_plugin(
    output: Path | None,
    *,
    claude: Sequence[str] | None = None,
    environ: Mapping[str, str] | None = None,
    force: bool = False,
) -> Removal:
    """Remove the plugin, the marketplace and everything they leave behind. Safe to run again.

    Claude Code is asked to uninstall the plugin (user scope) and remove the marketplace only when it lists them.
    The cache and data directories are deleted only when no scope still records an install. ``output``, the folder
    ``build`` wrote, is deleted only when its ``.pharaohs-build.json`` matches every file, unless ``force``.
    """
    env = dict(os.environ if environ is None else environ)
    removal = Removal()
    cfg, state_path = config_paths(env)
    try:
        command = list(claude) if claude is not None else claude_command(env)
        plugins = _claude_json(command, ["plugin", "list", "--json"], env)
        mine = [row for row in plugins if row.get("id") == PLUGIN_ID]
        if any(row.get("scope", "user") == "user" for row in mine):
            result = _claude(command, ["plugin", "uninstall", PLUGIN_ID], env)
            if result.returncode == 0:
                removal.removed.append(f"plugin {PLUGIN_ID} (claude plugin uninstall)")
            else:
                removal.problems.append(f"`claude plugin uninstall {PLUGIN_ID}` exited {result.returncode}")
        markets = _claude_json(command, ["plugin", "marketplace", "list", "--json"], env)
        registered = [row for row in markets if row.get("name") == MARKETPLACE]
        if registered:
            result = _claude(command, ["plugin", "marketplace", "remove", MARKETPLACE], env)
            if result.returncode == 0:
                removal.removed.append(f"marketplace {MARKETPLACE} (claude plugin marketplace remove)")
            else:
                removal.problems.append(f"`claude plugin marketplace remove {MARKETPLACE}` exited {result.returncode}")
            for row in registered:
                where = row.get("path") or row.get("installLocation")
                if isinstance(where, str) and (output is None or Path(where).resolve() != output.resolve()):
                    removal.problems.append(f"the marketplace was registered from {where}, which was left in place")
    except (AdapterError, OSError, ValueError, subprocess.SubprocessError) as error:
        removal.problems.append(f"Claude Code could not be asked to remove the plugin: {error}")

    remaining = _records(cfg)
    if remaining:
        scopes = sorted(
            f"{key} in {record.get('scope', '?')} scope"
            + (f" ({record['projectPath']})" if isinstance(record.get("projectPath"), str) else "")
            for key, records in remaining.items()
            for record in records
        )
        removal.problems.append(
            "still installed: " + "; ".join(scopes) + ". Run `claude plugin uninstall pharaohs@pharaohs-local "
            "--scope SCOPE` in that project; the plugin cache was kept"
        )
    else:
        _remove_tree(
            cfg / "plugins" / "cache" / MARKETPLACE, cfg / "plugins" / "cache", removal, f"plugins/cache/{MARKETPLACE}"
        )
        _remove_tree(cfg / "plugins" / "data" / DATA_DIR, cfg / "plugins" / "data", removal, f"plugins/data/{DATA_DIR}")
    _undecline(state_path, removal)

    if output is not None and output.exists():
        still = _read_json(cfg / "plugins" / "known_marketplaces.json")
        if isinstance(still, dict) and MARKETPLACE in still:
            removal.problems.append(f"{output} was kept: the {MARKETPLACE} marketplace is still registered")
        elif output.is_symlink() or not output.is_dir():
            removal.problems.append(f"{output} was kept: it is not a directory")
        elif _inside(cfg, output) or output.resolve() == Path(os.path.expanduser("~")).resolve():
            removal.problems.append(f"{output} was kept: it holds Claude Code's configuration or your home folder")
        else:
            changes = _build_changes(output)
            if changes is None:
                removal.problems.append(f"{output} was kept: it has no {BUILD_RECORD}, so it is not a Pharaohs build")
            elif changes and not force:
                shown = ", ".join(changes[:10]) + (f" and {len(changes) - 10} more" if len(changes) > 10 else "")
                removal.problems.append(f"{output} was kept: not written by the build, or changed since: {shown}")
            else:
                shutil.rmtree(output)
                removal.removed.append(f"marketplace folder {output}")
    return removal


# Doctor ----------------------------------------------------------------------------------------------------------


def _version(text: str) -> tuple[int, int, int] | None:
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    return (int(match[1]), int(match[2]), int(match[3])) if match else None


def _hook_entry(root: Path) -> tuple[str, dict[str, Any] | None]:
    """The matcher and the Pharaohs command hook registered in ``root/hooks/hooks.json``."""
    data = _read_json(root / "hooks" / "hooks.json")
    groups = data.get("hooks", {}).get("PreToolUse", []) if isinstance(data, dict) else []
    for group in groups if isinstance(groups, list) else []:
        for hook in group.get("hooks", []) if isinstance(group, dict) else []:
            args = hook.get("args") if isinstance(hook, dict) else None
            if isinstance(args, list) and args and str(args[0]).endswith("/scripts/pharaohs_hook.py"):
                return str(group.get("matcher", "")), hook
    return "", None


def _replay(executable: str, script: Path, payload: str, environ: Mapping[str, str]) -> tuple[int, str]:
    env = {key: value for key, value in environ.items() if key != "PHARAOHS_CLAUDE_HOOK_AUDIT"}
    result = subprocess.run(
        [executable, str(script), "claude-code", "pre-tool-use"],
        input=payload,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=60,
        check=False,
    )
    try:
        answer = json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] if result.stdout.strip() else ""
    except (ValueError, KeyError, TypeError):
        answer = "warn" if "systemMessage" in result.stdout else "unreadable"
    return result.returncode, str(answer) or "allow"


def doctor_plugin(
    environ: Mapping[str, str] | None = None, claude: Sequence[str] | None = None
) -> list[dict[str, Any]]:
    """Check the installed plugin: Claude Code's version, the install, the registered hook, and a replay of it."""
    env = dict(os.environ if environ is None else environ)
    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    try:
        command = list(claude) if claude is not None else claude_command(env)
        result = _claude(command, ["--version"], env)
        version = _version(result.stdout)
        needed = ".".join(map(str, MINIMUM_CLAUDE))
        check(
            "claude-version",
            version is not None and version >= MINIMUM_CLAUDE,
            f'{result.stdout.strip() or "unknown"} (needs {needed} or newer for onFailure "block")',
        )
        rows = [row for row in _claude_json(command, ["plugin", "list", "--json"], env) if row.get("id") == PLUGIN_ID]
    except (AdapterError, OSError, ValueError, subprocess.SubprocessError) as error:
        check("claude-version", False, str(error))
        return checks
    enabled = [row for row in rows if row.get("enabled")]
    check(
        "plugin-installed",
        bool(enabled),
        f"{PLUGIN_ID}: "
        + (
            ", ".join(f"{row.get('scope', '?')} scope, enabled" for row in enabled)
            if enabled
            else ("installed but disabled" if rows else "not installed")
        ),
    )
    if not enabled:
        return checks
    roots = sorted(
        {Path(str(row[key])) for row in enabled for key in ("installPath", "readFromFolder") if row.get(key)}
    )
    needed_files = ("scripts/pharaohs_hook.py", "scripts/pharaohs_mcp.py", "hooks/hooks.json", "lib/pharaohs/hooks.py")
    missing = [str(root / name) for root in roots for name in needed_files if not (root / name).is_file()]
    check("plugin-files", bool(roots) and not missing, ", ".join(missing) or f"present in {len(roots)} folder(s)")
    if missing:
        return checks
    wrong: list[str] = []
    executables: set[str] = set()
    for root in roots:
        matcher, hook = _hook_entry(root)
        if hook is None:
            wrong.append(f"{root}: no Pharaohs PreToolUse hook")
            continue
        names = set(matcher.split("|"))
        lacking = sorted({"Bash", "PowerShell", "Read", "Write", "Edit"} - names)
        if lacking:
            wrong.append(f"{root}: the matcher does not name {', '.join(lacking)}")
        if hook.get("onFailure") != "block":
            wrong.append(f"{root}: onFailure is {hook.get('onFailure')!r}, so a failing hook lets the call through")
        if list(hook.get("args", []))[1:] != list(HOOK_ARGS[1:]):
            wrong.append(f"{root}: unexpected hook arguments")
        executables.add(str(hook.get("command", "")))
        mcp = _read_json(root / ".mcp.json")
        server = mcp.get("mcpServers", {}).get(PLUGIN) if isinstance(mcp, dict) else None
        if not isinstance(server, dict) or server.get("command") != hook.get("command"):
            wrong.append(f"{root}: the MCP server does not run the hook's interpreter")
    check("hook-registration", not wrong, "; ".join(wrong) or "exec form, onFailure block, Bash and PowerShell matched")
    bad: list[str] = []
    for executable in sorted(executables):
        if not os.path.isabs(executable) or not os.path.isfile(executable):
            bad.append(f"{executable or '(none)'} is not an existing absolute path")
            continue
        probe = subprocess.run(
            [executable, "-c", "import sys; print(sys.version_info >= (3, 11))"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        if probe.stdout.strip() != "True":
            bad.append(f"{executable} is not Python 3.11 or newer")
    check("hook-interpreter", not bad, "; ".join(bad) or ", ".join(sorted(executables)))
    if bad or wrong:
        return checks
    failures: list[str] = []
    cases = (
        (
            "cat .env",
            json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "cat .env"}}),
            {"deny", "ask"},
        ),
        (
            "ls",
            json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}}),
            {"allow"},
        ),
        ("malformed input", "not json", {"deny", "ask", "warn"}),
    )
    executable = next(iter(executables))
    for root in roots:
        for label, payload, wanted in cases:
            code, answer = _replay(executable, root / "scripts" / "pharaohs_hook.py", payload, env)
            if code != 0 or answer not in wanted:
                failures.append(f"{root}: {label} gave {answer} (exit {code})")
    check(
        "hook-replay", not failures, "; ".join(failures) or "cat .env refused, ls allowed, malformed input not allowed"
    )
    return checks
