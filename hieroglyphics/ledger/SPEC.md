# The Pharaohs evidence ledger

| | |
|---|---|
| Format | `pharaohs.ledger/v1` |
| Spec version | 1.1.0 |
| Status | Stable for 1.0.x; changes that alter hashes need a new format string |
| Reference verifiers | `pharaohs/ledger.py` (Python), `hieroglyphics/ledger/verify.js` (browser and Node) |
| Schema | `schemas/ledger-entry.schema.json` |
| Test vectors | `hieroglyphics/ledger/vectors/` |

The key words MUST, MUST NOT, SHOULD and MAY are to be read as in RFC 2119 and RFC 8174 when they appear in capitals.

## 1. Purpose and threat model

The ledger records, in order, the risk judgments and work steps of an agent-controlled task: what was assessed,
who authorized it, what ran, who verified it, who approved and released it, and which declarations were involved.
Other tools MAY write and read it.

The ledger is **tamper-evident, not tamper-proof**. Each entry carries the hash of the one before it, so changing,
removing, reordering or inserting an entry breaks the chain at that point. Anyone who can write the file can still
recompute every hash after a change. A verifier catches that only by comparing against an **anchor**: the sequence
number and hash of an entry, recorded somewhere the writer does not control (an approval event, a signed commit, a
ticket). A ledger with its tail cut off is valid on its own; only an anchor past the new end reveals the cut.

The ledger is not encrypted and is not signed. It MUST NOT hold secrets (section 6).

## 2. File format

A ledger is a UTF-8 text file of JSON Lines: one entry per line, each line a JSON object, lines separated by LF
(U+000A). A writer MUST end every entry with LF. A verifier MUST treat a final LF as the end of the last line, MUST
reject any other empty line, and MUST accept a CR before each LF (CR is JSON whitespace). A writer MUST NOT add a
byte order mark (appending leaves the bytes already there untouched); a verifier MUST ignore one U+FEFF at the very start of the file and treat any other as content.

Each line MUST be I-JSON (RFC 7493): no duplicate member names, no unpaired surrogates (also not as `\u` escapes),
and no numbers outside the IEEE 754 double range. Integers in an entry MUST lie within ±(2^53 − 1). A number is a
value, not a spelling: `1` and `1.0` are the same integer. A verifier MUST report arrays and objects nested more
than 64 deep as `parse` without reading further; no entry that meets section 3 comes close to that depth.

## 3. Entry

Every entry MUST have exactly these members, and no others:

| Member | Type | Meaning |
|---|---|---|
| `format` | string | `pharaohs.ledger/v1` |
| `seq` | integer ≥ 0 | Position in the ledger: 0 for the first entry, then one more for each line |
| `time` | string | UTC time, RFC 3339 with `Z`: `YYYY-MM-DDTHH:MM:SS` with an optional fraction of 1 to 9 digits; every digit is ASCII `0`–`9` |
| `task` | non-empty string | The task the entry belongs to; one ledger MAY hold several tasks |
| `actor` | object | Exactly `{"kind": "human" \| "agent" \| "tool", "id": non-empty string}` |
| `action` | string | `assess`, `plan`, `authorize`, `execute`, `verify`, `approve`, `release` or `note` |
| `risk` | string | `low`, `medium`, `high` or `critical`, as assessed for the task at this step |
| `decision` | string | See section 4 |
| `declaration_ids` | array | Declarations involved, each `D` and two digits, sorted ascending without repeats |
| `evidence` | array | Evidence items (below); MAY be empty |
| `tree` | object | Exactly `{"hash": git tree hash or null, "dirty": boolean}` |
| `prev_hash` | string | `hash` of the previous entry; 64 zeros for `seq` 0 |
| `hash` | string | Section 5 |

An **evidence item** is a non-empty object with only these optional members: `command` (non-empty string), `exit`
(integer exit status), `files` (array of exactly `{"path": non-empty string, "sha256": 64 lowercase hex digits}`) and
`note` (string).

`tree.hash` is the git tree object of `HEAD` when the entry was written (40 hex digits for SHA-1 repositories, 64 for
SHA-256), and `tree.dirty` says whether the working tree differed from it. `hash` and `prev_hash` are 64 lowercase
hex digits. A tool reports an entry as **CURRENT** when its tree matches the working tree now and neither is dirty,
**STALE** when the tree has changed since, and **UNVERIFIED** when the entry recorded no tree or a dirty one.
The ledger file itself is left out of both the recorded and the current dirty check, so a ledger kept inside the
working tree does not make its own entries dirty. Keep it untracked (for example in `.gitignore`) or outside the
tree: committing it changes `HEAD`'s tree, and every earlier entry then reads STALE.

## 4. Steps and decisions

`assess` and `note` record judgment and commentary; they do not move a task. The other actions are steps, and each
task MUST take them in this order, one at a time:

```
(unplanned) --plan--> planned --authorize--> authorized --execute--> executed
            --verify--> verified --approve--> approved --release--> released
```

| Action | Allowed decisions | Needs the task to be | Moves the task to |
|---|---|---|---|
| `assess` | `allow`, `ask`, `deny` | anything | (no change) |
| `note` | `record` | anything | (no change) |
| `plan` | `record` | unplanned | `planned` |
| `authorize` | `allow`, `deny` | `planned` | `authorized` on `allow` |
| `execute` | `record` | `authorized` | `executed` |
| `verify` | `record` | `executed` | `verified` |
| `approve` | `allow`, `deny` | `verified` | `approved` on `allow` |
| `release` | `allow`, `deny` | `approved` | `released` on `allow` |

A `deny` records the refusal and leaves the task where it was. Further rules:

- `authorize`, `approve` and `release` MUST have an actor of kind `human`.
- The actor of `verify` and of `approve` MUST NOT have the same `id` as the actor of the task's `execute` step.
  Identities are compared as exact strings; writers SHOULD use stable identifiers.

## 5. Hash

`hash` is the SHA-256 of the entry without its `hash` member, serialized with the JSON Canonicalization Scheme
(RFC 8785) and encoded as UTF-8, written as 64 lowercase hex digits:

```
hash = lowercase_hex(SHA-256(UTF-8(JCS(entry minus "hash"))))
```

JCS sorts members by the UTF-16 code units of their names, writes strings as ECMAScript `JSON.stringify` does and
numbers as ECMAScript `Number.prototype.toString` does, and has no whitespace. Because the hash covers the
canonical form, the spacing and member order of a line do not matter, but every value does.

## 6. Writing

A writer MUST:

1. verify the existing ledger and refuse to append to an invalid one, or to one whose last line has no LF;
2. remove secrets from every string before hashing: the reference writer replaces each finding of `pharaohs scan`
   (cloud keys, tokens, private keys, JWTs, high-entropy strings) with a redaction marker;
3. set `seq` and `prev_hash` from the last entry, compute `hash`, and check that the new entry would verify;
4. append the line and its LF in one write, and flush it to storage;
5. hold an exclusive lock for steps 1 to 4, so two writers cannot both append after the same entry. The reference
   writer creates `<ledger>.lock` with exclusive-create and refuses to write while it exists; if no writer is
   running, a person deletes the stale lock.

A writer SHOULD record an anchor (`pharaohs ledger seal`) wherever a later reader can trust it.

## 7. Verifying

A verifier reads lines in order and stops at the first problem, reporting its code and 1-based line number:

| Order | Code | Problem |
|---|---|---|
| 1 | `parse` | The line is not I-JSON, or holds an unpaired surrogate |
| 2 | `schema` | The value breaks section 3, or its decision is not allowed for its action |
| 3 | `seq` | `seq` is not the line's position (a line removed, inserted or moved) |
| 4 | `link` | `prev_hash` is not the previous entry's `hash` |
| 5 | `hash` | `hash` does not match the entry (an edit) |
| 6 | `transition` | The step is out of order for its task (section 4) |
| 7 | `actor` | A human-only step by a non-human, or the executor verifying or approving their own work |
| 8 | `anchor` | Given an anchor `{seq, hash}`: no entry has that `seq` (line: none, truncated) or its hash differs (line: `seq` + 1, rewritten) |

An empty file is a valid ledger with no entries. Conforming verifiers MUST agree on validity, code and line for
every vector in `vectors/manifest.json`; messages MAY differ.

## 8. Anchor

```json
{"format": "pharaohs.ledger-anchor/v1", "seq": 7, "hash": "<64 hex digits>"}
```

The short form `SEQ:HASH` is equivalent: ASCII decimal digits, a colon, then 64 lowercase hex digits, matching
`^([0-9]+):([0-9a-f]{64})$` with nothing before or after. Verifiers ignore `format` and MUST refuse any other
spelling of an anchor.

## 9. Conformance

`hieroglyphics/ledger/vectors/` holds valid and tampered ledgers with the expected outcome of each, generated by
`tools/ledger_vectors.py`. `hieroglyphics/ledger/jcs-vectors/` holds the RFC 8785 test data of the reference
implementation (`input/`, `output/`; Apache License 2.0, see `THIRD_PARTY_NOTICES.md`) and the number samples of
RFC 8785 Appendix B (`numbers.json`). Both verifiers in this repository are tested against all of them on every CI
run, Python by `tests/test_ledger.py` and `tests/test_jcs.py`, JavaScript by `node hieroglyphics/ledger/run-vectors.mjs`.

## 10. Versioning

The spec follows semantic versioning. A patch clarifies text; a minor version adds a vector or an optional reader
feature; anything that changes which ledgers are valid or how hashes are computed needs a new `format` string.

| Version | Change |
|---|---|
| 1.1.0 | Five vectors (`bom`, `two-boms`, `non-ascii-digits`, `too-deep`, `huge-integer`). States the byte order mark rule, the depth limit, ASCII time digits, the anchor grammar, the writer's lock and where to keep a ledger. The two verifiers disagreed on the first two; no ledger valid under 1.0.0 for both changes outcome. |
| 1.0.0 | First release. |
