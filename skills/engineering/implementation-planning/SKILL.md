---
name: implementation-planning
description: Use for standard and high-assurance work after scope review to write a plan with task boundaries, files, verification commands and a rollback path before any implementation code. Use when a change spans files, systems or sessions.
metadata:
  id: engineering.implementation-planning
  title: Implementation Plan
  version: 1.0.0
  status: stable
  summary: Turn a reviewed scope into a written plan of small verifiable tasks, each with files, checks and a rollback path, before writing code.
  domains: engineering
  capabilities: planning, task-decomposition, verification-design
  skill_type: procedure
  keywords: implementation plan, write a plan, plan the change, task breakdown, rollback plan, verification commands, step by step plan, design before code
  inputs: reviewed-scope, repository-context, task-assessment
  outputs: implementation-plan, decision-log, acceptance-evidence
  risk.level: high
  risk.confirmation: explicit
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: engineering.scope-review, software-engineering.test-driven-development, engineering.subagent-execution
  upholds: D15, D37, D39
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Implementation Plan

A plan is a contract between the person who asked and the agent who builds. It says what will change, how each piece will be checked, and how to undo it.

## When to Use

Use for standard and high-assurance work once scope is reviewed. High-assurance work cannot skip it. Lightweight work may use a three-line plan in the task notes.

## Inputs

- The reviewed scope and non-goals.
- The assessment: level, mode and the declarations at stake.
- The repository: build, test and lint commands that already exist.

## Procedure

1. Read the code the change touches before writing anything. Note existing conventions and tests.
2. Split the work into tasks that each end in a state where the full test suite passes. A task should fit in one sitting.
3. For each task, write: the files it changes, the behavior it adds, the test that proves it, and the command that runs that test.
4. Order tasks so each one builds on a verified predecessor. Put risky or uncertain tasks early.
5. Write the rollback for each task that changes shared state: the revert, the down migration, the flag to turn off.
6. Record assumptions and open questions. Each open question names who can answer it.
7. Record decisions in a decision log: what was chosen, what was rejected, and why.
8. Share the plan before starting when the work is high assurance or the user asked to see it.

## Decision Points

- **A task cannot be tested at its boundary**: redesign the boundary or name the manual check, and label it unverified until run.
- **An assumption is load-bearing and unconfirmed**: ask before building on it.
- **The plan needs a new dependency**: justify it in the decision log and check its license and maintenance.

## Verification

- Every task names at least one command, such as `make check` or `python -m unittest tests.test_x`, and the result it expects.
- Every task that changes shared state has a written rollback.
- Open questions have owners; none blocks a task that is already marked ready.
- The plan cites the assessment and the declarations it upholds.

## Safety and Boundaries

A plan does not authorize its riskiest step. Steps that need approval (deploys, migrations, deletions, spending) stay marked as approval points. Never plan to skip hooks, checks or tests to get a change through (D15).
