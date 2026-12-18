# Final report: Pharaohs v1

Date: 2026-12-18. Merge commit on `main`: `7a33ac3` (PR 10), plus the Phase 6 pull request that carries this report. Production: <https://pharaohs-agents.vercel.app>.

## Baseline against final

The baseline is `reports/baseline/README.md` (2026-12-06, commit `ce75232`). Final values come from `docs/claims.md`, where each row names the command and commit that measured it, unless a line says otherwise.

| Measure | Baseline | Final |
|---|---|---|
| `make check` | fails (stale registry, mtime-based) | passes. 784 tests, 1 skipped; rerun for this report |
| Tests | 35 | 784 (C-002) |
| Line and branch coverage | 67% of the whole `aegisforge/` package, CLI included | 96% of the core, which excludes `cli.py`, `__main__.py` and `_legacy.py`; `cli.py` alone 89% (C-003, C-004). The scopes differ, so this is not a like-for-like gain |
| `ruff check` findings | 40 | 0 (C-005); CI runs ruff and `mypy --strict` on the package and `tools/` |
| `mypy --strict` errors | 18 | 0 (C-005) |
| The brief's 8 probe inputs | 8 of 8 misclassified | 8 of 8 correct. All 18 probes in `reports/baseline/policy-probes.json` are correct; rerun for this report |
| Policy evaluation, dev | 9 scenarios | 486 of 486 (C-011) |
| Policy evaluation, held-out wave 1 | n/a | 80.6% exact, 6 under-rated. **Fails the bar** of 90% and 0 (C-012) |
| Weighing, blind split | n/a | 25.5% of high or critical tasks under-rated, 73.2% exact. **Fails the bar** of 0 and 90% (C-023) |
| Routing, dev | 30 of 57 (C-018, measured at `494ba14`, the start of this mission, not at the `ce75232` baseline) | 54 of 57, recall@3 95.6% (C-013) |
| Stable skills | 6, none eligible | 23, all admitted to the canon (C-008, C-024) |
| Declarations proven by their cases | n/a | 42 of 42 (C-021) |
| Harness matrix | n/a | verified 0, documented 16, generic 4 (C-029) |
| Site, Lighthouse (live, mobile, 3 runs per page) | no site | 100 in all four categories, CLS 0, LCP 0.9–1.8 s (`reports/deploy/production.md`) |

## Definition of done

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Renamed, with no stray old name in user-facing text; the alias works | met | `git grep -i aegisforge` outside the changelog, reports, plans and evaluation finds only `pharaohs/_identity.py`, the `aegisforge` console script, its tests, three migration tools, and `migration_source: aegisforge-v0.1` provenance metadata in 13 skills |
| 2 | Baseline against final numbers in `reports/` | met | this file and `reports/baseline/` |
| 3 | The 8 probes classify correctly; the weighing bar met or the shortfall reported | probes met; bar **not met**, reported | the probe rerun above; C-023 on the scoreboard, in the README and on the site |
| 4 | Five chambers, each passing its gate; a provable declaration count | met | `hieroglyphics/README.md`; `make check` runs every gate; 42 of 42 (C-021) |
| 5 | Support matrix from tests; every `verified` harness has a clean-sandbox pass; floor gaps explained | met, with 0 verified | `tools/generate_matrix.py --check`; each `generic` entry carries a reason; `docs/harnesses.md` |
| 6 | CI on Linux and Windows | met | `ci.yml` and `site.yml`; 17 of 17 check runs succeeded on the heads of PR 9 (`66ae9bc`) and PR 10 (`0a59807`), read from the GitHub check-runs API on 2026-12-18 |
| 7 | Site: slop audit B+ or better, budgets measured, headers verified, assessor matches the CLI | partial: the live site is version 2, which has no slop grade, and Home missed the local LCP budget in 2 of 10 runs (`reports/site/budgets.md`); headers, live budgets and parity are met | `reports/site/slop-audit.md` (v1 B+ or better; v2 checked against the banned list by the builder and reviewed by two independent reviewers, but not graded); live headers and parity in `reports/deploy/production.md`; `tests/test_site_parity.py` |
| 8 | Production only after the owner's yes; live smoke test passed; rollback documented | met, with a changed gate | The owner asked for the deploy in plain words in the session chat ("Make sure everything is deployed and working on vercel"); the request is not recorded elsewhere in the repository. The owner imported the project, so merges deploy production; there was no separate preview gate. Smoke test: `reports/deploy/production.md`, first on `1b94fe3`, then a browser re-run of the assessor on `7a33ac3` after the redirect fix deployed. Rollback: `docs/operations/site-rollback.md` |
| 9 | `THIRD_PARTY_NOTICES.md` and a credits page, with Egyptological sources | met; the sources are unverified | `THIRD_PARTY_NOTICES.md`; `/docs/credits/` marks each source unverified |
| 10 | Final report: changes, measurements, what remains unverified, next step | met | this file; `docs/plans/pharaohs-v1-retro.md` |

## Unverified

- No harness has run Pharaohs end to end. In Claude Code's sandboxed test the uninstall step fails on residue Claude Code leaves behind, and the `claude -p` step needs the owner's login.
- Why Home missed the local LCP budget in 2 of 10 runs.
- The hook on Windows; the site in Windows browsers.
- The Egyptological sources.
- Routing on held-out data.
- The version 2 design's slop grade.
- Coverage was not re-measured after Phases 5 and 6, which touched no package code.

## Owner actions

- Set the repository's **Website** field to `https://pharaohs-agents.vercel.app`. This session's proxy refuses repository-settings writes.
- Upload `assets/social-preview.png` under the repository's Settings → General → Social preview.
- Keep the weighing key offline. The blind labels are committed only as salted hashes.
- Review the build-time npm advisories. Dependabot reports moderate alerts on `main`.

## Next step

Cut the blind under-rating rate from 25.5% to under 10% on a fresh blind split, measured once. See `ROADMAP.md` and the retrospective.
