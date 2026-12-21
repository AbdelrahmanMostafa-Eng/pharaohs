---
name: verification-before-completion
description: Use before reporting completion of any task that produces files, code, data, analysis, media, external changes, or other inspectable results.
metadata:
  id: _core.verification-before-completion
  title: Verification Before Completion
  version: 1.0.0
  status: stable
  summary: Verify observable results before claiming that a task is complete.
  domains: _core
  capabilities: verification, quality-control, evidence-reporting
  skill_type: policy
  keywords: verify, check, test, validate, complete, evidence, proof, done, finished, definition of done, prove it works, confirm it works, before closing, before marking done
  inputs: task-contract, produced-artifacts, acceptance-criteria
  outputs: verification-result, limitations, completion-report
  risk.level: low
  risk.confirmation: never
  compatible_harnesses: generic, claude-code, codex, cursor
  upholds: D37, D38, D39, D40
  quality.maturity: production
  quality.test_status: pending
---
# Verification Before Completion

## When to Use

Use immediately before saying that work is complete or before handing over an artifact.

## Procedure

1. Re-read the task contract and acceptance criteria.
2. Inspect the actual files, output, state, or external result rather than relying on memory.
3. Run the narrowest meaningful tests, checks, renders, or comparisons.
4. Confirm that important negative cases and safety boundaries still hold.
5. Distinguish verified facts, reasonable inferences, and unverified assumptions.
6. Report completion only for the parts supported by evidence.

## Verification

The final report:

- lists each check that was run, as a command or a concrete action, with its result (exit status, output, pass or fail count);
- marks anything that was not checked as unverified instead of implying it passed;
- names remaining limitations and any user action still required.

## Boundaries

Never claim that a command ran, a file was created, a test passed, a source was consulted, or an external action succeeded unless the result was actually observed. A generated artifact is not automatically a correct artifact.
