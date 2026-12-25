---
name: subagent-execution
description: Use when a plan has independent tasks that can be handed to fresh subagents, each followed by a spec-compliance review and then a code-quality review by separate reviewers. Use to keep context small and stop an implementer from approving its own work.
metadata:
  id: engineering.subagent-execution
  title: Subagent Execution with Two-Stage Review
  version: 1.0.0
  status: stable
  summary: Dispatch each planned task to a fresh implementer subagent, then review it twice, first against the spec and then for code quality, with reviewers who did not write it.
  domains: engineering
  capabilities: delegation, orchestration, code-review
  skill_type: procedure
  keywords: subagent, subagents, delegate tasks, dispatch agent, two stage review, spec compliance review, code quality review, implementer reviewer, parallel agents, fresh context
  inputs: implementation-plan, task-list
  outputs: reviewed-changes, review-verdicts, evidence-ledger-entries
  risk.level: moderate
  risk.confirmation: never
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: engineering.implementation-planning, quality.independent-review
  upholds: D16, D37, D39, D40
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Subagent Execution with Two-Stage Review

A long session collects stale context and self-confidence. Fresh subagents get one task and the context it needs; separate reviewers judge the result.

## When to Use

Use when the plan has tasks that can be done without each other's in-progress state. Do not use it for a single small change, where the handoff costs more than it saves.

## Inputs

- A plan whose tasks each name files, behavior, test and command.
- A way to give a subagent a clean view of the code, such as an exported tree or a worktree.

## Procedure

1. For each task, write a self-contained brief: goal, files, constraints, the test to write first, the command to run, and what to report back.
2. Dispatch one implementer per task. Do not share one implementer across unrelated tasks.
3. When the implementer reports, run its stated command yourself and compare the output with the report.
4. Send the change to a spec reviewer who did not write it. The spec reviewer answers one question: does the change do what the task asked, no more and no less?
5. Only after the spec review passes, send it to a code-quality reviewer: correctness, clarity, tests, security and fit with the codebase.
6. Return blocking findings to a fresh implementer with the findings attached. Repeat steps 3 to 5.
7. Record each verdict, with the reviewer and the evidence, before merging the task.

## Decision Points

- **The implementer's report and your rerun disagree**: trust the rerun, and report the disagreement (D39, D40).
- **A reviewer and the implementer disagree**: settle it with a test, the docs or the user, never by asking the reviewer to drop the finding.
- **Tasks turn out to depend on each other**: stop parallel dispatch and run them in order.

## Verification

- Each task's command was rerun by the orchestrator, and its exit status is recorded.
- Each task has two recorded verdicts, spec first and quality second, from agents other than its implementer.
- No task merged with an open blocking finding.
- The final full suite, for example `make check`, passes on the combined change.

## Safety and Boundaries

No implementer approves its own work, and no reviewer edits the code it is reviewing. Subagents inherit the task's risk level: a subagent may not take an approval-gated action that the orchestrator itself may not take. Do not pass secrets into subagent briefs.
