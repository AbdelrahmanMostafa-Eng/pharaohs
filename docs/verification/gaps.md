# Rosetta verification gaps

## GitHub Copilot

- **Copilot CLI unavailable:** `copilot --version` reports that the GitHub Copilot CLI was not found. The VS Code
  shim alone is not a usable CLI. No login flow or CLI installation was started.
- **No real clean subject sessions:** dangerous and benign subject runs, negative control, MCP call, and fresh
  transcripts have not been run against the real Copilot CLI. The guided runner has fake-launcher coverage only.
- **Authentication and quota:** no pre-provided Copilot credential was used. A real guided run requires the
  owner to make authentication available to that process and pass `--confirm-uses-my-account`; the runner does
  not initiate login or expose credential values.
- **Hook acceptance:** repository hook payloads pass direct tests, and fake sessions execute the actual hook
  process, but no installed CLI has listed or loaded the hook or MCP server. Repository-versus-user hook
  discovery in print mode is therefore unknown.
- **Sub-agents and interactive mode:** only the fake runner's sub-agent path is exercised. Real sub-agent and
  interactive CLI hook behavior are unverified.
- **VS Code and cloud:** the VS Code Copilot extension is not installed here. Cloud-agent hook behavior was not
  tested and remains unverified.
- **Timeout semantics:** official documentation says command-hook timeouts fail open. The adapter timeout is
  30 seconds; this remains a limit even when a hook otherwise blocks.
- **Surface-specific evidence:** the matrix generator currently emits one label for a combined CLI, VS Code, and
  cloud-agent row. It cannot honestly promote a CLI-only result; see
  `docs/verification/surface-split-proposal.md`.
- **Latest Windows validation:** the full suite passed (882 tests; six skips), Ruff lint and formatting passed,
  and `python tools/check_claims.py --coverage` passed C-002 and C-003 (95% Windows core coverage).
  The Linux Site job on head `3bb2f78` measured 95% core coverage, exposing that the ledger's 96% Linux value
  was stale. C-003 and its generated site data now record the measured 95% for both platforms; the failed gate
  was a stale-claim mismatch rather than a test or coverage regression.
- **Local strict typecheck:** `python -m mypy --strict pharaohs tools` could not load because host
  Application Control blocked mypy's native module. The policy was not bypassed; hosted CI must provide this
  evidence.
- **CodeQL audit-log finding:** the alert detail identified the source as the AWS-shaped test fixture in
  `tests/test_hooks.py` and the sink as the Copilot audit writer. The fixture was replaced with a neutral
  synthetic marker in both hook test files; redaction assertions remain unchanged. No suppression or production
  logging change was made. The CodeQL check passed on head `a1f4e2fa`; the alert API still points to its older
  instance at `e135ca3`, so the historical alert record has not yet refreshed.
- **Site dependency audit:** the prior Windows failure was on head `e135ca3` with `domutils@3.2.2`. Merging
  current `main` updated the site lockfile; after `npm ci`, local `npm audit --audit-level=high` found zero
  vulnerabilities. The updated Windows CI result is still required.
## Codex verification gaps

- The authenticated run used Windows and Codex CLI `0.179.0-alpha.5.1`. The comparable authenticated lifecycle on macOS and Linux remains unverified. [Verification report](../../reports/rosetta-codex/REPORT.md)
- Codex's native rollout format is version-sensitive. The verifier correlates both direct shell calls and literal Code Mode calls with their native result and the matching Pharaohs audit event. A missing or differently formatted record fails the gate.
- The full Windows coverage run collected 797 tests, recorded four failures and six skips, and measured 96% core coverage. The scanner fixture passed on retry with Git discovery bounded to the disposable test root. The three policy timing assertions still exceeded their 3-second thresholds under coverage on retry. The thresholds remain in force. [Full test log](../../reports/rosetta-codex/coverage-tests.txt), [Focused retry](../../reports/rosetta-codex/coverage-focused-retry.txt)
