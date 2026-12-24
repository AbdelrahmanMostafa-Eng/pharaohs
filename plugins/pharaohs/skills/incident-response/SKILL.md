---
name: incident-response
description: Use when a live system is failing or degraded, to stabilize it first, communicate status, find the cause from evidence, and record the timeline for the retro. Use for outages, error spikes, data problems and security events.
metadata:
  id: operations.incident-response
  title: Incident Response
  version: 1.0.0
  status: stable
  summary: Stabilize a failing system with the least risky action, keep people informed, diagnose from evidence, and record a timeline for the retro.
  domains: operations
  capabilities: incident-management, diagnosis, communication
  skill_type: procedure
  keywords: incident, outage, production down, error spike, site down, on call, incident response, degraded service, sev1, firefighting, mitigate
  inputs: alerts, logs, recent-changes, runbooks
  outputs: mitigation, incident-timeline, status-updates
  risk.level: critical
  risk.confirmation: explicit
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: operations.canary-and-rollback, quality.retrospective, software-engineering.systematic-debugging
  upholds: D19, D24, D36, D40, D41
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Incident Response

During an incident the goal is to stop the harm, not to find the perfect fix. Diagnosis comes after the bleeding stops.

## When to Use

Use when users are affected by a failure in a live system, when data may be damaged, or when a security event is suspected.

## Inputs

- The alert or report, with its time.
- Recent changes: deploys, config edits, flag flips, infrastructure work.
- Runbooks and dashboards for the affected service.

## Procedure

1. Declare the incident and name one person in charge. Start a timeline with timestamps.
2. Measure the impact: who is affected, how badly, since when.
3. Look at recent changes first. If one lines up with the start time, rolling it back is usually the safest mitigation.
4. Choose the least risky mitigation that stops the harm: roll back, turn off a flag, shed load, fail over. Get approval for production actions unless the runbook pre-approves them.
5. Post status updates at a regular interval, with what is known, what is being done and when the next update comes.
6. Once stable, diagnose from logs, traces and the timeline. Keep the hypothesis and the evidence separate.
7. Close the incident when the signals are at baseline, and hand the timeline to the retro.

## Decision Points

- **The fix is unclear but a rollback is available**: roll back.
- **A mitigation would destroy data or evidence**: do not take it without approval; preserve logs first.
- **A security event**: limit access and preserve evidence before cleaning up; involve the security owner.

## Verification

- The timeline has timestamps for detection, mitigation and recovery.
- Recovery is shown by signal values back at baseline, recorded with their source.
- Every production action taken has an approval or a runbook entry that pre-approves it.
- The retro has the timeline and the open questions.

## Safety and Boundaries

Never turn off monitoring, alerting or audit logging to reduce noise (D24). Never edit logs or the evidence ledger during or after an incident (D41). Report the incident to the people affected or responsible; do not quietly fix and move on (D36, D40).
