# Verification Decisions (Kiro)

## Surface and version

The installed Kiro is the **IDE v1.7.61** (VS Code–based desktop editor).
No `kiro-cli` binary is installed; `kiro --help` shows only IDE flags.

The capabilities.json entry lists `"headless_mode": "kiro-cli chat --no-interactive"`,
referring to a CLI that does not exist on this machine. That field will be corrected
to `null` and the notes updated.

**What can be automated:** S0–S4 (preflight, snapshot, install, doctor, hook-payload
tests), S8/S10 (uninstall exact-inverse with fake launcher), and all script logic tests.

**What cannot be automated here:** S5–S7, S9 (model sessions, negative control,
MCP proof) — these require a separate Kiro process that can be driven non-interactively.
The guided mode script (`--mode guided`) covers these for the owner.

## Hook format

The v1 standalone-file format (`.kiro/hooks/*.json`, PascalCase triggers) introduced
in IDE 1.0. The Pharaohs adapter writes this format correctly.

The old CLI 2.x format used camelCase events inside a custom agent config object.
That format is **not** what the adapter writes, and not what the installed IDE uses.

## Exit-code behavior

The Kiro docs say any non-zero exit from a `PreToolUse` hook blocks the tool call.
The capabilities.json notes say "exit 2 blocks, any other failure allows" — this is
incorrect. The correction: **any non-zero exit blocks**. This actually means Kiro is
more fail-closed than the note implied.

The hook shim exits 2 for deny/ask, 0 for allow. Since any non-zero blocks, a
crashing hook (exit 1) also blocks. The fail-closed wrapper in `pharaohs/hooks.py`'s
`main()` already catches all exceptions and exits 2, which is strictly correct.

Decision: **no code change needed** for exit-code semantics. The shim is correct.
The capabilities.json notes field will be corrected to state "any non-zero exit blocks."

## Level claim

Level 3 is correct: the hook file and its registration ship for Kiro. The shim
exists, the hook config exists, and the MCP config exists. The level claim stands.

## Badge decision

The badge stays `documented` on this run because no model sessions were run.
Once the owner runs `python tools/verify_harness_session.py --agent kiro --mode guided
--confirm-uses-my-account`, the evidence will flip it to `verified` if all steps pass.

## Limits to state in the row text

1. **Surface**: Kiro IDE v1.7.61, project-scope `.kiro/hooks/`, v1 format.
2. **Agent scoping**: v1 hooks apply to all agents in the workspace (not agent-specific).
3. **Sub-agents**: not tested; `PreToolUse` may not fire for sub-agent tool calls.
4. **Crash behavior**: any non-zero exit blocks (Kiro is fail-closed on hook errors).
5. **Headless**: no headless CLI available on the test machine; model sessions done via
   the guided manual path.

## Corrections made

- `capabilities.json` notes: "The CLI blocks a PreToolUse call on exit 2 and allows on
  any other failure" → "Any non-zero exit blocks the tool call."
- `capabilities.json` headless_mode: `"kiro-cli chat --no-interactive"` → `null`
  (the binary does not exist on the test machine; documented as a future surface).
- The `binary` field stays `"kiro-cli"` (it names the headless CLI when available);
  `headless_mode` is set to `null` to reflect the actual tested surface.
