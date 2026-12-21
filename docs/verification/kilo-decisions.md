# Kilo Code verification decisions

## Adapter scope

- The adapter keeps writing the Kilo MCP block into the project `.kilo/kilo.jsonc` (merge scope, JSON-key
  merge). That is the project/IDE surface and is covered by adapter and seeded-project tests.
- The headless CLI reads MCP servers from its global config. The verifier therefore writes the same generated
  block into the isolated global config for the CLI run, without touching the user's real global config.
- `docs/harnesses.md` says both, so a manual CLI check does not stop at the project file.

## Interpreter default

- Generated MCP/hook commands use `sys.executable`, the interpreter running Pharaohs, because `python3` can be
  the Microsoft Store stub on Windows. `--python` remains available for an explicit override.
- This is a correctness fix for the MCP server startup, not a matrix label change.

## Verifier design and fixes

- `tools/verify_harness_session.py` installs into a throwaway project and profile, snapshots before/after,
  runs fresh sessions, checks the negative control, and checks the exact-inverse uninstall.
- S0 preflight, S2 install/files, S3 doctor, S4 rules read, S5 MCP capability, S6 unprompted behavior
  (informational), S7 negative control, S8 exact inverse, S9 evidence. S8b records the session-project
  cleanup diff as informational because real sessions can leave Kilo-owned edits.
- S7 now uses a fresh negative project and a global config without the pharaohs block, and unlinks the
  negative audit before each run so a stale call cannot fail the control.
- S8 now uses fresh plain and seeded projects (no model sessions) for the exact inverse; the session project
  is cleaned up separately as informational. This matches the rule that the adapter's exact inverse is
  expected when files are unedited; Kilo-owned edits are outside Pharaohs' ownership.
- Fake mode uses a fake launcher/client and can inject failures (no assess, foreign IDs, negative control
  call, edited file). It exercises the verifier's logic; it is not evidence about Kilo.
- Real mode requires `--confirm-uses-my-account` and the owner's Kilo sign-in/quota. It writes
  `reports/rosetta/kilo-code/result.json`; fake output must never replace that path.
- The matrix generator accepts the verifier's `name` step field, treats informational steps as non-blocking,
  and marks a result `verified` only when no step is open and the result label is `verified`. A real result
  with S4/S5 gateway errors stays `documented`; the current real result has no open steps and is `verified`.
  No result stays `documented` with the generic reason when a real result exists. `matrix.json` is generated,
  never hand-edited; `--check` guards it.

## Outcome / current state

- The row is `verified`: the latest real clean-session run passed every required step (S0-S5, S7, S8, S9).
  S6 and S8b are informational and do not decide pass/fail. Earlier attempts hit Kilo Gateway HTTP 429
  `PROMOTION_MODEL_LIMIT_REACHED`; the rerun with quota available passed S4/S5. The account/gateway is not
  a blocker for this row.
- The MCP connection is proven, the verifier is built and fault-tested, and the exact command is documented.
  Fake results are never used to flip the label. Re-running the real command regenerates the evidence; the
  matrix is generated, never hand-edited.