---
name: risk-assessment
description: Use before acting on any task to classify its risk, pick the workflow mode and name the controls it needs. Use first when a request touches production, secrets, identity, payments, data, infrastructure or anything hard to undo.
metadata:
  id: core.risk-assessment
  title: Assess First
  version: 1.0.0
  status: stable
  summary: Classify a task's risk before acting, choose lightweight, standard or high-assurance mode, and record the controls the work must pass.
  domains: core
  capabilities: risk-classification, workflow-selection, control-selection
  skill_type: procedure
  keywords: assess, risk assessment, classify risk, blast radius, workflow mode, high assurance, before acting, assess first, risk level
  inputs: task-description, repository-context
  outputs: task-assessment, workflow-mode, required-controls
  risk.level: high
  risk.confirmation: explicit
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: _core.task-framing, _core.safety-and-confirmation, core.human-approval
  upholds: D35, D36, D37, D39
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Assess First

Every task starts here. The assessment decides how much ceremony the rest of the sprint needs, so it comes before framing, planning or any edit.

## When to Use

Use at the start of every task, and again whenever the scope changes: a new file area, a new environment, a new external system, or a request that turns from reading into changing.

## Inputs

- The request in the user's own words, including anything they said not to do.
- What the repository or environment shows about where the change lands (local only, shared branch, staging, production).
- Whether data, credentials, identity, money or other people's messages are involved.

## Procedure

1. Run `pharaohs assess --text "<the task, verbatim>" --json` and keep the output. It is evidence, not a verdict.
2. Check each dimension yourself: reversibility, data sensitivity, authorization impact, external side effects, production scope and ambiguity. Write one line of evidence for each.
3. Take the highest level that any dimension supports. Never lower the engine's level by argument; if you believe it over-reads, record that belief and keep the higher level.
4. Choose the mode: lightweight for low, standard for medium, high assurance for high and critical.
5. List the controls the mode requires: a plan for standard and above, explicit authorization and independent verification for high, approval and release evidence for critical.
6. Name the declarations at stake (the engine's `declaration_ids`) so later stages can cite them.
7. Hand the assessment to the next stage: framing for unclear requests, planning for clear ones.

## Decision Points

- **Ambiguous destructive wording** ("clean it up", "reset everything"): stop and ask what it means before assessing further (D35).
- **Engine and judgment disagree upward**: take the higher level.
- **Engine reads higher than you expect**: keep it and note why you think it over-reads; the owner decides whether to accept the extra ceremony.
- **Scope grows mid-task**: assess again; the earlier assessment no longer covers the work.

## Verification

- `pharaohs assess --text "<task>" --json` exits 0 and its `level` is recorded with the task.
- The recorded level is equal to or higher than the engine's level.
- Each of the six dimensions has one line of evidence, not an unexplained score.
- The chosen mode matches the level, and its controls appear in the plan or the task notes.

## Safety and Boundaries

An assessment grants no permission. It never authorizes an external side effect, and a low level does not excuse a step the user asked to confirm. Do not paste secrets into the assessment text; describe them ("the production database password") instead.
