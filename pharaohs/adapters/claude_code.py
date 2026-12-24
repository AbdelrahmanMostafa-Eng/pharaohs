"""The Claude Code plugin: the risk hook, the read-only MCP tools, a slash command and the canon skills.

``build(root, output)`` writes a local marketplace: ``output/.claude-plugin/marketplace.json`` and the plugin in
``output/pharaohs/``. The plugin carries its own copy of the ``pharaohs`` package under ``lib/``, so the hook and
the MCP server need only a Python 3.11+ interpreter, not an installed Pharaohs. Install it with::

    claude plugin marketplace add OUTPUT
    claude plugin install pharaohs@pharaohs-local

Claude Code's files are never edited: the hook is registered by the plugin, not written into ``settings.json``.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PurePosixPath

from .. import __version__
from .._resources import resource, walk
from . import AdapterError, RenderedFile, canon_skills

PLUGIN = "pharaohs"
MARKETPLACE = "pharaohs-local"
# The tools the hook judges (see pharaohs.hooks.subject); any other tool call is never sent to it.
MATCHER = "Bash|Read|Write|Edit|MultiEdit|NotebookEdit|Grep|Glob|WebFetch"
PYTHON = "python3"

_LAUNCHER = '''"""Run {target} from the copy of Pharaohs bundled with this plugin."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

{body}
'''
HOOK_SCRIPT = _LAUNCHER.format(
    target="the Pharaohs tool-call hook",
    body="from pharaohs.hooks import main  # noqa: E402\n\nraise SystemExit(main())",
)
MCP_SCRIPT = _LAUNCHER.format(
    target="the Pharaohs MCP server (read-only tools; ledgers are read inside the working directory)",
    body=(
        "from pharaohs.mcp import serve  # noqa: E402\n\n"
        'raise SystemExit(serve(Path.cwd(), skills=Path(__file__).resolve().parent.parent / "skills"))'
    ),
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

The hook and the MCP server run `python3` (3.11 or newer) and need nothing else: the plugin bundles its own copy of
Pharaohs under `lib/`. They work offline and write no files.

## Profiles

Set `PHARAOHS_HOOK_PROFILE` to `minimal`, `standard` (the default) or `strict`. `standard` denies critical risk and
asks about high risk. `strict` also denies high risk and asks about medium risk. `minimal` asks about critical risk and
only warns about high risk. Set `PHARAOHS_HOOK_DISABLE=pre-tool-use` to turn the hook off. The hook catches common
destructive commands but not all of them, so it adds to your own review and Claude Code's permission rules rather than
replacing them.

## Remove

```
claude plugin uninstall pharaohs@pharaohs-local
claude plugin marketplace remove pharaohs-local
```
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


def render_plugin(root: Path) -> list[RenderedFile]:
    """Every file of the plugin, with paths relative to the plugin directory."""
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
    hook = f'{PYTHON} "${{CLAUDE_PLUGIN_ROOT}}/scripts/pharaohs_hook.py" claude-code pre-tool-use'
    hooks = {
        "description": "Pharaohs: assess each tool call and allow, warn, ask or deny by profile",
        "hooks": {"PreToolUse": [{"matcher": MATCHER, "hooks": [{"type": "command", "command": hook, "timeout": 10}]}]},
    }
    mcp = {"mcpServers": {PLUGIN: {"command": PYTHON, "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/pharaohs_mcp.py"]}}}
    files = [
        RenderedFile(".claude-plugin/plugin.json", _json(manifest)),
        RenderedFile("README.md", README.encode("utf-8")),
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


def render_marketplace(root: Path) -> list[RenderedFile]:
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
    return files + [RenderedFile(f"{PLUGIN}/{item.path}", item.content) for item in render_plugin(root)]


def build(root: Path, output: Path) -> list[str]:
    """Write the marketplace into ``output``, which must be missing or empty. Returns the paths written."""
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise AdapterError(f"{output} must be a missing or empty directory")
    written: list[str] = []
    for item in render_marketplace(root):
        target = output / PurePosixPath(item.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(item.content)
        written.append(item.path)
    return written
