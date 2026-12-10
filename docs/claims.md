# Claims ledger

Every number in the README, the documentation or the website comes from this table. Each row gives the command that reproduces it and the commit it was measured at. A number that is not in this table should not be published. `tools/check_claims.py` (Phase 4) will rerun the commands and fail the site build on a mismatch. Until then, the rows are checked by hand at each gate.

Rules:

- **Status** is `measured` (the command was run and printed this value), `unverified` (stated but not yet proven by a command), or `pending` (waiting for a run such as CI).
- A development number is labeled `dev`. Only a held-out measurement says how the engine does on unseen work.
- When a value changes, update the row and the places listed in **Used in** in the same commit.

Commands assume the repository root, Python 3.11 or newer, and `PYTHONPATH=.` (or an installed `pharaohs`). Coverage rows need the dev tools from `requirements/dev.txt`.

| ID | Claim | Value | Reproduce with | Status | Measured at | Used in |
|---|---|---|---|---|---|---|
| C-001 | Runtime dependencies | 0 | `python -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project'].get('dependencies', []))"` | measured | `845e4de` | README |
| C-002 | Tests in the suite, all passing | 276 | `make test` (last lines: `Ran 276 tests`, `OK`) | measured | `b30cc7c` | README |
| C-003 | Line and branch coverage of the core (excludes `cli.py`, `__main__.py`, `_legacy.py`) | 96% | `make test-coverage` (TOTAL row) | measured | `845e4de` | README |
| C-004 | Coverage of `pharaohs/cli.py` alone | 93% | `make test-coverage`, then `python -m coverage report --include=pharaohs/cli.py --omit=pharaohs/__main__.py` (an explicit `--omit` replaces the configured one) | measured | `845e4de` | README |
| C-005 | `ruff check`, `ruff format --check` and `mypy --strict pharaohs` findings | 0 | `python -m ruff check . && python -m ruff format --check . && python -m mypy --strict pharaohs` | measured | `845e4de` | README |
| C-006 | Skills in the catalog | 2,933 | `source_count` in `registry/manifest.json` after `pharaohs index .` | measured | `845e4de` | README |
| C-007 | Hand-written (authored) skills; generated scaffolds | 28; 2,905 | `tier` counts in `registry/skills.json` | measured | `845e4de` | README |
| C-008 | Skills marked `stable`, each with passing routing scenarios | 4 | `pharaohs quality . --gate` (`4/4 stable skills eligible`) | measured | `845e4de` | README |
| C-009 | Skills declaring high or critical risk | 164 (162 high, 2 critical) | `risk_level` counts in `registry/skills.json` | measured | `845e4de` | README |
| C-010 | Quality score of every scaffold; of the stable skills | 30–39; 90–100 | `pharaohs quality . --summary` | measured | `845e4de` | README |
| C-011 | Policy evaluation on the development corpus (`dev`) | 210/210 pass, 100% exact level agreement, 0 high/critical under-classified | `make evaluate` | measured | `845e4de` | README |
| C-012 | Policy evaluation on held-out wave 1, measured once | 80.6% exact level agreement (58/72), 6 high/critical under-classified; fails the bar of 90% and 0 | `reports/policy/heldout-1-v2.json` (measured at `2862e76`; wave 1 is spent and is not re-run) | measured | `2862e76` | README |
| C-013 | Routing on the development set (`dev`) | 52/57 pass; recall@3 91.1%; MRR 0.841; no-match precision 91.7% | `pharaohs evaluate --routing evaluation/routing/dev.json --root .` | measured | `845e4de` | README, `docs/evaluation/routing.md` |
| C-014 | Near-duplicate skill pairs (all between two scaffolds); exact duplicates | 149,646; 74 | `pharaohs duplicates . --json` (`total`, counts by classification) | measured | `845e4de` | README |
| C-015 | Secret-scan findings in the tracked files | 0 | `pharaohs scan .` | measured | `845e4de` | README |
| C-016 | Unpinned GitHub Actions or requirements | 0 | `pharaohs scan --pins .` | measured | `845e4de` | README |
| C-017 | CI runs on Linux and Windows with Python 3.11, 3.12 and 3.13 | 6 jobs | `.github/workflows/ci.yml`; result of the run for the measured commit | pending | `845e4de` | README |
