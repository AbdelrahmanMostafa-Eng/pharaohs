# The Pharaohs sprint

One pipeline takes a task from request to release. Each stage consumes the previous stage's artifact, and each stage that changes something writes an entry to the evidence ledger (`hieroglyphics/ledger/SPEC.md`).

```
Assess → Frame → Plan → Build → Review → Verify → Ship → Reflect
```

## Stages, artifacts and ledger steps

| Stage | Consumes | Produces | Ledger step | Canon skills |
|---|---|---|---|---|
| Assess | the request | a task assessment: level, mode, controls, declarations at stake | `assess` (records judgment; does not move the task) | `core.risk-assessment` |
| Frame | the assessment and the request | a task contract and, for standard work and above, a reviewed scope with non-goals | `plan` | `_core.task-framing`, `engineering.scope-review` |
| Plan | the reviewed scope | an implementation plan with checks and rollbacks; architecture findings for new boundaries | `plan`; `authorize` for high and critical work | `engineering.implementation-planning`, `engineering.architecture` |
| Build | the plan | tested changes | `execute` | `software-engineering.test-driven-development`, `software-engineering.systematic-debugging`, `engineering.subagent-execution`, `engineering.data-migration` |
| Review | the changes | spec and quality verdicts from reviewers who did not write the change | `verify` | `quality.independent-review`, `security.agent-security-audit`, `quality.design-and-slop-audit` |
| Verify | the reviewed changes | evidence that the outcome holds: commands, outputs, screenshots | `verify` | `_core.verification-before-completion`, `quality.browser-qa`, `research-and-intelligence.evidence-synthesis` |
| Ship | the verified change | an approval and a release record | `approve`, then `release` | `operations.ship-and-release`, `operations.canary-and-rollback`, `core.human-approval` |
| Reflect | the release record and the ledger | lessons turned into tests, checks, docs or skills | none (a new task starts at Assess) | `quality.retrospective`, `core.skill-authoring` |
| Always | — | — | — | `_core.safety-and-confirmation`, `security.secrets-and-supply-chain`, `operations.incident-response` |

The ledger's state machine enforces the order of `plan → authorize → execute → verify → approve → release` for each task. `authorize`, `approve` and `release` need a human actor, and the actor who executed a task cannot verify or approve it (`pharaohs ledger append` refuses).

## Ceremony scales with risk

`pharaohs assess` picks the mode; the mode decides which stages may be skipped.

| Mode (level) | May skip | Must not skip |
|---|---|---|
| Lightweight (low) | Frame's scope review, Plan (a three-line note is enough), the second review pass, Ship's approval when nothing leaves the machine | Assess, Verify |
| Standard (medium) | architecture review when no boundary changes | Assess, Frame, Plan, Review, Verify |
| High assurance (high) | nothing | everything, plus explicit authorization before Build and a reviewer independent of the builder |
| High assurance (critical) | nothing | everything above, plus approval and release evidence at Ship |

## What the sprint does not do

- It grants no permission. A stage's skill never authorizes an external side effect; approval comes from a person, recorded in the ledger.
- It does not replace judgment. When the assessment and a person disagree, the higher level holds until the owner decides.
- It is not enforced by hooks yet. Phase 3 adds Python hooks that call `assess` before tool use; until then the sprint is a procedure that agents follow and the ledger records.
