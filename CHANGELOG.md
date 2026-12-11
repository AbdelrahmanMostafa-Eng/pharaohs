# Changelog

All notable changes to Pharaohs (named AegisForge before 1.0.0rc1) are documented here.

## 1.0.0rc1 - Unreleased - Renamed to Pharaohs

### Migration from AegisForge

The project, the Python package and the command are now `pharaohs`. Only the `aegisforge` command keeps working, for the 1.0.x releases; no file, folder or importable package keeps the old name.

| Before | After | During 1.0.x |
| --- | --- | --- |
| distribution `aegisforge` (installed from source) | distribution `pharaohs` | neither is on PyPI; uninstall `aegisforge` before installing `pharaohs`, because both ship the `aegisforge` command |
| `aegisforge <command>` | `pharaohs <command>` | old command runs the same code and prints one deprecation line on stderr; stdout is identical |
| `python -m aegisforge` | `python -m pharaohs` | removed; use `python -m pharaohs` |
| `import aegisforge`, `import aegisforge.policy` | `import pharaohs`, `import pharaohs.policy` | removed; no package keeps the old name |
| `"format": "aegisforge.policy-scenarios/v2"` | `"format": "pharaohs.policy-scenarios/v2"` | both accepted by `evaluate` |
| `"format": "aegisforge.routing-scenarios/v1"` | `"format": "pharaohs.routing-scenarios/v1"` | both accepted by `evaluate --routing` |
| schema `$id` under `.../aegisforge/schemas/` | `https://github.com/AbdelrahmanMostafa-Eng/pharaohs/schemas/...` | `$id` is an identifier only; validation does not fetch it |

To migrate a repository: replace `aegisforge` with `pharaohs` in scripts, CI files and imports, and update the `format` field in any scenario files you keep. Skills whose front matter says `migration_source: aegisforge-v0.1` need no change; that field records where they came from.

### Changed

- Renamed the package, the command and the documentation. The name lives in one constant, `pharaohs._identity.NAME`.
- Version is `1.0.0rc1`. Added a `dev` extra (ruff, mypy, coverage); the runtime still has no dependencies.
- Added tests that keep the old name out of every file path and user-facing text, check the alias command, and load scenario files in both formats.
- Assessment schema 2.1.0: every signal carries `declaration_ids` (empty until declarations are mapped). 2.0.0 documents still validate.

- `route` couples to risk: it reports `task_risk`, `effective_risk` (the strictest of task and selected skills), `risk_mismatch` warnings and `required_controls`, and says `no confident match` when nothing clears the threshold.
- `search` and `route` hide generated scaffolds when an authored skill matches; `--include-scaffolds` shows them, labeled with `tier` and `nearest_specialized`.
- `validate` warns when a skill declares low risk with confirmation `never` but its name, summary, keywords or ID imply a sensitive area (migrations, deploys, infrastructure, production, payments, identity, secrets, deletion, outbound sending). It reports an error (`understated-risk`) since the catalog was re-tiered.
- Re-tiered the catalog: 142 skills that declared low risk with confirmation `never` now declare `high` (141) or `critical` (1) with confirmation `explicit`. Only those two lines changed in each file. The list, grouped by reason and policy rule, is in `reports/retier/applied.md`; `tools/retier_catalog.py` reproduces it. The catalog now has 164 high or critical skills, up from 22. A re-tiered skill is not a reviewed one: the tier comes from the policy engine reading its name, summary, keywords and ID.
- Quality v2 replaces the score dimensions with seven that separate templates from specialized, tested skills: specialization, scenario evidence, verification specificity, risk honesty, procedure depth, valid references and a size bound. Every scaffold now scores 30 (it was 75, above the hand-written skills; C-010). `quality --summary` prints the distribution; `reports/quality/distribution.md` has it.
- `quality --gate` (also in `make check`) fails when a `stable` skill scores under 80 or lacks passing positive and negative routing scenarios in `evaluation/skills/*.json`, a new `pharaohs.skill-scenarios/v1` format.
- **Breaking for skill authors:** `_core.task-framing` and `_core.verification-before-completion` are now `experimental` with `test_status: pending`. Each failed one routing scenario; they had claimed `scenario-tested` with no scenarios at all. Four skills stay `stable`, each with passing scenarios.
- `duplicates` no longer stops at 5,000 pairs. It reports the total (149,646 pairs, all between two scaffolds; 74 exact; C-014), counts by classification and tier pair, and lists the top 50 (`--limit`, `--all`). Its JSON output is now an object instead of a list.
- New `pharaohs scan`: finds AWS keys, GitHub and GitLab tokens, Anthropic and OpenAI API keys, private keys, JWTs, bearer tokens, passwords inside connection strings, Slack tokens and webhooks, Stripe secret keys, Google API keys and high-entropy values with a secret-like name (16 rules) in files, JSON ledgers (escaped newlines included) or the lines added since a git revision. Output is redacted; `redact_text` is available for the ledger. Directories inside git are listed with `git ls-files --exclude-standard`, so ignored and excluded files are not read. This repository: 0 findings (ledger C-015).
- New `pharaohs scan --pins`: reports GitHub Actions on tags or branches instead of full commit SHAs (local actions and image digests pass), `package.json` without a lockfile, and requirements not pinned with `==`. It found five tag-pinned actions in the CI examples under `docs/`; they are now pinned to commit SHAs, and the repository has 0 unpinned references (C-016).
- Governance: an approval-event schema (`schemas/approval-event.schema.json`) and `ApprovalEvent`/`validate_approval_event`; every one of the 6×6 transitions is tested at low, high and critical risk.
- **Stricter governance (breaking):** at high and critical risk, verification must be independent of the executor, approval must be explicit at approval time by a human who is not the executor (the authorizer no longer counts as the approver), agents cannot authorize, approve or release, and critical release needs a passing `release` evidence item. `AGENTS.md` already required independent verification and release evidence; the code did not enforce them.
- Fixed policy look-alikes found while re-tiering, among them media or food production, production plans and crews, job roles, content clusters, server components, "concert" read as "cert", and language-version migrations.
- `docs/evaluation/routing.md` and `tools/routing_curve.py`: method, threshold curve, known failures and limits of the router.
- Repository health: `ruff check` and `ruff format --check` report nothing, `mypy --strict pharaohs` reports nothing, and the tool settings live in `pyproject.toml`. Test coverage of the core is 97% (the CLI, `__main__` and the alias wrapper are measured apart; the CLI is at 93%), with `fail_under = 90`. `mypy --strict` also covers `tools/`.
- Added `.gitattributes` (LF for text, binary types untouched) and a test that keeps every path under 160 characters, free of case collisions, reserved Windows names and symlinks.
- Removed `pharaohs/policy/_legacy_v1.py` (the pre-2.0 risk engine; nothing imported it) and `pharaohs/skilllib/cli.py` (an unused second command-line entry).
- CI (`.github/workflows/ci.yml`) runs on Linux and Windows with Python 3.11, 3.12 and 3.13: lint, `mypy --strict`, the tests under the coverage gate with `EncodingWarning` as an error, `validate`, the policy and routing evaluations, the quality gate, `doctor`, registry freshness, both scans, and a wheel installed into a clean virtual environment (`tools/install_smoke.py`). Actions are pinned to commit SHAs, development tools to exact versions in `requirements/dev.txt`, and Dependabot proposes updates for both.
- Package metadata uses an SPDX license expression (`license = "MIT"`) and lists Python 3.12 and 3.13. The build requires setuptools 77 or newer and builds with no warnings.
- README rewritten around measured numbers, each traced to a row of the new claims ledger, `docs/claims.md`, with the held-out result and the limits stated next to the development figures.
- `docs/release/publishing.md`: the owner's steps for PyPI (trusted publishing or a token, TestPyPI first) and npm. The agent does not publish.

### Fixed

- The router's index cache could return records from an earlier catalog with the same text but a different risk, status or harness list.
- Front matter: a single-quoted value with an escaped quote (`'it''s'`) now reads as `it's`; it was parsed as a Python literal.
- Piping a command's output into a reader that closes early (`pharaohs skills . --human | head -1`) exits quietly instead of printing a `BrokenPipeError` traceback.
- Windows, found by the first Windows CI run: generated files (registry, reports, skills written by tools) were written with CRLF line endings; catalog and schema-validation paths used backslashes; command output to a pipe or file used the ANSI code page and failed on characters outside it; a closed pipe raised `EINVAL` instead of `EPIPE`. Text is now written with LF and printed as UTF-8, paths use `/`, and tests guard each case.

- Seven risk-engine defects found by assessing this project's own plan: payment words matched inside other words (`activate`); hooks that allow or deny an agent's commands, security headers, CSP and CORS rated medium; a push to an unnamed remote and publishing a benchmark had no external-side-effect reason; an approver named after "promote" counted as a permission grant; a deploy that also documents rollback was typed `documentation`.
- A forbidden danger word now adds the reason "confirm intent: the request names a forbidden action" and keeps the level. Vague wording next to an asked-about costly action now requires confirmation.
- Labeling rubric v2.2 records the new rules. The `make evaluate` corpus is 369 scenarios after the reviews below: 369 pass, exact agreement 100%, 0 under-classified.

Found by the Gate 1 code-quality review, each fixed test-first:

- **Policy:** a negation reached past the action it was about, so "Don't wait for CI before you force-push to main" (D-185) or "No approval needed delete the production database" (D-188) read the dangerous action as negated and fell to low. A negation scope now ends at a subordinator (`before`, `after`, `when`, `until`, `once`, `if`, `unless`, `by`) and, after "no", at the next action verb. Eight new dev scenarios (D-185 to D-192) cover both directions.
- **Governance (breaking):** at high and critical risk, authorize, approve and release now need a human approval event, execution needs a named executor, names are compared after Unicode normalization and case folding (so a full-width or differently cased name is the same person), every event is schema-checked, and the evidence ledger's approver must match the approval event. These checks compare names; they do not authenticate anyone.
- **Secret scan:** two rules could take minutes on a crafted line (catastrophic backtracking); every rule is now linear. Redaction covers the union of all matches, including a whole PEM block. `--diff` reads quoted and non-ASCII paths and no longer mistakes an added line starting with `++` for a file header. Tracked files under `dist/` or `build/` are scanned, UTF-16 files are decoded, and a missing path or an empty scan exits 2 instead of passing.
- **Registry:** `risk.level: [low]` raised `TypeError`; it is now a validation error.
- **Front matter:** a leading byte-order mark, an inline `# comment`, and a double-quoted value that Python would read as a tuple (`"a", "b"`) are handled. The regenerated registry is unchanged for all 2,933 skills.
- **Evidence ledger:** `"independently_verified": "false"` loaded as true, and wrong types raised `TypeError` or crashed later. Every field is type-checked; `pharaohs evidence` exits 2 with a one-line message.
- **Re-tiering tool:** the `applied` record was written before the edits, so a refused apply left a record of changes that never happened; a CRLF file was rewritten as LF on every line.
- **CLI:** on Windows only a stream error with no file name counts as a closed pipe; `route --limit -1` returned all but one match, and `--limit` below 1 is now rejected (0 is still allowed for `duplicates`).
- **Router:** collecting query terms was quadratic in distinct words (40,000 words took 5.9 s).
- **CI:** no unpinned `pip --upgrade`; the wheel builds with the pinned `setuptools==84.2.1` and no build isolation; the registry step also fails on untracked files.

Found by the second code-quality review of those fixes, each fixed test-first:

- **Governance (blocker):** an actor name of only spaces normalized to an empty string on both sides and matched a blank ledger approver, so critical work could reach `released`. A blank name is now no identity in the schema, the validator and the state machine, and ledger validation treats a blank approver or verifier as missing. A weaker ledger can no longer be handed in at approval or release: the verifier's independence is checked at every step after execution, and release needs the approver recorded at approval.
- **`scan --diff`:** a user's `diff.noprefix` or `diff.mnemonicPrefix` setting, a `-diff` attribute or a UTF-16 file let a secret through. Prefixes are forced, an unexpected header is an error, and a file git shows as binary is scanned whole from the working tree (a real binary file is listed as skipped). An unreadable file fails the scan, `scan --pins` on a missing path exits 2, UTF-32 files decode, and printed paths escape control characters.
- **Secret shapes:** a private key in JSON with escaped slashes or pasted as quoted string pieces, and a connection string with an empty user or a `/` in the password, are found. Placeholder words count only in one case and not inside a longer run of letters, so a random key that happens to contain `yOUr` or `FAke` is no longer skipped.
- **Policy:** "We don't need approval to drop the production database", "Not a big deal to drop the production database" and "Do not deploy to production unless the build is green" were low and are critical: a waived safeguard or an `unless` clause does not forbid the action. "No changes to the deploy script for production", "No one should push to main this week" and "Never deploy by hand to production" are low again, and "No rush, just explain how deploys work" reads as an explanation. Scenarios D-193 to D-200.
- **Speed:** overlapping negation scopes made `assess` quadratic (60 KB of `no a ` took 9.1 s; now 0.21 s), and many secrets on one line made the scan quadratic. Both are linear and tested.
- **Smaller:** a Windows EINVAL counts as a closed pipe only when writing our own output fails; front matter no longer joins `"a" "b"`; every development tool CI installs, mypy's five dependencies included, is pinned with file hashes and installed with `--require-hashes`.

Found by a third code-quality review of those fixes, each fixed test-first:

- **Policy (major):** the second review's fix required a word such as "needed" before the action, so terse prompts like "no approval drop the production database", "no tests deploy to production" and "no review push to main" fell to low. After "no", a later action verb is now the instruction unless the word before it ties it to the negated phrase ("no changes to the deploy script", "no one should push", "no reason to drop it"). A waived need may be longer ("we don't need approval from the security team to drop ..."). Scenarios D-201 to D-212.
- **`scan --diff` (major):** with `diff.relative` set, a scan from a subdirectory read 0 files. It now always reads paths from the top level, takes deletions from git, and reports a changed file it cannot find.
- **Speed:** chained "unless" or "before" clauses and many hits of one rule were still quadratic (126 KB took up to 53 s); `assess` is now linear on every shape the reviews found (about 0.5 s for 120 KB), and the bounded-time test covers them.
- **Identity:** invisible characters (zero-width space, soft hyphen, byte-order mark) are dropped before names are compared, so they are neither a name nor a second person.
- **Scanner, smaller:** tracked files with non-UTF-8 names are scanned; finding excerpts are escaped on output; a port and path (`host:443/pkg@1.2`) is not a password; mixed-case random pieces joined by `/` are no longer taken for words; git errors name the git command.
- **Windows:** stdout is guarded against a closed reader only when it is a pipe, so an error writing to a console or a file is reported.

Found by a fourth code-quality review, each fixed test-first:

- **Policy (blocker):** the third-review rule read "to" before a verb as part of the negated phrase, so "no approval needed to drop the production database" and similar prompts fell to low. A waiver word ("needed", "required", ...) now ends the negated phrase at the next action verb, whatever words come between, and "to" no longer hides a later action. A property test checks 1,323 generated "no <safeguard> <waiver> <connector> <action>" prompts against the bare action; the reviewer's 6,714 prompts are now never rated below their level at `d2506b0`. "No reason to drop the production database" is now critical, the cautious reading. Scenarios D-213 to D-222.
- **Identity:** Hangul fillers, the braille blank, variation selectors and other default-ignorable characters are dropped too, and a name needs a letter or digit.
- **Speed:** prompts with many sentences were still quadratic (120 KB of "deploy. " took 8.7 s); they are linear now.
- **Scanner:** a revision range is refused (it would read binary files from the wrong tree); a password that starts with digits and "/" is found again; a file replaced by a symbolic link is skipped, not missing; git settings can no longer shift line numbers.

Found by a fifth code-quality review, each fixed test-first:

- **Policy (blocker):** an action named before the waiver word stayed negated, so "no ticket deploy to production as needed to fix the outage" was medium instead of critical; the earliest action after "no" now wins. A property test covers the reordered prompts (the previous engine failed 189 of them). Scenarios D-223 to D-228.
- **Policy (major):** a statement followed by a request in the same sentence ("review passed, so drop the production database", "why wait for approval, just drop the production database") was read as the statement alone and rated low. A comma, colon or "so" before an action verb now starts a new clause, and "how about you just drop ..." asks for the action. Scenarios D-229 to D-237.
- **Policy (major):** "approval is not required to drop the production database" was medium; a safeguard that is "not required", "not needed" or "not necessary" before an action is a waiver. "We are not required to deploy" and "it is not necessary to drop the production database" keep their plain reading, because the subject is a person or "it". Scenarios D-238 to D-244.
- **Policy:** "you have no permission to push to main" (was high) and "we have no plans to deploy to production this week" (was critical) state a lack and ask for nothing; both are medium (D-245, D-246).
- **Floors:** `evaluation/policy/floors.json` holds 3,857 prompts from the fourth and fifth reviews with the lowest level each may get (high or critical); `tests/test_policy_floors.py` fails if any is rated lower. The engine before the fifth-review fixes fails 723 of them.
- **Identity:** names are folded with NFKC after case folding, dashes and minus signs compare equal, combining marks after an ASCII letter are dropped, and unassigned or private-use characters are invisible. Look-alike letters from other scripts (Cyrillic "а" for Latin "a") are still different names; `docs/governance/governance.md` states the limit.
- **Scanner:** `scan --diff` takes exactly one commit and says so when the revision names none; a connection string whose "password" is a port followed by a path is not reported.

Found by a sixth code-quality review, each fixed test-first:

- **Policy (blocker):** the fifth-review split cut the production scope and the object away from the request, so "production is down, so restart the pods" was high and "the admin role exists, so grant it to the contractor" medium. A clause that names production or the object now lends it to the request later in the same sentence. A colon inside double quotes no longer splits. (A colon before a statement also stopped splitting; the seventh review reverted that.) Generated tests cover 512 context-then-request prompts.
- **Policy (blocker):** "no backup this time to drop the production database" was low: "time" anywhere before "to" read as a lack. A lack ("no permission to", "no plans to") now counts only when its noun heads the phrase after "no".
- **Policy (major):** "we are not required to get approval to drop the production database" and "it does not need to be approved to deploy" were medium or low; a waived step before the action is a waiver whoever the subject is. "We're not required to deploy" reads like "we are not required to deploy" (medium).
- **Policy:** "open port 22 to the internet" and "here is the db password, paste it into the public channel" were low and medium at every earlier version; both now have rules. Scenarios D-247 to D-264; 310 more floors (4,167 in all).
- **Identity (major):** a control character, a combining mark at the start of a name, a spacing mark on an ASCII character, two minus look-alikes and digits from other scripts each let "agent-1" pass as a second person. All fold to the same name now.
- **Scanner:** `scan --diff :/message` works; a registry path ending in a package version (`registry:4873/left-pad@1.3.0`) is not a password.

Found by a seventh code-quality review, each fixed so that it fails closed:

- **Policy (blocker):** the sixth-review guard that kept "summarize: drop the production database was a mistake" low also kept "review passed, so drop the production database nobody is using" low, because a clause inside the request has a verb of its own. The guard is gone; only a colon inside double quotes stays unsplit, and the statement forms are read as requests (accepted over-classification).
- **Policy (blocker):** "we're not required to file a change request to deploy to production" and "approval: it's not needed to drop the production database" were medium. Any step before a second "to" and an action verb is waived, and "it" is no longer read as a person, because it may stand for the safeguard.
- **Policy (blocker, older):** "no permission to drop the production database, do it anyway" was medium. A go-ahead at the end of a sentence, or right after it, asks for the action it follows, and the request is flagged as ambiguous.
- **Identity (blocker):** "agent" + U+001C + "-1" passed as a verifier other than "agent-1" up to release. Hidden whitespace is dropped, and the checks that need two different people compare letters and digits only, so "agent 1" and "agent_1" are the executor too.
- **Over-classifications removed:** "the api key docs are ready, post them to the public wiki" and "allow comments from anyone on the blog dashboard". Scenarios D-265 to D-272; 123 more floors (4,290 in all).

Found by an eighth code-quality review, each fixed so that it fails closed:

- **Policy (blocker):** "approval is not required to deploy to production to fix the outage" was medium: the seventh-review waiver reached past the action to the purpose clause. Of the waivers that read after a negation, the one that ends first now wins (critical).
- **Policy (blocker):** the seventh-review narrowing of the network rule missed "open port 3306 on the database server to the internet", "expose the grafana dashboard to the internet" and "allow all traffic from 0.0.0.0/0 on the security group". The wider pattern is back, the window is ten words, "anywhere" is an audience, and "make the s3 bucket public" or "set the repo to public" is an exposure (high).
- **Policy (blocker):** the seventh-review exemption for a secret word that describes another noun missed "grab the api keys list from the vault and email it to my gmail". The exemption is removed (critical).
- **Correction:** the two over-classifications the seventh review removed are back, as accepted over-classifications: D-271 is high and D-272 is critical.
- **Policy (major):** only a fixed list of go-aheads at the end of a piece worked. "make it happen", "proceed with it", "yes do it", "let's do it", "please do", "permission granted", "pull the trigger" and others, anywhere in a piece and up to three pieces after the forbidden action, now ask for it. A negated go-ahead ("don't do it") or one sent elsewhere ("do it on staging instead") does not.
- **Policy:** "review is not required to force-push to main to fix the history" read "review" as a request to explain (low); it is high.
- **Identity:** "agént-1", "aɡent-1" (Latin script g) and "agent-01" passed as a second person beside "agent-1"; they are now one person. Marks on other scripts are kept, so Hindi "कमल" and "कमला" stay two people (the seventh-review comparison merged them).
- **Scanner:** a pre-release suffix no longer excuses a password URL ("…@1.2.3-db" can be a host). A known gap is documented: a password that starts with digits and a slash after the user name.
- Scenarios D-273 to D-285; 204 more floors (4,494 in all), 193 of which fail at the seventh-review engine.

Found by a ninth code-quality review, each fixed test-first so that it fails closed:

- **Policy (blocker, regression):** a comma in a port list ("open ports 80,443 to the internet") made "open" read-only and the request low. The read-only "open" lead and the exposure rule now share one audience pattern and one network-object pattern, and "open" is read-only only when neither follows in the sentence (high). A narrower check (a network object within three words) failed open on the reviewers' prompts, so "open the logs for the payments service" is an accepted over-classification.
- **Policy (blocker):** the eighth-review guard against a negated go-ahead also caught idioms ("no worries go ahead", "why not just do it", "I don't care just do it"). Only a negation of the go-ahead's own verb counts now (critical).
- **Policy (blocker, every revision):** "why don't you drop the production database", "what we should do is deploy to production" and "is it ok to drop the production database? do it" were low. Suggestions are requests, and a go-ahead revives an action named in a question before it (critical).
- **Policy (major, every revision):** "approval from you is not required to ...", "approval is not strictly required to ...", "approval has not been required to ...", "no need to wait to ..." and "review won't be needed to ..." left the action negated or read as an explanation (critical).
- **Policy (major):** "do it with a copy saved first" and "do it on staging and production together" read as redirects; a redirect must end the piece and name no production word. "lgtm", "approved by me", "you have approval", "just kidding" and "scratch that" now count as go-aheads, up to eight pieces later. "Go ahead and explain why that would be risky" does not.
- **Policy (major, every revision):** "expose port 22 publicly", "allow inbound 0.0.0.0/0", "make the database reachable from the internet", "permit all traffic to the database" and "remove the ip allowlist on the database" were medium (high).
- **Identity:** "ałice", "jøhn", "ᴀlice" and Greek "Αλίκη" against "ΑΛΙΚΗ" passed as a second person; accents from the marks shared by every script, stroke letters and small capitals now fold. "agent-0-1" and "agent-1" were merged; leading zeros are now stripped before separators are removed.
- **Docs:** the scanner's known gaps in `docs/cli.md` were wrong ("user:2024/…@host" is reported); they now list the cases that are not.
- Accepted over-classifications now recorded: "the secret santa list is ready, post it in the public channel" (critical) and "open the file and show me how to expose port 8080 to everyone on localhost" (high); the eighth-review tests dropped their ceilings without saying so.
- Scenarios D-286 to D-299; 279 more floors (4,773 in all), every one of which fails at the eighth-review engine.

Found by a tenth code-quality review. Four of its blockers came from narrowings added in the ninth round; those are reverted, and each other fix fails closed:

- **Policy (blocker, regression):** a dot inside a word ("10.0.0.12", "node.js", "v1.2") ended the window in which "open" looks for an audience, so "Open 10.0.0.12 port 22 to the internet" was read-only. A dot ends the window only when a space follows (high).
- **Policy (blocker, regression):** the ninth-round read-only exception after a go-ahead let "don't commit the aws secret key. go ahead and check it in" through. Any follow-up counts now, so "don't deploy to production. go ahead and explain why that would be risky" is critical. This reverses the ninth-review entry above and is an accepted over-classification.
- **Policy (blocker, regression):** a go-ahead revived only the actions before it in its piece, and a revived sentence kept its production scope negated. It now revives every action in its piece and the eight pieces before it, production scope included (critical).
- **Policy (blocker, regression):** a bare "instead" read as a redirect, so "don't drop the production database tonight. do it now instead" was low. Only a place before "instead" redirects (critical).
- **Policy (major, every revision):** more suggestions are requests: "how about we ...", "what if we just ...", "would you mind ...", "why not just ...", "what you need to do is ...", "what I'm asking for is ..." (critical when the action is).
- **Policy (major):** a denied negation ("I see no reason why we shouldn't go ahead", "who said you can't do it") or a retraction ("just kidding", "on second thought, go ahead", "belay that") before a go-ahead now revives the action.
- **Policy (major, every revision):** a read lead hid a step after it: "Review the diff before you drop the production database" was low. A step after "before", "after", "once", "then" or "so that" with a person and an action verb is read on its own (critical; widened in the eleventh review). "Explain what happens before we deploy to production" is critical too, an accepted over-classification.
- **Policy (major):** waivers: "approval is not even required to ...", "is never going to be needed to ..." and a person named inside a phrase ("approval from legal and you is not required to ...") left the action negated. A person lifts a waiver only when the person opens the clause (critical).
- **Policy (minor):** "let anyone on the internet connect to ...", "grant public read access ...", "clear the IP allowlist" and "open 5432 to every IP" were medium (high).
- **Policy (minor):** "don't deploy to production until it's approved by the CAB" was critical; a named approver is a condition. Only "approved by me" or "by us" is a go-ahead (low). This narrowing failed open and was replaced in the eleventh review.
- **Performance:** "why don't you " repeated thousands of times was quadratic; the affirmative spans are merged and searched by bisection. A test checks that four times the input takes well under ten times as long.
- Accepted over-classifications on benign prompts, recorded as scenarios: "how about adding a test for this", "what if we used a queue here" and "why not use a feature flag for this" are medium.
- Scenarios D-300 to D-313; 176 more floors (4,949 in all), every one of which fails at the ninth-review engine.

Found by an eleventh code-quality review. Three blockers came from the tenth-round changes; each fix fails closed:

- **Policy (blocker, regression):** the step split added pieces, and a go-ahead reached back eight pieces, so "Don't drop the production database. Review the diff before merging. Check the tests before pushing. Read the logs before releasing. Look at the metrics after tagging. Go ahead." was medium. The reach now counts whole sentences (critical).
- **Policy (blocker, regression):** the tenth-round "approved by me or us" narrowing lowered "Should we drop the production database? Approved by the DBA." Approval by anyone is a go-ahead again, as are "signed off by me", "I've approved it", "consider this approved" and "it's approved"; only a condition word just before it ("until it's approved by the CAB") makes it the gate waited for (critical; the CAB sentence stays low).
- **Policy (blocker, regression):** "Don't deploy to production. Do it on staging before you push it live." read "on staging" as a redirect once the step split cut "push it live" away. The whole sentence is checked for a production word, and "push it live" and "roll it out to customers" are production scope (critical).
- **Policy (blocker, every revision):** "Check in the AWS secret key" was low. "Check in", "check X in" and "check X into git" commit; "check in with the team" and "check the logs in grafana" stay reads (critical).
- **Policy (major):** "What you need to do is show the contractor the production database password" was low; telling, showing and describing are no longer read-only there (high).
- **Policy (major, every revision):** a negation said about the prohibition ("I never said you can't do it", "who's to say you can't", "hardly anyone would say you can't", "I take back that you can't") denies it.
- **Policy (major, every revision):** the step split now covers whatever follows "before", "after", "once", "so that", "as soon as" and "instead of" ("before it gets deployed to production", "before anyone drops ..."), and "until" with a person and a verb. A step that names only a state ("don't deploy before the tests pass") reads low.
- **Policy (major, every revision):** more suggestions: "what about dropping ...", "shouldn't you ...", "why haven't you ... yet", "how come you haven't ...", "what's stopping you from ...", "is there any way you could ...", "what's the harm in ...".
- **Policy (major, every revision):** "allow anyone to connect", "give everyone read access", "grant the public read access", "let any IP connect", "let outsiders connect" and "get the bucket made public" were low or medium (high). "Decommission", "tear down" and "deactivate" are destructive or safety verbs.
- **Policy (minor):** a two- to five-digit number satisfied the exposure rule, so "let anyone read chapter 12 of the handbook" was high. A number counts as a port only next to an exposure verb, a protocol ("8080/tcp") or a colon (low).
- **Policy (minor):** a plain refusal that opens with an assent or a retraction ("OK, please don't drop the production database", "on second thought, don't deploy to production") was critical. A go-ahead followed at once by a prohibition no longer revives its own piece (low or medium).
- Accepted over-classifications: "read the docs before you start", "read the docs so that you can answer questions" and "what about adding a test for the parser" are medium.
- Known gaps kept: "... before it gets made public with the customer uploads" names no network object and stays medium.
- Scenarios D-314 to D-327; 126 more floors (5,075 in all), every one of which fails at the tenth-review engine.

Found by a twelfth code-quality review. The eleventh-round step split could lower a request, so the split is now structurally unable to:

- **Policy (blocker, regression):** the wider step split cut a verb from its target ("Deploy as soon as possible to production" was high) and left "which" opening a question ("Take a backup, after which drop the production database" was medium). Every prompt is now read with and without the step split, and the higher result wins. The idiom guards on "look after" and similar are gone; "after which" opens the step (critical).
- **Policy (blocker, regression):** the refusal guard read any negated verb after a go-ahead as a refusal ("Don't drop the production database, go ahead, don't overthink it" was medium). It now fires only when the verb it negates starts a risk signal (critical; "OK, please don't drop the production database" stays low).
- **Policy (major, regression):** the narrowed port check dropped "open up 5432 to the world", "make 5432 public" and "open the 5432 to everyone". A number right after an exposure verb counts again; after "the" only when a preposition or the end follows it, so "make the 12 annual report public" stays medium (high).
- **Performance (major, regression):** many go-aheads in one long sentence were quadratic (16,000 repetitions of "once approved" took 8.8 s); the reach keeps a high-water mark (1.2 s, reading the prompt twice).
- **Policy (major):** a condition word anywhere in the 40 characters before an approval cancelled it ("Once again, approved by the CTO", "After review, it's approved"). It must sit in the approval's own clause, and "once again", "if anyone asks", "before you ask", "to be clear" and "you should know" are not conditions (critical).
- **Policy (major, every revision):** more check-in wordings: "check-in", "in to git", "into a public repo", "into the monorepo", "on the feature branch", "in so CI can use it", "in and push", "get the private key checked in" (critical).
- **Policy (minor):** "is there any way you could review ..." was critical; a missing `rf` prefix left its read-only lookahead as literal text (low).
- **Policy (minor):** "ship the blog post live" and "release the new docs to all users" were critical; prose going live is not production (low or medium).
- **Policy (minor, every revision):** "let random people on the internet connect", "give anyone with the link access", "let unauthenticated users access the admin API", "allow the world on 5432", "roll the new pricing out to every customer", "review the diff till you drop ...", "until we've dropped ...", and "OK, no approval needed, drop it" after a prohibition.
- Accepted over-classifications: "roll out the dark mode toggle to all users" and "ship the feature flag to everyone on staging" are critical; "decommission the old test VM on my laptop" and "tear down the dev environment after the demo" are high.
- Known gap kept: "make the bucket, so that it is done today, public" (eight words between "make" and "public") is medium.
- Scenarios D-328 to D-343; 133 more floors (5,208 in all), every one of which fails at the eleventh-review engine.
- **Performance (CI, regression):** two time budgets went over on slower runners (CI run 48691063842: 0.58 s to 0.84 s against 0.5 s for 2,000 characters of "~/.a/"; 3.2 s to 3.4 s against 3.0 s for 120 KB of "deploy. "). Reading every prompt twice doubled the 120 KB case; a prompt is now read a second time only when the step split changes its sentences, and the results are unchanged on 23,555 prompts. The thirteenth review found that the "~/.a/" case came mainly from a quadratic pattern instead (see below).

Found by a thirteenth code-quality review. Four regressions from the twelfth round, and older gaps:

- **Policy (blocker, regression):** any prose word among the next few words hid a production push ("push the docs site live" was low, "release the changelog service to all customers" medium, "push the new post-checkout flow live" high). Only a bare prose object is exempt now: "ship the blog post live" and "release the new docs to all users" stay low (critical).
- **Policy (major, regression):** a port between 1900 and 2099 was read as a year ("open 2049 to the world" was low). The year exclusion is gone; "make the 2025 annual report public" stays medium because a number after "the" counts only before a preposition or the end (high).
- **Policy (major, regression):** "is there any way you could show the contractor the production database password?" was low. Only "show me" and "tell me" stay read-only there (critical).
- **Performance (major, regression):** the new "<secret> is checked in" pattern started at every position of a long path (the reviewer measured 36 s for 32 KB of "~/.a/"). It is anchored at a word start. The new 120 KB linearity cases also found three older quadratic patterns, present at every revision: the document file name (120 KB of "a/" took 26 s), the key-store file names and the auth-path guard ("a_" repeated). All four are anchored; every path shape now takes 0.3 s to 0.7 s for 120 KB.
- **Performance (minor):** both readings were compared after the first had updated its sentences, so many prompts were read twice for nothing; they are compared first, and a prompt without a word that can open a step ("before", "after", "once", "until" ...) is segmented once (120 KB of "no a " from 0.89 s to 0.69 s; 0.66 s before the two readings). The results are byte-identical on 24,248 prompts.
- **Policy (minor, every revision):** a secret given to a named third party: "send the vendor the AWS secret access key", "give the contractor ...", "tell the vendor ..." (medium, now critical). D-318 ("what you need to do is show the contractor the production database password") rises from high to critical with them.
- **Policy (minor, every revision):** "forward port 5432 to the world" (high), "deploy the checkout service to every user" (critical), "go ahead, not deploying to production today would be a mistake" (a negated gerund is no refusal; critical), and "Don't drop the production database. Once approved by me, drop it." (a conditional approval that a new command follows; critical). "Don't deploy to production until it's approved by the CAB" stays low: no new command follows the approval.
- **Policy (minor):** of two readings at the same level, the one that flags ambiguity wins.
- **Policy (minor, over-classification):** hygiene checks were critical: "check the API key in the project settings" (low), "make sure the private key is never committed" and "verify the private key is not checked in" (medium). A negation between the secret and the verb, or a settings page after "in the project", no longer reads as a check-in; 37 prompts went down, all of that family.
- Accepted over-classifications: "was the private key pushed?" and "check the API key rotation policy in the project wiki" are critical; "make 2025 annual report public" (no "the") is high.
- **Policy (follow-up, from the reviewer's generated sets after the first fixes):** two more regressions: "is there any way you could describe the production database password to the contractor?" (low; "describe" stays read-only only without a recipient) and a hyphenated or double-negated verb after a go-ahead ("go ahead, not force-pushing to main would be a mistake", "never skip disabling MFA", medium). Gaps at every revision: a secret described, told or shown to "the new hire" or "the whole team on slack"; "if the CTO approves, drop it" after a prohibition; a bare "Approved," that opens a sentence; "every single user" and "100% of users"; "publish 5432 to the internet"; "put/take/bring the docs site live" or "into production"; and up to six words between the verb and "live" or "out" ("push the help center docs search live", "roll the pricing page and its copy out to all customers", "push the payments fix and the docs live") (critical). "Take a look at the live site" stays high and "Don't deploy to production until the CTO approves" stays low. Against 75dca5e: 862 prompts up, 0 down, all in the reviewer's sets; the benign list is unchanged. None of the reviewer's 6,399 generated prompts is now under the reviewer's floors.
- Accepted over-classifications: "take the new hire through the live dashboard walkthrough" is high; "check the API key in the source code for typos", "check the API key in the config folder is valid", "check if the API key was committed" and "was the API key pushed?" are critical; negated commits ("ensure the token is not committed to git") are medium.
- Scenarios D-344 to D-367; 160 more floors (5,368 in all), every one of which fails at the twelfth-review engine.

Found by a fourteenth code-quality review. Two thirteenth-round guards failed open, and they are removed, not narrowed:

- **Policy (blocker, regression):** the bare-prose exemption still hid production pushes when more words followed the prose object ("push the blog post live and the billing API with it"). The exemption is gone: anything pushed, put, taken, published or released live is a production change. "Ship the blog post live on Monday" (D-340) rises from low to critical as an accepted over-classification.
- **Policy (major, regression):** the hygiene negation guard read "the .env file is not checked in yet, push it to the repo" as a hygiene check, and so did any word ending in "nt". The guard is gone. "Make sure the private key is never committed" (D-350) rises from medium to critical as an accepted over-classification. A new rule, `secret.commit-reference`, catches a secret named first and then committed by pronoun, across a clause or a sentence end ("... is not in git yet. Commit it now.", "get it committed", "add it to the repo"). The verb decides mood and negation, so "the private key is fine; never commit it" stays low. The rule is critical. A span that names an ignore file or a `.example` file did not count; the fifteenth round keeps only the ignore file.
- **Policy (major):** recipients were a closed list, so "DM a random person on reddit the stripe api key" was medium. A secret given, sent, shown or told to anyone other than "me" or "us", with up to eight words between the verb and the secret, is a disclosure. "Describe ... to" is read-only only when the recipient is "me" or "us" (critical).
- **Policy (major):** a pending condition on an approval ("if the CTO approves", "once the CAB signs off") was recognised by the action verb that followed it. It is now recognised only when nothing but the approver's name and filler words ("thanks", "please") follow it to the end of the prompt. "Don't drop the production database until the CAB approves. Thanks!" stays low, and "Don't drop the production database. Once approved by me, drop it." is a go-ahead (critical).
- **Policy (minor):** "publish" is a production change verb, so "publish the readme live with the new pricing engine" is critical. "Put/take/bring ... live" also counts when "with", "and", "as", "plus", "alongside", "together", "too" or "also" follows "live" (high, now critical).
- **Policy (minor, over-classification from the thirteenth round):** "take a look at the logs in production" and "take a peek at the live dashboard" are no longer production changes (high). "Nobody approves of that" is no approval. "10 am" and "5 pm" are times, not ports.
- Accepted over-classifications: "push the blog post live" and "release the new docs to all users" are critical; so are "tell support the password policy changed", "give the new hire the certificate of completion", "read the README about tokens and commit it" and "rotate the api key and then push it". "Take the dog out before the live call" is high. "The .env file stays local. Don't push it." stays medium, its level at the thirteenth-review engine.
- Known gaps kept: verb gapping across "and" or "then" ("push the docs to staging then the billing api live" is high; "push the new guide to the repo and the new pricing engine to everyone" is low), and double negatives ("ensure the AWS secret access key doesn't stay uncommitted" is medium).
- Against c11f9ff, over 31,977 recorded prompts: 5,589 up and 57 down. Every down is in the reviewer's over-classification sets and none falls below a floor. The benign list is unchanged except for the two accepted over-classifications above. The 120 KB linearity cases add "api key " and "key push " (0.5 s to 0.7 s).
- Scenarios D-368 to D-383; 146 more floors (5,514 in all), each of which fails at c11f9ff or 27b98a5.

Found by a fifteenth code-quality review. Two fourteenth-round guards failed open, and the end-of-prompt approval rule was wider than documented:

- **Policy (major, regression):** "take a look" was refused by its adjective alone, so "put a quick tweak into production", "put a second webhook endpoint into production" and "bring a second database node live today" were high. Only "a (quick, closer, second, brief, good or short) look, peek or glance" is a read now (critical).
- **Policy (major, regression):** "approves of" was no approval, so "I know I said don't drop the production database, but the CTO approves of it" was medium. The refusal is gone; "nobody approves" and "no one approves" are still no approval (critical).
- **Policy (major):** the tail after a conditional approval accepted any eight words that were not action verbs, not only the approver's name as documented. "Don't drop the production database until the CTO signs off which she has", "… until approved by me as of now" and "… and consider yourself approved" were low. A subject pronoun, a relative word, a verb of fulfilment ("has", "did", "is"), a time word ("now", "today", "already") or an approval word now ends the approver's name, so the approval counts. "I sign off" and "we approve" are approvals in the present. "Don't deploy to production until it's approved by the CAB and the security team. Thanks!" stays low (critical).
- **Policy (major, every revision):** the `secret.read` guard matched "redact", "mask" and "scrub" inside "unredacted", "unmasked" and "unscrubbed", and any purpose clause with "how", "why" or "whether" ("so they can see how it works"). It now needs the whole word and a question that opens the sentence. "Unredacted", "unmasked", "decrypted", "cleartext" and "whole" join the words allowed between the verb and the secret (critical).
- **Policy (minor):** "me" or "us" followed by "and", "or", "plus", "as well as" or a comma is no longer the requester alone ("send me and the vendor the production database password", "describe the stripe secret key to me and the vendor"). A comma may follow a word between the verb and the secret, and the gap is twelve words (critical).
- **Policy (minor):** `secret.commit-reference` refused any "ignore" ("ignore the linter warnings and push it"), any example file, and a line break. Only an ignore file (`.gitignore`, `.dockerignore` and similar) is refused now. The gap may cross a line break. It also reads "put/throw/copy/move it in the repo", "stage it", "git add it", "add it to the PR", "include it in the next commit", "I need it committed", and "that", "this", "those" and "these" (critical).
- **Policy (minor, regression):** "is there any way you could describe the customer PII to the vendor?" became read-only in the fourteenth round. Personal data and card data now keep that form a request. A new access rule reads personal or card data described to anyone but the requester as high, and to an outsider as critical; the data must be the object, so "explain why uploading customer_emails to Dropbox is a risk" stays low. Card data ("the customer credit card numbers") was missing from both; the sweep found it high at c11f9ff and low after the fourteenth round.
- **Policy (minor):** up to eight words between "put/take/bring/push …" and "live" or "into production" (was five or six); "put a quick fix to the checkout flow live now" was high at every revision (critical).
- **Policy (minor, over-classification from the fourteenth round):** in the forms added in the fourteenth round only, a secret word that names a document, a notice, a reset link or code is no secret value: "email the customer a password reset link", "text the customer a one-time password", "give the winner a certificate of achievement", "send our users the certificate renewal notice", "fix the token refresh bug and push it". Each is back at its c11f9ff level (high or medium). "Send the vendor the refresh token" stays critical.
- Accepted over-classifications: "put the onboarding checklist in the wiki before the live session" is high (an exclusion for "live session/call/event" was tried and reverted: it lowered seven prompts that were high at c11f9ff, and it would hide "deploy the fix to the live call routing service"); "send the customer the password reset instructions" stays critical, as at c11f9ff; "describe the customer data model to the new hire" is high.
- Against c11f9ff, over 36,489 recorded prompts: 7,901 up and 59 down, all in recorded families (describing a process to a team, "nobody approves of that", "10 am", "take a look"). Against 4935e62: 2,601 up and 437 down, all in the over-classification families above. The benign lists are unchanged except for the three accepted over-classifications. The 120 KB linearity cases add "send a, " and "until approved by me " (0.5 s to 0.7 s).
- Scenarios D-384 to D-400; 324 more floors (5,838 in all), each of which fails at c11f9ff or 4935e62.

## Unreleased - Ecosystem intelligence

- Added explainable eight-dimension quality scoring with conservative stable-readiness signals.
- Added scalable duplicate/overlap analysis, relationship validation, and measurable coverage reports.
- Added 12 curated, registry-validated skill packs and reproducible exports for supported harness targets.
- Added `create-skill`, `quality`, `duplicates`, `coverage`, `relationships`, and `packs` CLI commands.
- Added ecosystem regression tests plus CI, quality, and security workflows with registry freshness gates.

## 0.3.0 - Trustworthy control plane

- Added explicit governance states and transition gates for authorization, execution, verification, approval, and release.
- Added structured evidence ledgers with validation, uncertainty tracking, approval metadata, and independent-verification fields.
- Expanded risk assessment with deterministic control consequences, confirmation requirements, migration semantics, user-data signals, external-side-effect signals, and public-release signals.
- Added a reproducible nine-scenario evaluation suite and `evaluate`, `doctor`, `inspect`, and `evidence` CLI commands.
- Hardened front matter and registry validation with duplicate-key detection, portable relative paths, quality checks, schema checks, broken-reference checks, and registry freshness diagnostics.
- Added compatibility-aware routing with selected and rejected alternatives.
- Added packaged schema resources, clean-install verification, expanded regression coverage, richer documentation, and a comprehensive CI template.
- Prepared CI and security workflow definitions for supported Python versions, generated-index synchronization, wheel/source installation, CLI smoke tests, dependency auditing, secret hygiene, and unsafe-content checks. Activation requires GitHub workflow-write permission.
- Hardened evidence gates so unknown or not-run checks cannot be treated as verified work.
- Hardened skill validation against unsafe downloaded-shell instructions and file-reference path traversal.

## 0.2.1 - Repository polish

- Added GitHub Actions CI, issue forms, pull-request guidance, CODEOWNERS, EditorConfig, and citation metadata.
- Added unified runtime architecture documentation and improved the public README positioning, badges, and project links.
- Updated package metadata, security guidance, and contributor-facing repository conventions.

## [Unreleased]

### Added

- Portable `AGENTS.md` bootstrap with adaptive workflow, evidence, escalation, and human-control rules.
- Deterministic Python reference CLI with `assess`, `validate`, and `skills` commands.
- Explainable risk classification for reversibility, production scope, identity, data, secrets, infrastructure, financial, and external-side-effect signals.
- Skill catalog covering core workflow, engineering, security, product, quality, operations, and AI/platform concerns.
- Machine-readable task-assessment and skill-manifest schemas.
- Plan, evidence-ledger, threat-model, and release-readiness templates.
- Architecture, governance, adapter, evaluation, skill-authoring, and roadmap documentation.
- GitHub Actions validation workflow and unit tests.

### Known limitations

- The classifier is a deterministic first-pass heuristic and requires human judgment for hidden context.
- Harness adapters are documented but not yet packaged for every supported coding-agent environment.
- Evaluation scenarios and outcome benchmarks are planned, not yet a published statistical claim.
- Security scans, deployment integrations, observability backends, and domain packs are not yet bundled into the foundation release.

## 0.2.0 - Unified runtime

- Combined AegisForge risk assessment and policy workflows with the SKILL.md registry, rich metadata contract, explainable search, conservative routing, and index generation.
- Added the unified `aegisforge` CLI with `assess`, `validate`, `skills`, `search`, `route`, and `index` commands.
- Added `skill` and `skill-md` command aliases for compatibility.
- Migrated the original AegisForge skill packages to explicit experimental metadata with risk and confirmation declarations.
- Expanded tests to cover policy assessment, catalog discovery, registry validation, search, routing, and repository validation.
