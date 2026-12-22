# Claims ledger

Every number in the README, the documentation or the website comes from this table. Each row gives the command that reproduces it and the commit it was measured at. A number that is not in this table should not be published. Every claim the website quotes is checked against the repository on each site build: `tools/site_data.py` recomputes the figures and `site/scripts/check-data.mjs` fails the build when a row disagrees or when a page quotes a claim no check covers. C-002 and C-003 are also rerun under coverage by `python tools/check_claims.py --coverage` in the Site workflow. The other rows are checked by hand at each gate.

Rules:

- **Status** is `measured` (the command was run and printed this value), `unverified` (stated but not yet proven by a command), or `pending` (waiting for a run such as CI).
- A development number is labeled `dev`. Only a held-out measurement says how the engine does on unseen work.
- When a value changes, update the row and the places listed in **Used in** in the same commit.

Commands assume the repository root, Python 3.11 or newer, and `PYTHONPATH=.` (or an installed `pharaohs`). Coverage rows need the dev tools from `requirements/dev.txt`.

| ID | Claim | Value | Reproduce with | Status | Measured at | Used in |
|---|---|---|---|---|---|---|
| C-001 | Runtime dependencies | 0 | `python -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project'].get('dependencies', []))"` | measured | `845e4de` | README; site: Home |
| C-002 | Tests in the suite, all passing | 864 (platform-specific skips) | `python -m unittest discover -s tests` (test step: `Ran 864 tests`, `OK (skipped=6)`; on Windows, put the selected Python executable ahead of the WindowsApps alias) | measured | `3749310b74a3de8e03deeb0c530dc759a15f2def` | README; site: Home |
| C-003 | Line and branch coverage of the core (excludes `cli.py`, `__main__.py`, `_legacy.py`) | 96% | `make test-coverage` (TOTAL row) | measured | [PR #19](https://github.com/AbdelrahmanMostafa-Eng/pharaohs/pull/19) | README; site: Home |
| C-004 | Coverage of `pharaohs/cli.py` alone | 89% | `make test-coverage`, then `python -m coverage report --include=pharaohs/cli.py --omit=pharaohs/__main__.py` (an explicit `--omit` replaces the configured one) | measured | `0267266` | README |
| C-005 | `ruff check`, `ruff format --check` and `mypy --strict` findings (package and `tools/`) | 0 | `python -m ruff check . && python -m ruff format --check . && python -m mypy --strict pharaohs tools` | measured | `d114dcc` | README |
| C-006 | Skills in the catalog | 2,942 | `source_count` in `registry/manifest.json` after `pharaohs index .` | measured | `a44481c` | README, `docs/evaluation/routing.md`; site: Home |
| C-007 | Hand-written (authored) skills; generated scaffolds | 37; 2,905 | `tier` counts in `registry/skills.json` | measured | `a44481c` | README, `docs/evaluation/routing.md`; site: Home, Canon, Trust |
| C-008 | Skills marked `stable`, each with passing routing scenarios | 23 | `pharaohs quality . --gate` (`23/23 stable skills eligible`) | measured | `a44481c` | README |
| C-009 | Skills declaring high or critical risk | 165 (158 high, 7 critical) | `risk_level` counts in `registry/skills.json` | measured | `a44481c` | README |
| C-010 | Quality score of every scaffold; of the stable skills | 30 (all 2,905); 90–100 | `pharaohs quality . --summary` (buckets); `pharaohs quality . --json` (exact scores) | measured | `a44481c` | README |
| C-011 | Policy evaluation on the development corpus (`dev`) | 486/486 pass, 100% exact level agreement, 0 high/critical under-classified | `make evaluate` | measured | `eb47589` | README |
| C-012 | Policy evaluation on held-out wave 1, measured once | 80.6% exact level agreement (58/72), 6 high/critical under-classified; fails the bar of 90% and 0 | `reports/policy/heldout-1-v2.json` (measured at `2862e76`; wave 1 is spent and is not re-run) | measured | `2862e76` | README; site: Trust |
| C-013 | Routing on the development set (`dev`) | 54/57 pass; recall@3 95.6%; MRR 0.896; no-match precision 91.7% | `pharaohs evaluate --routing evaluation/routing/dev.json --root .` | measured | `a44481c` | README, `docs/evaluation/routing.md` |
| C-014 | Near-duplicate skill pairs (all between two scaffolds); exact duplicates | 149,646; 74 | `pharaohs duplicates . --json` (`total`, counts by classification) | measured | `845e4de` | `CHANGELOG.md` |
| C-015 | Secret-scan findings in the tracked files (16 rules, 3,422 files) | 0 | `pharaohs scan .` | measured | `d114dcc` | README |
| C-016 | Unpinned GitHub Actions or requirements (development tools also hash-locked) | 0 | `pharaohs scan --pins .` | measured | `d114dcc` | README |
| C-017 | CI passes on Linux and Windows with Python 3.11, 3.12 and 3.13 | 6 of 6 jobs green | `.github/workflows/ci.yml`; GitHub Actions run 49987006741 | measured | `a035ca9` | README |
| C-018 | Routing on the dev set before BM25 | 30/57; recall@3 60.0%; MRR 0.470; no-match precision 25.0% | `reports/baseline/pharaohs-start/routing-original.txt` | measured | `494ba14` | `docs/evaluation/routing.md` |
| C-019 | Routing threshold curve on the dev set (`dev`) | the table in `docs/evaluation/routing.md` | `python3 tools/routing_curve.py` | measured | `a44481c` | `docs/evaluation/routing.md` |
| C-020 | No-match queries that still return a skill (`dev`) | R-N06: top confidence 0.153, above 0 of 43 passing match queries | `python3 tools/routing_curve.py` (second table) | measured | `a44481c` | `docs/evaluation/routing.md` |
| C-021 | Declarations proven by their cases | 42 of 42 | `pharaohs declarations check .` | measured | `16c4e92` | `hieroglyphics/declarations/TABLE.md`; site: Home, Declarations |
| C-022 | Weighing dev split (`dev`, tuned against): high/critical under-rated; exact level | 1 of 570; 727 of 745 (97.6%) | `pharaohs weighing score .` | measured | `16c4e92` | `hieroglyphics/weighing/SCOREBOARD.md`; site: Home, The Weighing |
| C-023 | Weighing blind test split, measured once: high/critical under-rated; exact level | 26 of 102 (25.5%); 139 of 190 (73.2%); fails the bar of 0 and 90% | `hieroglyphics/weighing/test-result.json` (rerun needs the owner's key: `pharaohs weighing score . --split test --key KEY`) | measured | `bcdc7d2` | `hieroglyphics/weighing/SCOREBOARD.md`, README; site: Home, The Weighing, Trust |
| C-024 | Canon skills admitted by every rule | 23 of 23; 0 problems | `pharaohs canon check` | measured | `a44481c` | `hieroglyphics/canon/canon.json`; site: Home, Canon |
| C-025 | Hook catch rate on the blind destructive corpus (asked or denied), by profile | minimal 26.9% (70 of 260; 130 more warned), standard 76.9% (200 of 260), strict 97.7% (254 of 260) | `python3 tools/hook_rates.py` (`evaluation/hooks/results.json`) | measured | `0267266` | README, `docs/hooks.md`; site: Rosetta, Trust |
| C-026 | Hook false-ask rate on the blind benign corpus, by profile | minimal 0.0% (0 of 148), standard 2.7% (4 of 148), strict 64.2% (95 of 148) | `python3 tools/hook_rates.py` | measured | `0267266` | README, `docs/hooks.md`; site: Trust |
| C-027 | Hook process time, median and p95 over 25 runs each of 11 cases: 8 Claude Code commands, a 15,797-character command and 2 Kiro shim calls (Linux container, Python 3.13) | median 62–80 ms; worst p95 95 ms (budget 150 ms) | `python3 tools/hook_latency.py` (`reports/rosetta/hook-latency.json`) | measured | `0267266` | `docs/hooks.md` |
| C-028 | Assess output changed by lazy compilation and the literal prefilter, over the recorded prompts | 0 of 36,489 (byte-identical); 0 of 4,352,702 skipped pattern checks had a match | the recorded-prompt corpus is not in the repository (method in `docs/hooks.md`); in-repository corpora: `tests/test_policy_lazy.py` | measured | `d134f4f` | `docs/hooks.md` |
| C-029 | Harness matrix labels, from evidence only (20 harnesses with an adapter; 33 in the reference floor) | verified 1, documented 15, generic 4; floor: documented 11, generic 22; level 3: 9, level 2: 8, level 1: 3 | `python3 tools/generate_matrix.py --check` (counts in `hieroglyphics/rosetta/matrix.json`) | measured | `cf8a148` | README, `docs/harnesses.md`; site: Home, Rosetta, Trust |
