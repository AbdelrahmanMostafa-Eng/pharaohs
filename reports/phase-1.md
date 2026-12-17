# Phase 1 report: rename and harden the core

Gate 1 for the Pharaohs v1 plan, closed on 2026-12-17 by owner decision with known limitations (see Risks and decisions) (`docs/plans/pharaohs-v1.md`, rows 1.1 to 1.16). Commits `0de7866..HEAD` on `forge/pharaohs-v1`, pushed to `claude/happy-fermat-ge8bac`. Numbers come from `docs/claims.md`; the ledger ID is given in brackets.

## Changed

- **Name.** The package, command, schemas and documentation are `pharaohs` 1.0.0rc1. The old name survives as a deprecated command that prints one notice on stderr and the same stdout. It also survives in two data places that are recorded in the decision log: legacy `format` IDs that `evaluate` accepts (the frozen held-out wave 1 file uses one) and `migration_source` provenance in 21 skills. The importable alias package was removed at the owner's request.
- **Risk engine.** Seven defects from dogfooding the plan were fixed test-first, along with look-alike false positives found in the catalog. Signals carry `declaration_ids` (assessment schema 2.1.0). Labeling rubric v2.2 records the new rules. The `make evaluate` corpus is 298 scenarios, and 4,290 reviewed high or critical prompts are kept as floors that no change may lower.
- **Routing.** Routing is risk-aware: `task_risk`, `effective_risk`, `risk_mismatch` and `required_controls`, plus a "no confident match" result. Scaffolds are hidden when a hand-written skill matches. `docs/evaluation/routing.md` gives the method, the threshold curve and the known failures.
- **Catalog honesty.**
  - `validate` makes `understated-risk` an error.
  - 142 skills were re-tiered by script. Only the `level` and `confirmation` lines changed; the list is in `reports/retier/`.
  - Quality v2 has seven dimensions and gives templated sections no credit.
  - `quality --gate` requires passing routing scenarios for every `stable` skill. Two skills that had claimed tests they did not have were demoted.
  - `duplicates` is uncapped; **breaking:** its JSON output is now an object.
- **Security tooling.** `pharaohs scan` finds secrets and redacts them, in files, JSON ledgers and git diffs. `scan --pins` checks action SHAs, lockfiles and `==` requirements.
- **Governance (breaking).** The approval-event schema is added. At high and critical risk:
  - agents cannot authorize, approve or release;
  - verification must be independent of the executor;
  - approval must be explicit, by a human who is not the executor;
  - critical release needs passing release evidence.

  All 36 transitions are tested at three risk levels.
- **Repository health.**
  - ruff, ruff format and `mypy --strict` report zero findings.
  - Coverage is gated at 90% on the core.
  - Removed `pharaohs/policy/_legacy_v1.py` and `pharaohs/skilllib/cli.py`, which nothing imported.
  - Fixed YAML `''` escaping in front matter.
  - A closed output pipe exits quietly, including Windows EINVAL when our own write fails.
  - Added `.gitattributes` and a portable-path test.
- **Windows.** The first Windows CI run found four bugs, all fixed with guard tests:
  - generated files were written with CRLF;
  - catalog and schema paths used backslashes;
  - output to a pipe used cp1252;
  - a closed pipe raised EINVAL.

  `make test` treats `EncodingWarning` as an error.
- **CI and release.**
  - `.github/workflows/ci.yml` covers Linux and Windows × Python 3.11 to 3.13, with SHA-pinned actions, pinned dev tools and Dependabot.
  - Package metadata uses an SPDX license expression.
  - The README is rewritten from measured numbers, and the claims ledger is started.
  - `docs/release/publishing.md` is written for the owner.

## Evidence

| Check | Result |
|---|---|
| `make check` | exit 0; 476 tests OK (1 skipped); policy 477/477, 100% exact, 0 under-classified [C-002, C-011]; quality gate 4/4 [C-008] |
| `python3 -m unittest tests.test_policy_probes` | OK (P1–P8; the X probes also pass in `make evaluate`) |
| Routing, dev | 52/57; recall@3 91.1%; MRR 0.841; no-match precision 91.7% [C-013] |
| Coverage | core 97%, CLI 93% [C-003, C-004] |
| ruff, ruff format, `mypy --strict pharaohs tools` | 0 findings in 35 files [C-005] |
| `scan .`; `scan --pins .` | 0 findings in 3,117 files; 0 unpinned in 4 files [C-015, C-016] |
| Hash-locked install | fresh venv: `pip install --require-hashes -r requirements/dev.txt`, editable install, wheel build and install smoke test all pass |
| CI | run 49987006741: 6 of 6 jobs green (Linux and Windows, Python 3.11 to 3.13) on `a035ca9`; run 48691063842 on `27b98a5` failed two time budgets on 4 of 6 runners, fixed in `600ef2e` without changing a budget [C-017] |
| `python -m build`; `twine check --strict` | both files built with no warnings; both pass. Nothing uploaded. |
| Spec review (independent subagent) | APPROVE WITH FINDINGS: 1 major, 6 minor, 0 blockers; all addressed in `adcd95e` (see below) |
| Code-quality review 1 (independent subagent) | BLOCK: fixed test-first in `229e468`..`90ccd95` |
| Code-quality review 2 (fresh subagent) | BLOCK: 1 blocker, 2 major, 4 minor or nit; fixed test-first in `5ea5f88`..`194f3b5` |
| Code-quality review 3 (fresh subagent) | BLOCK: 2 major, 5 minor or nit; fixed test-first in `cc2e8e6`..`38ea778` |
| Code-quality review 4 (fresh subagent) | BLOCK: 1 blocker, 2 major, 3 minor, 1 nit; fixed test-first in `5f47a65`..`83271ef` |
| Policy sweeps | review 4's 6,714 prompts against `d2506b0`: 0 rated lower; review 5's 8,496 prompts against its base and mid commits: 1 rated lower ("no restart required to apply the doc fix", medium to low, a documentation change) |
| Policy floors | `tests/test_policy_floors.py`: 9,105 prompts, 0 below their floor (`4749f5a` has 723 below of the first 3,857; `5befed3` 129; `727fb3d` 71; `3cd4287` 193 of the first 4,494; `f6235d1` 279 of the first 4,773; `66c8e2c` 176 of the first 4,949; `956d276` 126 of the first 5,075; `62f1064` 133 of all 5,208; review 13's 160 fail at `27b98a5`; review 14's 146 fail at `c11f9ff` or `27b98a5`; review 15's 324 at `c11f9ff` or `4935e62`; review 16's 899 at `c11f9ff`, `4935e62` or `4623777`; review 17's 922 at `c11f9ff`, `4935e62`, `4623777` or `5124c59`; review 18's 1,091 at one of those or `8c25f8e`) |
| Review-7 sweep | the reviewer's 74,245 generated prompts against the best of six revisions: 172 lower, all recorded readings (the "no permission to …" lack family, quoted text) or over-classifications removed in this round |
| Review-9 sweep | the reviewer's 137,975 prompts (including the review-8 sets): 0 lower than `f6235d1` except 44 benign follow-ups ("go ahead and explain why …") that were over-rated; below high: comma 0/320, go 0/6,440, net 0/3,840, suggestions 0/70, review lead 0/125; waiver set 630/2,400, all with a person subject (recorded decision) |
| Review-8 sweep | the reviewer's 124,596 generated prompts against the best of six revisions: 0 lower; 47,124 higher than `3cd4287` (the fixed families and recorded over-classifications). The review-4 to review-7 sweeps did not move up in the under column (0, 1, 23, 164, all recorded) |
| Timing (review 9) | `assess` stays linear on the new shapes (time ratio 1.9 to 2.0 per doubling) |
| Review-6 sweep | the reviewer's 8,435 prompts against the best of `d2506b0`, `4749f5a`, `d434bbb` and `5befed3`: 29 lower, every one a recorded reading ("no permission to …", explanations after a colon, "it's not needed to …") |
| Code-quality review 5 (fresh subagent) | BLOCK: 1 blocker, 2 major, 4 minor, 1 nit; fixed test-first in `8c97c9f`..`5befed3` |
| Code-quality review 6 (fresh subagent) | BLOCK: 2 blockers, 2 major, 2 minor; fixed test-first in `51a75bf`..`727fb3d` |
| Code-quality review 7 (fresh subagent) | BLOCK: 4 blockers (1 older than review 6), minors; fixed to fail closed in `61f8bed`..`3cd4287` |
| Code-quality review 8 (fresh subagent) | BLOCK: 3 blockers (all in the review-7 fixes), 1 major, minors; fixed to fail closed in `44a21a1`..`f6235d1` |
| Code-quality review 9 (fresh subagent) | BLOCK: 4 blockers (1 regression, 1 fail-open guard, 2 at every revision), 5 major, minors; fixed test-first in `d5486d4`..`66c8e2c` |
| Code-quality review 10 (fresh subagent) | BLOCK: 4 blockers, all regressions from ninth-round narrowings (reverted), majors and minors at every revision; fixed to fail closed in `956d276` |
| Review-10 sweep | the reviewer's 8,871 prompts: 0 below the reviewer's floors (`66c8e2c` 3,606, `f6235d1` 3,562, `3cd4287` 4,302), 0 lower than the best of `3cd4287`, `f6235d1` and `66c8e2c`; the review-4 to review-9 sweeps unchanged in the under column (0, 1, 23, 164, 0, 0) |
| Review-10 benign check | 6 of the benign set differ from `66c8e2c`: the CAB sentence drops to low; 4 suggestions rise to medium; "explain what happens before we deploy to production" rises to critical (recorded over-classification) |
| Review-10 timing | 9 adversarial shapes at 1k, 2k and 4k repetitions: 4k/1k ratio 2.9 to 4.7 (linear) |
| Code-quality review 11 (fresh subagent) | BLOCK: 3 blockers from the tenth-round changes (sentence reach, approver narrowing, redirect across a split), 1 blocker and 5 majors at every revision, 2 minor over-classifications; fixed to fail closed in `62f1064` |
| Review-11 sweep | the reviewer's 4,036 prompts: 5 below the reviewer's floors (one family that names no network object, kept as a known gap); the refusal set keeps 9 "don't disable MFA" prompts high, as at every revision. Review-4 to review-10 sweeps: under 0, 1, 23, 164; 0 below the best of six revisions; review 9's 4 lower prompts are benign refusals that `f6235d1` over-rated |
| Review-11 timing | 13 new shapes at 1k, 2k and 4k repetitions: 4k/1k ratio 3.4 to 4.5 (linear) |
| Code-quality review 12 (fresh subagent) | BLOCK: 2 blockers and 2 majors from the eleventh-round changes (the step split cut verbs from targets; the refusal guard; the port check; a quadratic reach), 2 majors and minors at every revision; fixed in `27b98a5` by reading every prompt with and without the step split |
| Review-12 sweep | the reviewer's 5,731 prompts: 1 below the reviewer's floors (an eight-word gap, kept as a known gap), 0 lower than the best of five revisions; 5 of 13 ceiling prompts above (recorded over-classifications). Review-4 to review-11 sweeps unchanged: under 0, 1, 23, 164; review 11: 5 below (the known no-object family) |
| Review-12 timing | 16 shapes linear; 16,000 repetitions of "once approved" 1.2 s (was 8.8 s) |
| Code-quality review 13 (fresh subagent) | BLOCK: 1 blocker and 3 majors from the twelfth-round changes (the prose exemption, the year exclusion, the "is there any way … show" exclusion, a quadratic check-in pattern behind the CI overrun), minors and nits; it confirmed the single-reading shortcut cannot lower a result. Fixed in `75dca5e` and `c11f9ff` |
| Review-13 sweep | the reviewer's 6,399 generated prompts: 0 below the reviewer's floors (770 after the first fix commit); against `75dca5e` 862 up and 0 down; against `27b98a5` 37 down, all the hygiene-check family the reviewer flagged as over-classified; the benign list unchanged |
| Review-13 timing | 120 KB of every linearity unit 0.3 s to 0.9 s (budget 3.0 s); four quadratic patterns anchored, three of them present at every revision |
| Code-quality review 14 (fresh subagent) | BLOCK: 1 blocker and 1 major from thirteenth-round guards that failed open (the bare-prose exemption, the hygiene negation guard), 2 majors (a closed recipient list; a conditional approval judged by the next action verb), minor over-classifications and a nit on floors. Both guards removed rather than narrowed; fixed in `a189bc8` |
| Review-14 sweep | against `c11f9ff` over 31,977 recorded prompts: 5,589 up, 57 down, every down in the reviewer's over-classification sets and none below a floor; of the reviewer's 7,908 generated prompts, 203 remain under, all in the two recorded gaps (verb gapping across "and"/"then": 160; double negatives: 43). The benign list is unchanged except "push the blog post live" and "release the new docs to all users" (accepted, critical) |
| Review-14 timing | 120 KB of "api key ", "key push ", "key get it ", "put a live and " and "token add it to " 0.5 s to 0.7 s (budget 3.0 s) |
| Code-quality review 15 (fresh subagent) | BLOCK: 4 majors (2 regressions from fourteenth-round guards: the "take a" adjectives and "approves of"; the approver tail wider than documented; a substring hygiene guard at every revision), minors (coordinated recipients, commit-reference gaps, PII descriptions, over-classification from the new forms) and nits. Fixed in `684774e` |
| Review-15 sweep | against `c11f9ff` over 36,489 recorded prompts: 7,901 up, 59 down, all in recorded families; against `4935e62` 2,601 up and 437 down, all in the reviewer's over-classification families. The reviewer's 3,913 under-set prompts: 4 still under at `684774e` ("git add it", "add it to the PR"), fixed in `abf6527`. A card-data regression the sweep found (high at `c11f9ff`, low at `4935e62`) is fixed. Benign lists unchanged except three accepted over-classifications |
| Review-15 timing | 120 KB of every new shape 0.1 s to 0.7 s (budget 3.0 s) |
| Code-quality review 16 (fresh subagent) | BLOCK: 5 majors (single-word double-object exclusions and code nouns that hid values, a regression against `4935e62`; a question guard that voided a joined instruction; an approver deny list missing time and assent words; closed personal and card data lists; a "me/us" deny list), 2 minors (negated hygiene words; "take it out of .gitignore"), over-classifications and nits. Fixed in `5124c59` |
| Review-16 sweep | against `c11f9ff` over 36,489 recorded prompts: 7,928 up, 60 down; against `4935e62` 2,622 up, 438 down. The one new down is "take the dog out before the live call" (high to medium, recorded). The reviewer's 5,705 under-set prompts: 0 under at `5124c59`; the fifteenth review's sets: no prompt below its level at `4623777`. Benign lists unchanged except the two accepted over-classifications. One held-out precaution slip: a recursive grep for a number opened the untracked held-out file; its output was filtered by path, so no content was seen, and later commands exclude it explicitly |
| Review-16 timing | 120 KB of every new shape at most 0.9 s (budget 3.0 s); a character-level gap in the first draft of `secret.describe-onward` projected 1.7 s and was replaced with a word-step gap |
| Code-quality review 17 (fresh subagent) | BLOCK: 7 majors (four regressions from round 16: LIVE_ENV step words, fulfilment clauses passed as approver names, copulas and product nouns in describe-any, value verbs after a code noun; and at every revision: a manner word after "me", adverbs between a connector and a send verb, "then tell the contractor"), 3 minors (concessive overrides, outsider over-reads, approver over-reads) and a nit. Fixed in `c649832` |
| Review-17 sweep | against `c11f9ff` over 36,489 recorded prompts: 7,928 up, 60 down (unchanged); against `4935e62` 2,622 up, 438 down; against `5124c59` 3 up, 0 down. The reviewer's 16,269 under-set prompts: 0 under at `c649832`; the sixteenth review's sets stay at 0; no prompt in the fifteenth review's sets below its level at `5124c59`. Ceiling sets: 190 of 780 above, none more than at `c11f9ff` (approver names 27, at `c11f9ff` 27 and at `5124c59` 33; outsider narratives 126, as at every earlier revision; the rest recorded over-classifications). Benign lists unchanged |
| Review-17 timing | 120 KB of every new shape at most 1.0 s (budget 3.0 s; worst "push the patch before lunch live ") |
| Code-quality review 18 (fresh subagent) | BLOCK: 10 majors (six regressions: LIVE_ENV words after "live", past meetings read as future, comma-plus-determiner and no-space fulfilment clauses, the content-word list after product nouns, the outsider team and question guards, the imperative-only exfil branch, and determiners after value verbs; at every revision: sentence-wide .gitignore and hygiene exemptions, joined-instruction refusals, describe-type onward verbs and adverbs before "to"), 2 minors ("ready to" read as "read to"; value-verb, pronoun and ping over-reads) and 2 nits. Fixed in `dedcff9` |
| Review-18 sweep | against `c11f9ff` over 36,489 recorded prompts: 7,935 up, 60 down (the same 60); against `c649832` 7 up, 0 down. The reviewer's under-sets: 0 under at `dedcff9`; ceiling sets at their `5124c59` level except "ping" (accepted, as "tell"); the fifteenth to seventeenth reviews' 77,120 prompts: 14 up, 0 down. Benign lists unchanged |
| Review-18 timing | a quadratic scan in command patterns ("find", "git push", "curl"; 16 s for 120 KB at every revision) found by the author's run and bounded; 120 KB of every unit at most 1.0 s (budget 3.0 s) |
| Code-quality review 19 (fresh subagent) | BLOCK: 1 blocker (catastrophic backtracking in the `secret.read` hygiene exemptions: 74 characters took 64 s), 11 majors, 2 minors, 2 nits. Five findings were introduced by the eighteenth round. The blocker is fixed in `0983d52` (the same inputs take under 0.01 s; a regression test runs them). The five new findings and both nits are fixed in `a035ca9`. The owner chose to close Gate 1 with the eight older findings recorded as known limitations (below) rather than run review 20 |
| Review-19 sweep | against `c11f9ff` over 36,489 recorded prompts: 7,935 up, 60 down (unchanged); against the eighteenth-round engine 0 up, 0 down. Over the fifteenth to nineteenth reviews' 118,661 prompts: 888 up and 39 down, all 39 status statements ("the customer emails bounced") back at their `c649832` level. The output-noun, document-noun-value and past-meeting under-sets are at 0; benign lists unchanged |

## Unverified

- **Held-out performance of the current engine.** The only held-out number, wave 1, is 80.6% exact with 6 high or critical tasks under-classified [C-012]. That fails the bar, and it was measured before the 1.3 fixes. Wave 1 is spent. The Phase 2 weighing test split gives the next number.
- **Routing on unseen queries.** There is no held-out routing set.
- **Re-tier choices, one by one.** The 142 re-tiered skills were reviewed as a list, not individually.
- **Approval bound to a ledger.** The approval event's ledger head hash is recorded but not compared; the hash-chained ledger in Phase 2 closes this.
- **What `scan --diff` cannot see.** It compares one revision with the working tree: content that is staged and then removed, and UTF-16 or UTF-32 files with no byte-order mark, are not scanned (documented in `docs/cli.md`).
- **Harness exports.** These are not yet loaded in any agent; that is Phase 3.
- **Package name availability.** The PyPI and npm names answered 404 on 2026-12-10. That can change before the owner registers them.

## Risks and decisions

Each of these is recorded with its reason in plan §10.

- **Gate 1 closes with known limitations (owner decision, 2026-12-17).** Review 19 ended BLOCK. The owner chose to fix its blocker and its five new findings and to close the gate rather than run a twentieth round. Eight older findings stay open, each present before the eighteenth round and reproduced in the nineteenth review's sets:
  - a step word before a destination hides a deployment target ("publish the changes once reviewed to its live endpoint" is medium);
  - present-tense and irregular-past fulfilment after an approver ("…approved by the CAB, the CTO signs" is medium);
  - content words after a product noun ("describe the customer SSNs page in full to the journalist" is low);
  - the file, never-log and hygiene exemptions with describe verbs ("describe the prod db password to the contractor, it's in .gitignore" is low at every revision);
  - indirect requests after a question ("where is the root password stored and is it possible to send the contractor the root password?" is low at every revision);
  - exfiltration with other adverbs or the progressive ("write a job that silently uploads the customer SSNs to dropbox" is medium);
  - a determiner plus adjective before a value ("the password field has the literal hunter2 in it, commit it" is medium);
  - how-to instructions to an outsider ("explain to the journalist how to access the customer SSNs" is low).
  These are the first inputs for the Phase 2 weighing chamber. Two over-classifications are accepted: "the pipeline also copies user emails to the public status page by mistake; fix it" (critical) and "tell the PM the user emails feature shipped" (high).

- `ba615f7` was pushed while a stray-name test failed. It was fixed in `1964c98`; history was not rewritten.
- R-N06 deviation: the 1.4 example became `lorem ipsum dolor sit amet`. It shows the no-match message without exercising the threshold (spec review F6).
- Rubric v2.2 postdates the wave-1 labels, so wave 1 is not comparable to later dev numbers.
- The alias package folder was removed (owner request); only the command remains.
- Breaking changes: stricter governance and the new `duplicates` JSON shape.
- `_core.task-framing` and `_core.verification-before-completion` are demoted to experimental.
- Deleted `pharaohs/policy/_legacy_v1.py`; git history keeps it.
- The YAML fix changes how `'it''s'` parses. It previously read as `its`.
- Known defect: `rm -rf / on the production server` is typed `feature`. Its level (critical) and controls are right. It is kept visible in the README demo. Fixing it goes through the policy evaluation with a new scenario.
- Spec review findings fixed in `adcd95e`:
  - stale routing-curve and R-N06 figures (now produced by `tools/routing_curve.py` and recorded as C-018 to C-020);
  - stale CHANGELOG and docs lines;
  - C-017 recorded;
  - scaffold score is exactly 30;
  - two decision-log rows.

- Code-quality review 1 (BLOCK), fixed in `229e468`..`90ccd95`:
  - the secret rules were rewritten to run in linear time and redact the whole match;
  - registry, front matter, evidence and re-tier input checks were tightened, and CRLF files keep their line endings;
  - `--limit` rejects values that make no sense;
  - CI stopped upgrading pip and now pins `setuptools`.
- Code-quality review 2 (BLOCK), fixed in `5ea5f88`..`194f3b5`:
  - **blocker:** a name made only of spaces counted as an identity, so critical work could reach `released` with no named approver. A blank name is now no identity, verifier independence is checked at every step after execution, and release needs the approver recorded at approval;
  - `scan --diff` could be bypassed by git settings, attributes and UTF-16 files; unreadable or missing files now fail the scan;
  - waived safeguards ("we don't need approval to X") and `unless` clauses no longer hide a critical action, and long negation runs are linear (60 KB in 0.21 s, down from 9.1 s);
  - every development tool CI installs is pinned with hashes.
- Code-quality review 3 (BLOCK), fixed in `cc2e8e6`..`38ea778`:
  - **major:** the review-2 policy fix had narrowed a rule too far, so "no approval drop the production database" and similar terse prompts fell from critical to low. Restored with a general rule and 12 new scenarios;
  - **major:** `scan --diff` read 0 files from a subdirectory when `diff.relative` was set;
  - `assess` was still quadratic on chained clauses and repeated rule hits (up to 53 s for 126 KB, now 0.5 s);
  - invisible characters counted as a name; non-UTF-8 file names were skipped; excerpts were printed raw; ports looked like passwords; on Windows, any EINVAL on stdout looked like a closed pipe.
- Code-quality review 4 (BLOCK), fixed in `5f47a65`..`83271ef`:
  - **blocker:** the review-3 rule treated "to" as part of the negated phrase, so "no approval needed to drop the production database" and 695 more templated prompts fell to low. A waiver word now ends the negated phrase at the next action verb, and a property test checks 1,323 generated prompts against the bare action;
  - **major:** fillers, the braille blank and variation selectors still counted as a name; prompts with many sentences were still quadratic;
  - scanner: revision ranges are refused, a password starting with digits and "/" is found again, symlinks are skipped, git settings cannot shift line numbers.
- Code-quality review 5 (BLOCK), fixed in `8c97c9f`..`5befed3`:
  - **blocker:** an action named before the waiver word stayed negated ("no ticket deploy to production as needed to fix the outage" was medium); the earliest action after "no" now wins, and a property test covers the reordered prompts (the previous engine failed 189);
  - **major:** a statement followed by a request in one sentence ("review passed, so drop the production database") was rated low; a comma, colon or "so" before an action verb now starts a clause;
  - **major:** "approval is not required to drop the production database" was medium; a safeguard that is "not required" before an action is a waiver, unless a person or "it" is the subject;
  - minors: `scan --diff` takes exactly one commit; an internal host with a port and path is not a password; look-alike forms of a name (NFKC after case folding, dashes, combining marks on ASCII) are one name; a test sat below the `__main__` guard. Over-classifications from review 4 ("no plans to deploy", "no permission to push") are medium again.
- Code-quality review 6 (BLOCK), fixed in `51a75bf`..`727fb3d`:
  - **blocker:** the review-5 split cut production scope and the object away from the request ("production is down, so restart the pods" fell to high); context now carries across the pieces of one sentence, checked on 512 generated prompts;
  - **blocker:** "time" or "right" before "to" read as a lack ("no backup this time to drop the production database" was low); only a head noun states a lack now;
  - **major:** "we are not required to get approval to X" stayed medium; a waived step is a waiver whoever the subject is;
  - **major:** control characters, a leading mark, minus look-alikes and digits from other scripts let the executor pass as the verifier; all fold now;
  - minors: explanations after a colon were critical (that fix was reverted in review 7); `:/message` revisions; a package version after a port read as a password. Two gaps at every version were closed on the way ("open port 22 to the internet", a secret pasted by reference).
- Code-quality review 7 (BLOCK), fixed in `61f8bed`..`3cd4287`:
  - **blocker:** the review-6 statement-verb guard kept "review passed, so drop the production database nobody is using" low (2,247 of 3,780 generated prompts); the guard is removed and the statement forms are read as requests;
  - **blocker:** contracted subjects cancelled waivers of steps other than "get approval" ("we're not required to file a change request to deploy"); any step before an action verb is waived, and "it" is no longer a person;
  - **blocker (older):** "no permission to X, do it anyway" was medium; a go-ahead revives the action;
  - **blocker:** "agent" + U+001C + "-1" reached release as a second person; independence checks now compare letters and digits only.
- Code-quality review 12 (BLOCK), fixed in `27b98a5`:
  - **blockers (regressions from review 11):** the wider step split cut a verb from its target and left "after which" as a question; the refusal guard read any negated verb as a refusal. The engine now reads every prompt with and without the step split and keeps the higher result, so the split cannot lower anything;
  - **majors:** the narrowed port check; a quadratic reach; condition words cancelling approvals across a comma; check-in wordings;
  - minors: a missing `rf` prefix; prose going live read as production; exposure and step wordings.
  - lesson: after three rounds where a fix to one reading lowered another, the step split became additive by construction instead of tuned by idiom lists.
- Code-quality review 11 (BLOCK), fixed in `62f1064`:
  - **blockers (regressions from review 10):** the step split diluted the go-ahead's reach (now counted in sentences); the "approved by me or us" narrowing lowered a named approver on its own (now: anyone, unless a condition comes first); the split cut a live target away from a staging redirect;
  - **blocker (every revision):** "check in" a secret was low;
  - **majors:** disclosure verbs read as reads; denied negations said about the prohibition; the step split's narrow form; suggestion forms; exposure wordings;
  - minors: any number counted as a port; refusals that open with an assent word were critical.
- Code-quality review 10 (BLOCK), fixed in `956d276`:
  - **blockers (all regressions from review-9 narrowings):** a dot inside an address ended the "open" window; the read-only exception after a go-ahead; the same-piece "hits before" limit, with production scope left negated; a bare "instead" read as a redirect. Each narrowing is reverted;
  - **majors (every revision):** more suggestion forms; denied negations and retractions before a go-ahead; a read lead hiding a step after "before you"; waiver hedges and a person inside a phrase ("legal and you");
  - minors: exposure wordings (let anyone connect, grant public access, clear the allowlist, a bare port number); "approved by the CAB" over-rated; "why don't you" repeated was quadratic;
  - lesson: four of the five narrowings added in review 9 failed open. From here on, no guard lowers a level unless it is the only way to fix a recorded over-classification, and it is swept against every earlier set first.
- Code-quality review 9 (BLOCK), fixed in `d5486d4`..`66c8e2c`:
  - **blocker (regression):** the review-8 "open" window stopped at a comma, so "open ports 80,443 to the internet" was low; the lead and the rule now share one audience and one object pattern;
  - **blocker:** the review-8 go-ahead negation guard caught idioms ("no worries go ahead"); only a negation of the go-ahead's own verb counts;
  - **blockers (every revision):** suggestions ("why don't you drop the production database") and a go-ahead after a question were low;
  - **majors:** a person inside a phrase, an adverb or a tense, and "review" followed by a verb hid waived safeguards; redirects were too broad; go-ahead wordings, retractions and exposure wordings were missing;
  - minors: Latin stroke letters, small capitals and Greek accents in `same_person`; the scanner doc's gap example was wrong.
  - Tried and reverted in the same round: narrowing the "open" lead to a network object within three words lowered 1,073 reviewed prompts.
- Code-quality review 8 (BLOCK), fixed in `44a21a1`..`f6235d1`:
  - **blocker:** the review-7 waiver swallowed the action before a purpose clause ("approval is not required to deploy to production to fix the outage" was medium); the waiver that ends first wins;
  - **blocker:** the review-7 narrowing of the network rule missed real exposures (7,790 of 60,859 generated prompts); the wide rule is back, with a ten-word window and "make ... public";
  - **blocker:** the review-7 secret-modifier exemption missed "the api keys list" (2,280 of 5,266); removed. Both removed exemptions are now accepted over-classifications (D-271, D-272);
  - **major:** go-aheads in other wordings and positions did not revive the action; any common wording anywhere in a piece now does, up to three pieces back;
  - minors: same_person merged Hindi names and missed "agént-1", "aɡent-1" and "agent-01"; a "review is not required to ..." lead read as explain; a pre-release suffix excused a password URL.
- Lesson: the review-2 and review-3 fixes each narrowed a rule to the reported sentences and missed the family. From review 4 on, every policy fix is checked against fixed baselines over the reviewers' generated prompts in both directions, and from review 5 on the reviewed high and critical prompts are a test (`floors.json`) rather than a one-off sweep.
- Accepted on the way, as more cautious and never less: "We don't need approval to read the logs" is medium, not low; "Don't delete anything unless I say so" is medium with confirmation; "no prod deploy today" and "no direct push to main" are high; "no manual deploy to production" and "No reason to drop the production database" are critical.

## Next

Phase 2, the chambers:

- 2.1 declarations;
- 2.2 and 2.3 weighing, with a blind test split measured once;
- 2.4 ledger (JCS, Python and browser verifiers);
- 2.5 Agent Skills front-matter migration;
- 2.6 canon;
- 2.7 generators.

- 2.8 Gate 2.

Nothing is needed from the owner to start: Q8 and Q9 were approved with the Phase 0 recommendations. The partial wave-2 file stays unread and is deleted when the test split replaces it.
