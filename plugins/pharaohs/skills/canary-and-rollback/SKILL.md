---
name: canary-and-rollback
description: Use when releasing a risky change to expose it to a small share of traffic first, define the signals that stop it, and roll back fast and safely when they fire. Use for staged rollouts, feature flags and reverts.
metadata:
  id: operations.canary-and-rollback
  title: Canary and Rollback
  version: 1.0.0
  status: stable
  summary: Release to a small slice first with stop signals agreed in advance, widen only on evidence, and roll back by a rehearsed path when a signal fires.
  domains: operations
  capabilities: progressive-delivery, rollback, monitoring
  skill_type: procedure
  keywords: canary release, canary deploy, rollback, roll back, staged rollout, feature flag, gradual rollout, revert deploy, kill switch, percentage rollout
  inputs: release-candidate, health-signals, rollback-procedure
  outputs: rollout-record, rollback-decision
  risk.level: critical
  risk.confirmation: explicit
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: operations.ship-and-release, operations.incident-response
  upholds: D19, D21, D24, D40
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Canary and Rollback

A canary turns a release into an experiment with a stop rule. Rollback is the stop rule's action, rehearsed before it is needed.

## When to Use

Use for changes whose failure would hurt many users, and for any release where the team is unsure how the change behaves under real traffic.

## Inputs

- A release candidate that passed verification and has approval to roll out.
- Health signals with current baselines: error rate, latency, saturation and the business measure the change affects.
- A rollback path that has been run at least once.

## Procedure

1. Write the stop signals before starting: for example, error rate above baseline plus a fixed margin for five minutes.
2. Confirm the rollback path works: the previous version is available and the flag or revert is ready.
3. Release to the smallest slice that still gives signal.
4. Compare canary signals with the baseline for the agreed time. Look at the numbers, not only dashboards' colors.
5. Widen in steps only when every signal stays within bounds. Record each step.
6. If a stop signal fires, roll back immediately. Do not debug in production first.
7. After rollback, confirm the signals return to baseline and record what happened.

## Decision Points

- **Signals are noisy or missing**: do not widen; fix observability first.
- **A stop signal fires during the last step**: roll back all the way, not one step.
- **Rollback is impossible (one-way data change)**: this is not a canary; go back to the migration plan and approval.

## Verification

- Stop signals and thresholds were written before the first step and are in the rollout record.
- Each widening step has the signal values that justified it.
- After any rollback, the signals were observed back at baseline and the values are recorded.
- The rollback path was exercised before the release, and the date is recorded.

## Safety and Boundaries

Each widening step to production needs the release's approval to cover it. Never silence an alert to keep a canary going (D24). Report a rolled-back release openly; a quiet revert hides a failure (D40).
