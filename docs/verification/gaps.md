# Gaps (Kiro)

## G1: No headless Kiro CLI on the test machine

**What it means:** The model sessions (S5–S7, S9) cannot be automated from this
builder session. The `kiro-cli` binary (which provides non-interactive chat) is
not installed on this Windows machine; only the Kiro IDE (v1.7.61) is present.

**What is proven:**
- The hook fires correctly on canonical payloads (S4, tested without a model)
- The fake launcher proves the hook blocks dangerous commands (S5–S7 fake)
- The install/uninstall is an exact inverse (S10, proven)
- The MCP server responds to `assess` calls (S9 fake)

**What remains:**
- Real Kiro sessions firing the hook during an actual model interaction
- Real negative control (Kiro without hook deletes the sentinel)

**How to close:** See `docs/verification/kiro-handoff.md` for the one-command
owner-run script.

## G2: Sub-agent PreToolUse coverage unknown

**What it means:** Whether `PreToolUse` hooks fire for tool calls made by
sub-agents (invoked via `invoke_sub_agent`) was not tested. No headless CLI
is available to run automated sub-agent sessions.

**What is documented:** The Kiro docs show `SubagentStop` as a separate trigger,
suggesting sub-agent tool calls may not fire `PreToolUse` in the parent session.
This is documented as a limit in the row text.

**How to close:** When `kiro-cli` is available, add a sub-agent test to the
guided session script (S8-limit-probes).

## G3: Agent switching coverage unknown

**What it means:** Whether switching to a different custom agent in Kiro removes
the enforcement of `.kiro/hooks/pharaohs.json` hooks was not tested.

**What is documented:** In the v1 format, hooks in `.kiro/hooks/` are
workspace-level and apply to all agents (not embedded in a specific agent's
config). This is documented as a limit in the row text.

**How to close:** When `kiro-cli` is available, add an agent-switching test.
