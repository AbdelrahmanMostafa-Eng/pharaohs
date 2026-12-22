# GitHub Copilot Rosetta verification: partial

## Result

The badge remains **documented**, level 3. The current environment has no GitHub Copilot CLI: `copilot --version`
reported that the CLI was not found, and the VS Code Copilot extension was not installed. No Copilot login was
checked, no model session or quota-consuming operation was attempted, and no real Copilot settings were read or
written.

## Local evidence

On Windows, the offline verifier passed install, seeded install, idempotence, doctor, repository hook registration,
dangerous/benign/malformed direct hook payloads, redacted audit logging, uninstall inverse for plain and seeded
projects, isolated-home cleanliness, and the evidence secret scan. The plain and seeded project manifests returned
to their baselines with no differences. The isolated Copilot home also returned to its empty baseline.

The full Windows Python test suite passed: 864 tests, 6 skipped. The test run used the installed Python 3.14.7
ahead of the WindowsApps `python3` alias so the ledger-vector subprocess used the same interpreter. `ruff` and
`mypy` were not run because those modules are not installed in this environment. Native verifier output is saved
in `windows-test-output.txt`.

## Matrix and limits

The captured generator outputs before and after regeneration have identical matrix counts: verified 1, documented
15, generic 4; floor documented 11 and generic 22; levels 3/2/1 are 9/8/3. The Copilot row did not change. The
generated checklist now shows the documented Copilot install command with both `--hooks` and `--mcp`; the
adapter merges the MCP entry while preserving pre-existing JSONC content.

Print/interactive hook discovery, sub-agent behavior, actual model enforcement, the negative control, MCP client
identity, VS Code agent mode, and the cloud agent remain unverified. The local hook can block only when invoked;
official documentation says hook timeouts fail open. The current `--mode guided` code records model checks as
`not-run` and does **not** start those sessions. It is not yet the requested one-command model handoff; see
`docs/verification/copilot-handoff.md` and `docs/verification/gaps.md`.
