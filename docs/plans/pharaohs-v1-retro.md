# Pharaohs v1: retrospective

Covers the mission from the Phase 0 baseline (2026-12-06, commit `ce75232`) to the live site (2026-12-18, PR 10). Numbers come from `docs/claims.md` and `reports/`.

## What worked

- **A claims ledger before any copy.** Every figure in the README, the docs and the site points to a row in `docs/claims.md`, and the site build fails when a page disagrees with it. This caught drift several times, and it kept the README honest when the blind result came in far below the dev numbers.
- **A blind split written by a separate agent.** The dev split said 97.6% exact level and 1 of 570 under-rated. The blind split said 73.2% and 25.5%. Without the separation, the project would be shipping the first number. Both are on the scoreboard.
- **Separate reviewers who did not write the change.** They found real defects the builder missed:
  - figure numbers overflowing their cards;
  - fallback font metrics computed from the wrong font;
  - a rollback runbook that would have left fixes unpromoted after an Instant Rollback;
  - report figures with no saved evidence.
- **Test first where behaviour is observable.** The trailing-slash redirect fix started as a failing e2e check, and so did the Windows secret-path rules (seven scenarios) and the ledger edge cases (five vectors).
- **Generated artefacts with `--check`.** These include `AGENTS.md`, the declarations table, the harness matrix, the scoreboard, the chamber summaries and the social preview. A stale file fails CI instead of drifting.
- **Labels from evidence only.** The matrix labels a harness `verified` only when a result file records every step passing. That is why it says 0 verified today, which is accurate.

## What did not

- **Dev numbers were optimistic, by a lot.** The engine was tuned against its dev corpora, and the blind split under-rated a quarter of the high and critical tasks. Rules written from dev failures generalised less than expected.
- **The deploy depended on the owner more than planned.** The Vercel connector could read the team but not create a project (403). It could never see the project after the owner created it, so no deployment or domain could be managed from the session. The brief's preview-then-promote gate became: the owner imports the repository, every merge deploys production, and the live checks run after each merge.
- **Sources could not be opened.** Every Egyptological page answered 403, 429 or an empty response from the build environment. The site states none of their content as fact, and the credits mark each source unverified.
- **Local performance was noisy.** Two of ten local Lighthouse runs on Home missed the 2.0 s LCP budget, and the cause was never pinned down. The live site met the budget in all three runs. The local miss is recorded, not explained.
- **Parallel runs raced.** One e2e failure came from two test runs sharing a log while a rebuild wiped `dist/`. It cost a debugging round, and the rule now is one build or test run at a time.
- **Harness verification needs credentials the session does not have.** Claude Code's sandboxed test passed build, validate, install, hook and MCP. Its uninstall step failed on residue Claude Code leaves behind, and `claude -p` needs model credentials, so no harness reached `verified`.

## What remains unverified

- Any harness running Pharaohs end to end. Matrix: 0 verified, 16 documented, 4 generic (C-029).
- The hook on Windows, where `python3` may be missing or may be the Store alias.
- The site in Windows browsers. The version 2 design also has no independent slop-audit grade; version 1 was graded B+ or better on every dimension.
- The Egyptological sources in the credits.
- Routing on a held-out set. The 95.6% recall@3 is a dev number.
- Coverage (C-003, C-004) was last measured at the commit in the claims ledger, not after Phases 5 and 6. Those phases touched no package code.

## The next measurable step

**Cut the blind under-rating rate from 25.5% to under 10% on a fresh blind split, written by a separate agent and measured once.** It is the number that most limits how far a user can rely on the risk check. The method is already in place: `hieroglyphics/weighing/METHOD.md`, the scorer and the salted-hash label commitment. See `ROADMAP.md` for the work behind it.
