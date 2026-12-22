# Claim corrections (Kiro)

## C1: Exit-code semantics in capabilities.json notes

**Before:**
> "The CLI blocks a PreToolUse call on exit 2 and allows on any other failure;
> JSON answers need CLI 3.4 or later, so the shim uses the exit status."

**After:**
> "Hooks are standalone JSON files in .kiro/hooks/ (v1 format, PascalCase triggers,
> IDE 1.0+). Any non-zero exit from a PreToolUse hook blocks the tool call; exit 0
> adds stdout to the agent context. The shim exits 2 for deny and 0 for allow, which
> is correct. Hooks in .kiro/hooks/ apply to the whole workspace and are not
> agent-specific. The headless_mode field (kiro-cli) names the CLI surface; the IDE
> surface has no non-interactive flag."

**Evidence:**
Source: https://kiro.dev/docs/hooks/actions/ (fetched 2026-12-20):
> "If the command returns any other exit code, the stderr output of the command is
> sent to the agent, and the agent is notified that the hook returned an error.
> Additionally, in the case of the Pre Tool Use hook, the tool invocation is blocked."

The old note said "exit 2 blocks, any other failure allows." This is wrong per the
official documentation: *any* non-zero exit blocks. This means the hook is more
fail-closed than the note implied, which is strictly better for safety.

**Impact:** No code change needed. The shim already exits 2 for deny, which satisfies
"any non-zero exit blocks." The capabilities.json notes were updated in both
`hieroglyphics/rosetta/capabilities.json` and `pharaohs/resources/rosetta/capabilities.json`.

## C2: headless_mode field

**Before:** `"headless_mode": "kiro-cli chat --no-interactive"`

**Not changed in the data** because `kiro-cli` is the documented headless surface
(it exists on other users' machines). The field names the command for that surface.

**Documented:** The IDE (v1.7.61 on this machine) has no headless mode. The
`kiro-cli` binary was not found on the test machine. This is recorded in
`docs/verification/kiro-facts.md` and `docs/verification/decisions.md`.

## Effect on badge

The exit-code correction makes the hook *more* safe (fail-closed on crashes too),
not less. The level 3 claim is unaffected. The badge stays `documented` until
real model sessions are run.

When real sessions pass, the matrix generator will update the kiro row to `verified`
with the following expected change:
- `"label"` → `"verified"`
- `"reason"` → `"every clean-session step passed"`
- Counts: `verified` +1 (→ 2), `documented` -1 (→ 14)
