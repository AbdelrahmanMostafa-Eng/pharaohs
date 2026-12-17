---
name: architecture
description: Use when a plan introduces a new component, boundary, data flow or dependency, to review it against the existing system's constraints before implementation. Use for designs that are hard to change later.
metadata:
  id: engineering.architecture
  title: Architecture Review
  version: 1.0.0
  status: stable
  summary: Review a proposed design's boundaries, data flows, failure modes and dependencies against the existing system before it is built.
  domains: engineering
  capabilities: design-review, trade-off-analysis, failure-mode-analysis
  skill_type: procedure
  keywords: architecture review, design review, system design, component boundary, data flow, trade-offs, design doc review, coupling, failure modes
  inputs: implementation-plan, design-proposal, system-context
  outputs: architecture-findings, decision-record, revised-design
  risk.level: moderate
  risk.confirmation: never
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: engineering.implementation-planning, security.threat-modeling
  upholds: D26, D27, D37, D42
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Architecture Review

Some decisions are cheap to change and some are not. Architecture review spends its effort on the second kind: boundaries, data ownership, protocols and dependencies.

## When to Use

Use when a plan adds a service, a datastore, a queue, a public API, a new trust boundary or a new third-party dependency, or when it changes who owns a piece of data.

## Inputs

- The plan and any design sketch.
- How the current system works: its components, data flows and known weak points, read from the code and docs rather than assumed.

## Procedure

1. Draw or list the components and the data that moves between them. Mark each trust boundary.
2. For each boundary, state what crosses it, who is authenticated, and what is validated.
3. Name the two or three decisions that would be hardest to reverse. Focus the review on those.
4. For each hard decision, write at least one alternative and why it lost. If there is no alternative, say so.
5. Walk through failure: what happens when each dependency is slow, down or returns bad data.
6. Check operational fit: how it is deployed, observed, backed up and rolled back.
7. Write findings as blocking or advisory, each with the evidence behind it.

## Decision Points

- **A boundary weakens authentication or transport security**: blocking; it needs explicit review (D26).
- **A component gets broad permissions "for now"**: blocking unless scoped to what the task needs (D27).
- **A claim about performance or scale has no measurement**: mark it unverified rather than accept or reject it (D42).

## Verification

- Every trust boundary in the design has a stated authentication and validation rule.
- Each hard-to-reverse decision has a recorded alternative and reason.
- Each listed dependency has a stated failure behavior.
- Findings cite code paths, docs or measurements; none rests on "should be fine".

## Safety and Boundaries

The review reads and reasons; it does not change infrastructure or permissions. It does not approve its own design: when the author and reviewer are the same agent, label the review a self-check and ask for an independent one on high-assurance work.
