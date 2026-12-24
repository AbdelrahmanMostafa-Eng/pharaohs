# Pharaohs for Claude Code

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
