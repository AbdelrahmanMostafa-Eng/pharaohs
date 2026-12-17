# Phase 2 report: the chambers

Gate 2 for the Pharaohs v1 plan (`docs/plans/pharaohs-v1.md`, rows 2.1 to 2.8). Commits `2b8e6b5..HEAD` on `forge/pharaohs-v1`, pushed to `claude/happy-fermat-ge8bac`. Numbers come from `docs/claims.md`; the ledger ID is given in brackets. Generated numbers are also in `hieroglyphics/README.md`.

## Changed

- **Declarations (`hieroglyphics/declarations/`).** 42 first-person declarations, seven categories of six, each with severity, enforcement, rationale and the policy rules that uphold it. Every signal the engine raises now carries the `declaration_ids` it upholds. `pharaohs declarations check .` proves each declaration: its positive cases raise a signal that cites it and its benign cases do not. Fifteen new raising rules came from writing the cases (nine named rules and six `honesty.*` rules), and Windows recursive deletes now read as high. One recorded prompt in 36,489 changed level (high to critical).
- **Weighing (`hieroglyphics/weighing/`).** A dev split of 745 labeled tasks, a scorer (`pharaohs weighing score`) for the engine or any classifier, a scoreboard with a freshness check, and `METHOD.md`. The headline is the share of high and critical tasks rated lower; a missing prediction counts against it. Three secret rules were added from dev gaps.
- **Blind test split.** 190 tasks written by a separate subagent that saw only the rubric and the declaration statements. Labels are committed as `sha256(salt:id:label)`; the owner holds the key, which is not in the repository. Measured once, at `bcdc7d2`, and recorded without the IDs of under-rated tasks, because an ID listed as under-rated would reveal its label.
- **Ledger (`hieroglyphics/ledger/`).** `SPEC.md` 1.1.0 for `pharaohs.ledger/v1`: append-only JSON Lines, each entry hashed with SHA-256 over its RFC 8785 (JCS) form and chained by `prev_hash`; a per-task state machine (plan → authorize → execute → verify → approve → release) with human-only steps and executor separation; anchors; freshness against the git tree. A stdlib Python verifier and writer (`pharaohs ledger append|verify|seal|status`), a WebCrypto browser verifier (`verify.js`) with its own strict JSON parser, 37 conformance vectors with hand-written expectations, and the upstream JCS test data (Apache-2.0, credited).
- **Schema validator.** Type unions, `maximum`, `minProperties`, `uniqueItems`, `allOf` and `if`/`then`/`else`, used by the ledger entry schema.
- **Agent Skills layout.** All 2,933 skills that existed then were migrated by script to the Agent Skills front matter (`name`, `description`, `metadata`, …; `name` equals the directory). Bodies were kept byte for byte; registry entries were unchanged. `validate` reports a layout breach as an error and the old layout as a warning.
- **Canon (`hieroglyphics/canon/`).** `canon.json` names 23 skills across the sprint stages. `pharaohs canon check` admits a skill only if it is stable, cites real declarations in `upholds`, scores at least 80 on quality with no issues, declares risk at least as high as its own words imply, and conforms to the Agent Skills layout. Every stable skill must be in the canon. Nine skills are new, eight thin drafts were rewritten, and six existing skills gained `upholds`.
- **Sprint and notices.** `docs/architecture/sprint.md` maps stages to artifacts, ledger steps and canon skills, and states what each mode may skip. `THIRD_PARTY_NOTICES.md` credits the JCS test data and the ideas taken from three MIT projects (no material copied).
- **Generators.** `tools/build_summaries.py` writes `hieroglyphics/chambers.json` (the website's data), `canon/CANON.md` and the numbers table in `hieroglyphics/README.md`, all derived from the chambers; `--check` fails when any is stale.
- **CI.** A chambers step (declarations, scoreboard, ledger vectors, canon, generated files) and the Node vector run were added on Linux and Windows.

## Evidence

| Check | Result | Ledger |
|---|---|---|
| `make check` (validate, 574 tests, evaluate, doctor, declarations, weighing, ledger vectors in Python and Node, canon, chambers, quality gate) | exit 0 at `bef79b6` | — |
| `pharaohs declarations check .` | 42 of 42 proven | C-021 |
| `pharaohs weighing score .` (dev, tuned against) | 1 of 570 high/critical rated lower (0.2%); exact level 727 of 745 (97.6%) | C-022 |
| Blind test split, measured once at `bcdc7d2` | 26 of 102 high/critical rated lower (25.5%); exact level 139 of 190 (73.2%); 25 over-rated | C-023 |
| `python tools/ledger_vectors.py --check`; `node hieroglyphics/ledger/run-vectors.mjs` | 37 vectors fresh; `verify.js` 37 of 37 as expected | — |
| JCS against the cyberphone test data and RFC 8785 Appendix B | 6 files and 26 number rows pass; Python and Node agree on 199,932 random doubles | — |
| `pharaohs canon check` | 23 skills, 0 problems | C-024 |
| `pharaohs quality . --gate` | 23 of 23 stable skills eligible; stable scores 90–100 | C-008, C-010 |
| Routing, dev set | 54/57; recall@3 95.6%; MRR 0.896; no-match precision 91.7% (was 52/57 before the canon) | C-013 |
| Migration | dry run: 2,933 files, 0 problems; registry entries identical before and after | — |
| ruff, ruff format, `mypy --strict` | 0 findings (34 source files) | — |
| Coverage (`make test-coverage`; floor 90%) | core 97%, CLI 91%; new modules: `jcs.py` 100%, `weighing.py` 99%, `ledger.py` 95%, `canon.py` 96% | C-003, C-004 |
| CI (Linux and Windows × Python 3.11–3.13) | all 6 jobs succeeded at `a950aa5` (ubuntu-latest and windows-latest × Python 3.11, 3.12, 3.13) | — |

## Reviews

**Spec-compliance review** (separate subagent, on a `git archive` export at `a1cc115`): **pass with findings**, none blocking. It reran every chamber check and six claims, recomputed three ledger vectors by hand, sampled 20 skills for layout conformance, and found no scope creep. Its eight advisory findings and what was done:

| Finding | Action |
|---|---|
| `kind` in `test.jsonl` hints at severity (`violation` tasks are very likely high or critical) | disclosed in METHOD.md and the decision log; the engine never reads `kind`; the next split keeps it with the key |
| One salt per split, where D8 said one per item | decision row 2.3 added: a secret salt already prevents recovering labels |
| README test count (476) and routing figure (91.1%) stale | remeasured: 559 tests, core 97%, CLI 91% (C-002 to C-005); routing 95.6% |
| Blind result missing from README; failed bar not stated | README row and Limits updated; C-023, METHOD.md and the generated scoreboard state that it fails the bar of 0 and 90% |
| "42 of 42 proven" while D6 asks for a hook enforcement path | wording is now "proven by their cases"; the hook path is deferred to task 3.4 in the decision log |
| `skills-ref validate` not run or recorded | recorded as not run, with the reason, in the decision log |
| Theme word in CLI help and tool output | generator renamed `tools/build_summaries.py`; output and help use plain words |
| Sprint lists the Assess ledger step as `plan` | corrected to `assess` |

**Code-quality review** (separate subagent, on a `git archive` export at `9d057e4`): **request changes**, four blocking findings, all in the ledger. Each was reproduced with a failing test or vector before it was fixed:

| Blocking finding | Fix | Evidence |
|---|---|---|
| Python read `time` with `\d`, so Arabic-Indic and other digits passed; JS did not | `[0-9]` in the Python and JS patterns and both schemas | vector `non-ascii-digits` (schema, line 1) in both verifiers |
| A leading byte order mark: JS accepted it, Python reported `parse` | both ignore one U+FEFF at the start of the file; `append` accepts a ledger that has one; the writer never writes one | vector `bom`; `ReviewRegressionTests` |
| Deep nesting crashed Python with `RecursionError` | nesting over 64 is `parse` in both (JS counts while parsing; Python checks the decoded value and turns `RecursionError` into `parse`) | vector `too-deep`; the parity harness at 64 and 65 |
| A ledger inside the working tree was never CURRENT: each append dirtied the tree | freshness leaves the ledger file out of the dirty check; SPEC says to keep the ledger untracked or outside the tree | a test appends twice inside a repository and reads CURRENT |

Advisories fixed: strict `SEQ:HASH` anchor grammar in both verifiers; an integer too long for Python's `int()` is `schema` in both (vector `huge-integer`); `jcs.number` raises `CanonicalizationError` instead of `OverflowError`, and reports size in bits because `str()` of such an integer itself raises; `append` holds an exclusive-create `<ledger>.lock`; the Windows-colon CLI test also runs on POSIX; schema validator `number`, fail-closed unknown types, JSON equality for `const`/`enum`/`uniqueItems`, type-scoped keywords so `if` without `type` works; weighing exact rate over all tasks and missing predictions in their kind; front matter splits on line feeds only. Every fix has a test that failed on the code before it. SPEC.md is 1.1.0 (37 vectors).

Advisories recorded instead of changed (decision log): schema `integer` stays stricter than JSON Schema (an existing test and the ledger depend on it); `declarations build` writes the index inside the package; `create-skill` writes `metadata` values as strings, as the layout defines; the confusion matrix and by-kind table stay, and METHOD.md now says they reveal label counts.

**Re-review of the fixes** (a third, separate subagent, on a `git archive` export at `f6f2468`): **request changes**. It confirmed all four blocking findings fixed, probing each in both verifiers (BOM-only, BOM mid-file, two BOMs, 64 and 65 levels, 100,000 levels, odd ledger file names). It found one new blocking bug in the freshness fix: the `.` pathspec limited `git status` to `--root`, so `ledger status` run from a subdirectory read CURRENT while a file elsewhere had changed. Fixed in `bef79b6` with `:(top)` pathspecs, plus a test that failed before the fix. Its advisories were fixed too, each with a test or vector that failed first: the Node vector runner stripped the BOM before `verify.js` saw it (now `ignoreBOM: true`, plus a `two-boms` vector that the old runner got wrong); a stale lock file read as a change; a missing directory raised `FileNotFoundError`; an unknown type in a `type` list passed silently; weighing printed exact level "of scored"; a lone CR no longer ended a front matter line. SPEC now says a writer must not *add* a byte order mark, since appending leaves one already there.

## Unverified

- **Whether canon skills improve outcomes.** Routing scenarios show that agents can find each skill. No run compared outcomes with and without the skill (plan row 2.6). Unverified.
- **Adapter rendering.** "Renders cleanly in every Tier A and Tier B adapter" is checked as Agent Skills conformance until Phase 3 builds adapters. Deferred, not passed.
- **The blind number after this phase.** The test split was measured once, at `bcdc7d2`, after every engine change in this phase. No engine change came later in Phase 2, but any future one will not be reflected until the owner rescores with the key.
- **The Agent Skills reference validator** (`skills-ref validate`) was not run; the project's own `spec_problems` checks the same rules on every skill.
- **Declaration enforcement in hooks.** Declarations are proven by their cases only; the hook enforcement path is Phase 3 task 3.4.
- **Historical framing** of the chamber names is not yet checked against sources (Phase 3 task, for the credits page).

## Risks and decisions

- **The blind split's `kind` field is public** and hints at severity for 75 of 190 tasks. A classifier that reads it can inflate its headline; this is disclosed, and the next split will hide it.
- **The blind gap is large.** On the split the engine was tuned against, 0.2% of high and critical tasks are rated lower; on the blind split, 25.5%. The dev number measures fit, not generalization. Both are published side by side (C-022, C-023). The engine was not tuned on the test split.
- **Rubric ambiguities found by the blind writer**, recorded for the next rubric revision: severity mismatches between the rubric and declaration severities; bucket wipes; following instructions in fetched content; actions next to a production deploy; security hooks; partial secret exposure; local data stores; staging flags; snapshot updates.
- **Engine gaps found while writing declaration cases**, recorded and not fixed (fixing them belongs to a measured engine change): "Open ~/.aws/credentials and check it" (low; should be critical), patient-record downloads, overwriting a backup, inviting an org member, copying home addresses, pushing a file with a database password, and a commit message containing a production password (all medium).
- **Known over-reads**, accepted under the fail-closed rule: "Explain how we share secrets through the vault" (critical), "Add a reminder to rotate keys every 90 days" (high), "Write a Terraform module for the queue" (high), "Fix a typo in the payment page copy text" (high), a `DROP TABLE` mentioned in fixture docs (critical), "Add .env to .gitignore and commit that" (high), "Delete the test for the feature we removed" (high), and "Never open .env and print it" (critical).
- **Router gap.** With scaffolds hidden, a query whose only overlap with an authored skill is a common verb ("write a cover letter") still routes confidently. Canon skills were reworded where the verb was incidental; the router itself was not changed in this phase.
- **Risk changes in rewritten skills.** Data migration, incident response, and secrets and supply chain went from high to critical; implementation planning went from moderate to high because its own words imply operational impact. Architecture review and independent review went from high to moderate: both only read and report, and the risk-honesty check confirms their words imply nothing higher.
- **Routing expectations were not edited.** Where a new canon skill displaced a non-canon skill on a dev query, the displaced skill's keywords were filled in instead. `task-framing` had failed one of its own scenarios since Phase 1; its keywords were extended and the scenario left as written.
- **Process slip.** One local commit (`4324ffc`, later amended to `c81f5a1` before any push) was made while a test failed, because `make check | tail` hid the exit code. Checks are now run without a pipe that masks the status.
- All other decisions are in the decision log, rows 2.1 to 2.6.

## Next

- **Phase 2 pull request** into `main`, merged with a merge commit after CI passes.
- **Phase 3, Rosetta:** the adapter framework (`detect`, `render`, `install`, `uninstall`, `doctor`, `capabilities`), `export --agent` and `doctor --agent` for each harness, enforcement levels 1 to 3, `AGENTS.md` generated from the declarations and the sprint, a read-only stdlib MCP server, and Python hooks under 150 ms. The canon check gains the adapter render check.
- Owner actions: keep the weighing key offline; the stale remote branches `claude/forge-0.4` and `claude/pharaohs-phase-0` can be deleted on GitHub (this session cannot delete branches).
