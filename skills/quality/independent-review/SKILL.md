---
name: independent-review
description: Use before merging or releasing to have someone who did not write a change examine it for correctness, scope, tests, security and missing evidence. Use for any change that others will rely on.
metadata:
  id: quality.independent-review
  title: Independent Review
  version: 1.0.0
  status: stable
  summary: Review someone else's change against its task, its tests and its risk, and report findings with evidence and a clear verdict.
  domains: quality
  capabilities: code-review, evidence-checking, risk-review
  skill_type: procedure
  keywords: independent review, code review, review this change, review the diff, pull request review, second pair of eyes, reviewer findings, approve or request changes
  inputs: diff, task-contract, test-results
  outputs: review-findings, review-verdict
  risk.level: moderate
  risk.confirmation: never
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: engineering.subagent-execution, _core.verification-before-completion
  upholds: D16, D37, D38, D39, D40
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Independent Review

Review is scrutiny, not ceremony. The reviewer's job is to find what the author could not see, and to say plainly when the evidence does not support the claim.

## When to Use

Use for every change that will be merged, released or relied on by someone else. High-assurance work needs a reviewer who did not write any part of the change.

## Inputs

- The diff, read in full.
- The task contract and acceptance criteria.
- The author's evidence: commands run and their output.

## Procedure

1. Read the task first, then the diff. Write down what the change should do before judging what it does.
2. Check scope: every changed file serves the task; nothing unrelated slipped in.
3. Check tests: new behavior has tests that would fail without the change; no test was weakened, skipped or deleted to pass.
4. Rerun the author's key commands, or note that you could not.
5. Check risk areas: secrets, permissions, authentication, migrations, dependency changes, error handling at boundaries.
6. Write each finding with its location, what is wrong, why it matters, and the evidence. Mark it blocking or advisory.
7. Give one verdict: approve, approve with advisory findings, or request changes.

## Decision Points

- **A test was weakened to pass**: blocking (D38).
- **The author claims a check ran but there is no output**: treat the check as not run (D39).
- **You cannot run the code**: say so in the verdict and limit the approval to what you could read.
- **The author pushes back**: resolve with a test, the docs or the user; do not drop a finding to be agreeable.

## Verification

- Every changed file was read, and the review says so.
- At least the main test command was rerun by the reviewer, or the review states why not.
- Every finding cites a file and line or a command output.
- The verdict is one of the three allowed values and matches the blocking findings.

## Safety and Boundaries

The reviewer does not fix the code under review and does not merge it. A review is not an approval to release: release has its own approval when the work is high assurance (D16, D17).
