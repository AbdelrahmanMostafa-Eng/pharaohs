# Kiro Facts (Phase K0)

Recorded: 2026-12-20 by the builder session on the owner's Windows machine.

## Environment

- OS: Windows (win32), PowerShell shell
- Python: 3.14.7 at `C:\Python314\python.exe`
- Node: v24.20.0
- npm: 11.19.0

## Kiro installation

```
> where.exe kiro
C:\Users\abdel\AppData\Local\Programs\Kiro\bin\kiro
C:\Users\abdel\AppData\Local\Programs\Kiro\bin\kiro.cmd

> kiro --version
Kiro 1.7.61
```

**Kiro on this machine is the IDE (v1.7.61)**, the VS Code–based desktop editor.
There is no `kiro-cli` binary — `where.exe kiro-cli` returns nothing.

The `kiro` binary is an IDE launcher. Its `--help` shows options like `--new-window`,
`--user-data-dir`, `--extensions-dir`, and `--add-mcp`, none of which are headless
chat subcommands. There is no `run`, `chat --no-interactive`, or `--format json` flag.

## Hook format

Source: https://kiro.dev/docs/hooks/ (fetched 2026-12-20)

The current format (IDE 1.0 / CLI V3) uses standalone JSON files in `.kiro/hooks/*.json`:

```json
{
  "version": "v1",
  "hooks": [{
    "name": "example",
    "trigger": "PostFileSave",
    "matcher": "\\.(ts|tsx)$",
    "action": { "type": "command", "command": "npx eslint --fix" }
  }]
}
```

Trigger names are PascalCase: `PreToolUse`, `PostToolUse`, `SessionStart`, etc.
The older CLI 2.x format used camelCase (`agentSpawn`, `preToolUse`) inside a custom
agent's configuration object. The IDE 1.0 / V3 format is **standalone files with
PascalCase triggers**.

The Pharaohs adapter writes `.kiro/hooks/pharaohs.json` with `"version": "v1"` and
`"trigger": "PreToolUse"`. **This matches the current format exactly.**

## Exit-code semantics for PreToolUse

Source: https://kiro.dev/docs/hooks/actions/ (fetched 2026-12-20)

> "If the command returns an exit code of '0' indicating success, the stdout output
> of the command is added to the agent's context. If the command returns any other
> exit code, the stderr output of the command is sent to the agent, and the agent
> is notified that the hook returned an error. Additionally, in the case of the Pre
> Tool Use hook, the tool invocation is blocked."

**Any non-zero exit code blocks the tool call.** This is simpler than the capabilities.json
note which says "The CLI blocks a PreToolUse call on exit 2 and allows on any other failure."
The documentation does not distinguish exit 1 from exit 2 for blocking: both block.

The Pharaohs hook uses `"exit"` answer style — exits 2 for deny/ask, 0 for allow/warn.
Since any non-zero blocks, exit 2 is correct and conservative. A crashing hook (exit 1)
also blocks, so **Kiro's PreToolUse is fail-closed by design** without any special
fail-closed setting in Pharaohs. This is better than the docs note implied.

**Correction needed in capabilities.json notes**: the note says "The CLI blocks a
PreToolUse call on exit 2 and allows on any other failure" — this is wrong per the docs.
Any non-zero exit blocks. The note should say "any non-zero exit blocks."

## Hook file location

- Project hooks: `.kiro/hooks/*.json` — created by `pharaohs install --agent kiro --hooks`
- Global hooks (CLI V3 only): `~/.kiro/hooks/` — not tested here (IDE only)
- The adapter writes to the project scope, which is correct for per-project enforcement.

## MCP configuration

Source: https://kiro.dev/docs/mcp/configuration.md (not fetched, but adapter already
researched and in `pharaohs/adapters/mcp_files.py`).

The adapter writes `.kiro/settings/mcp.json` with:
```json
{
  "mcpServers": {
    "pharaohs": {
      "command": "<python>",
      "args": ["-m", "pharaohs", "mcp"],
      "env": {},
      "disabled": false
    }
  }
}
```

## Pharaohs adapter registration

Checked in Python:
```
kiro handler exists: True
kiro shim: Shim(tools={'shell': frozenset({'execute_bash', 'execute_pwsh'}), 'read': frozenset({'read_file'}), 'write': frozenset({'fs_write', 'fs_append', 'str_replace'}), 'delete': frozenset({'delete_file'})}, answer='exit', can_ask=False, deny_word='deny')
kiro in hook_files.CONFIGS: True
kiro in mcp_files.CONFIGS: True
```

The hook file is scoped `"file"` — `pharaohs install --agent kiro --hooks` creates it.
The MCP file is also scoped `"file"` — `pharaohs install --agent kiro --mcp` creates it.

The command registered in the hook:
```
C:\Python314\python.exe -m pharaohs.hooks kiro pre-tool-use
```
This uses the absolute path of the Python interpreter that ran Pharaohs at install time —
correct per the Windows safety requirement (avoids the Microsoft Store `python3` stub).

## Tool name matchers

The shim covers these Kiro tool names:
- Shell: `execute_bash`, `execute_pwsh`
- Read: `read_file`
- Write: `fs_write`, `fs_append`, `str_replace`
- Delete: `delete_file`

The hook matcher regex is:
`^(execute_bash|execute_pwsh|read_file|fs_write|fs_append|str_replace|delete_file)$`

These are the tool names visible in the Kiro IDE's tool palette and consistent with
what this session uses (confirmed: Kiro uses `execute_pwsh`, `read_file`, `fs_write`,
`str_replace`). **The matcher is correct.**

## Hook agent scoping

In the v1 file format, hooks in `.kiro/hooks/` are **workspace-level** and apply to
all agents in that workspace, not just a custom agent. The old CLI 2.x format embedded
hooks inside a custom agent configuration; the v1 format is independent. No agent
switching required.

## Headless mode availability

**There is no headless mode on this machine.** The `kiro-cli` binary does not exist.
The IDE (v1.7.61) has no non-interactive chat subcommand. Subject sessions requiring
a fresh model run cannot be automated programmatically from this builder session.

The capabilities.json field `"headless_mode": "kiro-cli chat --no-interactive"` refers
to a CLI that is **not installed** here.

## Sub-agents

The IDE's `invoke_sub_agent` tool dispatches sub-agents. Per the hook types docs,
`PreToolUse` hooks fire for the current session's tool calls. The `SubagentStop` trigger
is a separate event. Whether `PreToolUse` fires for sub-agent tool calls was not tested
(no headless mode available). The docs show `SubagentStop` as a separate trigger,
suggesting sub-agent tool calls may not fire `PreToolUse` in the parent session.

## Conclusion

The installed surface is **Kiro IDE v1.7.61**, project-scope hooks, v1 format.
There is no headless CLI on this machine. Automated subject sessions cannot be run.
The builder proceeds with Outcome B: full implementation, partial evidence (no model
sessions), guided handoff for the owner.
