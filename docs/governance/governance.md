# Governance and autonomy

Pharaohs is designed for **bounded autonomy**. The agent may explore, draft, test, and make reversible local changes without interrupting the user unnecessarily. It must pause before actions whose consequences extend beyond the isolated workspace or whose risk cannot be independently verified.

## Approval matrix

| Action | Default approval | Required evidence |
|---|---|---|
| Read local source and run safe tests | No additional approval | Command and result in evidence ledger |
| Edit files in an isolated branch | No additional approval | Diff, tests, and scope check |
| Add a dependency | Review required | Purpose, license, audit, lockfile change |
| Change authentication or authorization | Human approval | Threat model, denied-path tests, reviewer sign-off |
| Handle secrets or personal data | Human approval | Redaction plan, access boundary, retention decision |
| Modify persistent data or schema | Human approval | Migration plan, backup/recovery, compatibility tests |
| Deploy or publish externally | Human approval | Release readiness, smoke test, rollback |
| Delete, revoke, transfer, or purchase | Explicit confirmation immediately before action | Exact scope, consequence, recovery, approval record |

## Evidence states

## State transitions

`pharaohs.governance.WorkRecord` moves work forward one step at a time: planned, authorized, executed, verified, approved, released. Any other step, including staying put or going back, is rejected; `tests/test_governance.py` tries all 36 pairs at low, high and critical risk. At high and critical risk the checks fail closed: leaving an identity out never opens a path.

- Authorize, approve and release each need an approval event whose actor kind is exactly `human`. A bare actor name is not enough, and an agent cannot take these steps.
- Execution needs a named executor.
- Verification is independent: the evidence ledger names a verifier who is not the executor.
- Approval is given at approval time (an earlier authorization does not count) by a human who is not the executor and who is the approver the ledger records.
- Critical work needs a passing evidence item of kind `release` before it is released.

Names are compared after dropping invisible characters (control, format, unassigned and private-use characters, Unicode's other default-ignorable characters such as fillers and variation selectors, and blank glyphs such as the braille blank; a tab, a line feed or a carriage return counts as a space; other whitespace controls and the line and paragraph separators render as nothing and are dropped), then NFKC normalization, case folding, folding every dash and minus look-alike to `-` and every decimal digit to its ASCII digit, dropping combining marks at the start of a name or left on an ASCII character, and collapsing whitespace. So `Bob`, `bob `, `bo\u00adb`, `bob` followed by a NUL, the full-width form of `bob`, `agent‐1` with a Unicode hyphen, `agent-١` with an Arabic-Indic digit and `agent-1` with an overlay all count as one person, and names in other scripts keep their marks. The checks that need two different people (verifier or approver against the executor) fail closed: they compare only the letters, digits and marks left, so `agent-1`, `agent 1`, `agent_1` and `agent.1` are one person there; so are `agént-1` and Greek `Αλίκη` beside `ΑΛΙΚΗ` (accents and other marks shared by every script are dropped), `aɡent-1`, `ałice` and `ᴀlice` (Latin look-alikes such as script `ɡ`, letters with a stroke and small capitals fold to the plain letter) and `agent-01` (leading zeros do not count). A script's own vowel signs are kept, because they tell names apart: Hindi `कमल` and `कमला` are two people. Distinct names that differ only by an accent (`Peña` and `Pena`) count as one person here, which fails closed. Look-alike letters from another script (Cyrillic `а` for Latin `a`), and Latin look-alikes outside that list, still make a different name; that is one more reason the names are labels, not authentication (see below). A name with no letter or digit left after normalization is no name: the schema rejects whitespace, and the validator, the state machine and ledger validation reject all of them. At high and critical risk the independence of the verifier is checked again at approval and at release, and the release ledger must name the same approver as the approval event, so a weaker ledger cannot be handed in at a later step.

An approval event (`schemas/approval-event.schema.json`) holds the action, the from and to states, the actor (`id`, `kind`: `human` or `agent`), an RFC 3339 timestamp, the risk level and optionally the ledger head hash. `validate_approval_event` checks the schema and the rules a schema cannot express. `WorkRecord.transition` validates every event it receives, even one built directly in code, and rejects an event that does not describe the step being taken.

The approval is not yet bound to the exact ledger that was verified: the optional ledger head hash is recorded but not compared, so a different ledger that passes the same checks is accepted at release. Phase 2's hash-chained ledger closes this. These checks stop mistakes and an agent acting on its own; they do not authenticate anyone. A process that can write the record can also write a false `human` event. Authentication belongs to the system that creates the events, such as a signed commit or a review in the code host.

Every requirement and control should be marked **verified**, **partially verified**, **unverified**, **blocked**, or **not applicable**. The agent must explain the limitation of evidence. Passing tests do not prove untested behavior, and a reviewer’s confidence does not replace an independent check where the impact is high.

## Escalation rules

Escalate when the user’s intent is ambiguous in a way that changes the result, when a permission boundary is unclear, when an irreversible action lacks recovery, when security or privacy impact is unresolved, when reviewers disagree on a load-bearing decision, or when the plan has no evidence-based path forward.

## Human responsibility

Pharaohs does not transfer accountability to a model. Human owners remain responsible for product decisions, legal and regulatory interpretations, access approvals, production changes, and acceptance of residual risk. The framework exists to make those decisions more explicit and better evidenced.
