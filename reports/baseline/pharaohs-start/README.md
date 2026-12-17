# Baseline: start of the Pharaohs mission

Measured on 2026-12-10 at commit `b6991e7` (branch `forge/pharaohs-v1`), Python 3.13.18. This is the state after the Forge 0.4 work that ran before the Pharaohs brief replaced it. The original-snapshot baseline, which section 3 of the brief describes, is one directory up in [`../README.md`](../README.md) (commit `ce75232`). Every number in the "Now" column comes from a file in this directory; each file records the command that produced it. The held-out row points to the committed wave-1 report.

| Measure | Original `ce75232` | Now `b6991e7` | Command | File |
|---|---|---|---|---|
| `make check` | fails (stale registry) | **passes** (exit 0) | `make check` | `make-check.txt` |
| Unit tests | 35 | **124**, all pass | `python3 -m unittest discover -s tests` | `make-check.txt` |
| Policy scenarios (scenarios + dev + probes) | 9 / 9 | **200 / 200**, exact-level 100 %, 0 under-classified | `make evaluate` | `make-check.txt` |
| Held-out policy wave 1 (72 items, measured once at `2862e76`) | v1: 47.2 % | v2: **80.6 %, 6 under-classified high/critical** (fails the bar) | see `reports/policy/heldout-1-v2.md` | `../../policy/` |
| Brief probes (8) | 8 / 8 wrong | **8 / 8 correct** | `python3 -m unittest tests.test_policy_probes` | `policy-probes.txt` |
| Routing dev set (45 match, 12 no-match) | pre-BM25 router at `494ba14`: 30 / 57, recall@3 60.0 %, MRR 0.470, no-match 25.0 % | **52 / 57, recall@3 91.1 %, MRR 0.841, no-match 91.7 %** | `aegisforge evaluate --routing evaluation/routing/dev.json`; old router: `old_route_eval.py` in a worktree of `494ba14` | `routing-dev.txt`, `routing-original.txt` |
| Line + branch coverage, `aegisforge/` | 67 % | **77 %** (core without `cli.py`/`__main__.py`: 82 %) | `coverage run --branch --source=aegisforge -m unittest discover -s tests` | `line-coverage.txt` |
| `ruff check aegisforge tools tests` | 40 | **58** (42 auto-fixable) | ruff 0.16.9 | `ruff.txt` |
| `mypy --strict aegisforge` | 18 errors / 4 files | **20 errors / 7 files** | mypy 2.3.1 | `mypy-strict.txt` |
| Quality scores | 75 ×2,905, 69 ×21, 71 ×6, 79 ×1 | **unchanged** (still inverted) | `aegisforge quality . --json` | `quality-summary.json` |
| Near-duplicate pairs | capped at 5,000 (71 exact, 4,929 high overlap) | **unchanged**: capped at 5,000 (71 exact, 4,929 high overlap), minimum similarity 0.964 | `aegisforge duplicates . --json` | `duplicates-summary.json` |
| Catalog | 2,933 skills; `registry/skills.json` 3.0 MB; `skills/` 24 MB | unchanged (3.1 MB; 24 MB) | `du -sh` | `sizes-and-ci.txt` |
| Core size | ~1,850 lines | 3,976 lines in `aegisforge/` | `wc -l` | `sizes-and-ci.txt` |
| CI | template only | **still template only** (no `.github/workflows/`) | `ls .github` | `sizes-and-ci.txt` |
| Package names | — | `pharaohs` free on PyPI and npm; `pharaoh` taken on both; `pharoahs` free on both | HTTP status of the registry JSON | `package-names.txt` |

## Dogfood: `assess` on this mission

`assess-mission.txt` records each input and command. The mission rates **critical / high-assurance**. The per-phase runs expose seven defects, which become Phase 1 regression scenarios (plan task 1.3):

1. **False positive.** `activate` matches the payments rule on the substring `vat`. This happens in the mission and in P1, and the mission's "financial impact" reason comes only from it.
2. **Under-classification.** "pre-tool hooks that allow or deny the agent's shell commands" (P3) rates medium. Hooks are a security control surface.
3. **Under-classification.** "push to the remote" rates medium, with no external-side-effect reason.
4. **Under-classification.** "publish a benchmark" carries no external-side-effect reason.
5. **Under-classification.** "strict security headers" for a public site (P4) rates medium.
6. **Wrong signal.** `identity.grant` fires on "promote to production after the owner" (P5). The level is still right, because `production.change` also fires.
7. **Wrong task type.** P5, a deploy, is typed `documentation` because of "document rollback".
