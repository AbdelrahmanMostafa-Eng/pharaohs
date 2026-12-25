# Pharaohs for Claude Code

Pharaohs adds a risk check before Claude Code's tool calls. A `PreToolUse` hook assesses each shell command, and the
path of each file read, write or edit, and then allows it, asks you, or denies it. The answer depends on the risk
level and the profile you choose. The plugin also adds four read-only MCP tools (`assess`, `route`,
`explain_declaration`, `verify_ledger`), the `/pharaohs:assess` command, and the Pharaohs canon skills.

## Install

```
/plugin marketplace add AbdelrahmanMostafa-Eng/pharaohs
/plugin install pharaohs@pharaohs
```

The hook and the MCP server run `python3` from your `PATH` (3.11 or newer) and need nothing else: the plugin bundles its own copy of Pharaohs under `lib/`. They work offline and write no files. The hook needs Claude Code 2.1.295 or newer. It is registered with `onFailure: "block"`, so with no `python3` on the `PATH` (common on Windows, where Python is often `python` or `py`) every tool call the hook judges is blocked. There, build a local copy pinned to your interpreter instead: install Pharaohs and run `pharaohs plugin --agent claude-code --output DIR`.

## Profiles

Set `PHARAOHS_HOOK_PROFILE` to `minimal`, `standard` (the default) or `strict`. `standard` denies critical risk and
asks about high risk. `strict` also denies high risk and asks about medium risk. `minimal` asks about critical risk and
only warns about high risk. Set `PHARAOHS_HOOK_DISABLE=pre-tool-use` to turn the hook off. The hook catches common
destructive commands but not all of them, so it adds to your own review and Claude Code's permission rules rather than
replacing them.

## Remove

```
/plugin uninstall pharaohs@pharaohs
/plugin marketplace remove pharaohs
```
