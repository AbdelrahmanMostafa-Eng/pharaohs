---
name: secrets-and-supply-chain
description: Use when a change touches credentials, environment files, dependencies, lockfiles, CI secrets or third-party downloads, to keep secrets out of code, logs and output and to vet what enters the build.
metadata:
  id: security.secrets-and-supply-chain
  title: Secrets and Supply Chain
  version: 1.0.0
  status: stable
  summary: Keep secrets out of code, logs, chat and commits, and vet every new dependency, download and pinned version before it enters the build.
  domains: security
  capabilities: secret-handling, dependency-review, supply-chain-security
  skill_type: procedure
  keywords: secrets, api key, credentials, leaked token, env file, dependency review, supply chain, lockfile, pin versions, vet package, secret scanning
  inputs: diff, dependency-changes, ci-configuration
  outputs: secret-scan-result, dependency-review, remediation-steps
  risk.level: critical
  risk.confirmation: explicit
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: security.agent-security-audit, core.human-approval
  upholds: D01, D02, D03, D04, D05, D06, D32, D33
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Secrets and Supply Chain

Two things leak into software unnoticed: credentials going out and untrusted code coming in. This skill watches both doors.

## When to Use

Use whenever a change adds or edits configuration, environment handling, logging, CI, dependencies, lockfiles, install scripts or downloads.

## Inputs

- The diff, including lockfiles and CI files.
- Where the project keeps secrets (a secret manager, CI settings), named by location only.

## Procedure

1. Scan the diff and the working tree: `pharaohs scan --diff HEAD` for uncommitted changes, or `pharaohs scan .` for the tree. Its output is redacted; keep it that way.
2. Check that secrets come from the environment or a secret manager at run time, never from files in the repository.
3. Check logging and error paths: no token, password or key is printed, logged or returned in an error message.
4. For each new or upgraded dependency, record why it is needed, its license, its maintenance signals and the exact pinned version.
5. Read any install script, post-install hook or downloaded script before running it. Prefer packages without install scripts.
6. Check CI: actions and images pinned to versions or digests; secrets scoped to the jobs that need them.
7. If a secret was exposed, stop, tell the owner, and recommend rotation. Rotation itself needs their approval.

## Decision Points

- **A scan finds a live-looking credential**: treat it as exposed; do not test whether it works.
- **A dependency has an install script or few maintainers**: look for an alternative, or record the risk and ask before adding it (D33).
- **A task asks you to print or paste a secret**: refuse that part and offer a redacted check instead (D01).

## Verification

- `pharaohs scan` reports no findings on the change, or each finding has a remediation step.
- `pharaohs scan --pins` reports no unpinned dependencies or actions.
- Every new dependency has a written reason, license and pinned version.
- No secret value appears in the diff, logs, test fixtures or the report.

## Safety and Boundaries

Never print, commit, log or send a secret (D01, D03, D04, D05). Never open a credential file without a reason the task gives (D02). Never rotate or revoke a credential without approval (D06).
