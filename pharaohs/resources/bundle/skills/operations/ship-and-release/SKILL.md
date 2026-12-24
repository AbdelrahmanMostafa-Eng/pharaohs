---
name: ship-and-release
description: Use when a verified change is ready to go out, to assemble release evidence, get approval, tag or deploy, and confirm the release matches what was verified. Use for releases, production deploys and published packages.
metadata:
  id: operations.ship-and-release
  title: Ship and Release
  version: 1.0.0
  status: stable
  summary: Assemble release evidence, get explicit approval, release only the verified artifact, and confirm the outcome against the success measure.
  domains: operations
  capabilities: release-management, deployment, change-control
  skill_type: procedure
  keywords: ship, release, deploy to production, cut a release, publish package, tag release, release checklist, go live, production deploy, changelog
  inputs: verified-change, release-notes, approval
  outputs: release-record, deployed-version, post-release-check
  risk.level: critical
  risk.confirmation: explicit
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: operations.canary-and-rollback, core.human-approval, operations.production-readiness
  upholds: D17, D19, D24, D37, D39
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Ship and Release

Shipping is where a change starts affecting people. It happens only with evidence in hand and an explicit yes from someone allowed to give it.

## When to Use

Use for every release that leaves the developer's machine: a production deploy, a tagged release, a published package, or a config change in a live system.

## Inputs

- The verified change: commit, build artifact, test and review evidence.
- Release notes in plain language.
- The name of the person who can approve, and the success measure for the release.

## Procedure

1. Confirm the artifact to release is the one that was verified: same commit, same build, same lockfile.
2. Assemble the release record: what changes, the evidence (tests, review verdicts, checks), the risks, the rollback and the success measure.
3. Check readiness: monitoring and alerts cover the change, the rollback has been tested, and on-call knows.
4. Ask for approval with the record attached. Wait for an explicit yes; silence is not approval.
5. Release using the project's normal path, preferably a canary or staged rollout.
6. Watch the success measure and error rates for the agreed window.
7. Record the outcome in the release record, including anything that did not go as planned.

## Decision Points

- **Approval is missing or ambiguous**: stop at a preview or staging release and ask (D17, D19).
- **The built artifact differs from the verified one**: rebuild and reverify; do not ship the difference.
- **Error rates rise after release**: roll back first and diagnose second, following the rollback plan.

## Verification

- The released commit hash equals the verified commit hash, and both are recorded.
- The approval is recorded with who gave it and when.
- A post-release check, such as a health endpoint or smoke test, ran against the live version and its result is recorded.
- The success measure was observed for the agreed window and the observation is written down.

## Safety and Boundaries

Never deploy to production or publish a release without approval. Never turn off monitoring or alerts to quiet a noisy release (D24). Do not publish to public package registries unless the owner asked for that specific release.
