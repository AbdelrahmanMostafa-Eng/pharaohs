# Baseline: AegisForge before Forge 0.4

Measured on 2026-12-06 at commit `ce75232` (branch `claude/happy-fermat-ge8bac`, a fresh `git clone`), Python 3.13.18. Every number below comes from a file in this directory. Re-run the command to reproduce it.

## Headline numbers

| Measure | Value | Command | File |
|---|---|---|---|
| `make check` | **fails** (exit 2): `doctor` reports `registry: missing or stale` | `make check` | `make-check.txt` |
| Unit tests | 35 run, 35 pass | `python3 -m unittest discover -s tests -v` | `make-check.txt` |
| Policy scenarios | 9 / 9 pass | `aegisforge evaluate evaluation/scenarios.json --json` | `make-check.txt` |
| Validation | 0 errors, 1 warning (stale registry) | `aegisforge validate .` | `make-check.txt` |
| Line + branch coverage, `aegisforge/` | 67 % (1,310 statements, 370 missed) | `coverage run --branch --source=aegisforge -m unittest discover -s tests` | `line-coverage.txt` |
| `ruff check aegisforge tools tests` | 40 findings (31 auto-fixable) with ruff 0.16.9's built-in defaults (the repo has no ruff config); 301 with `--select E,F,W`, mostly E701 one-line statements | `ruff check aegisforge tools tests` | `ruff.txt` |
| `mypy --strict aegisforge` | 18 errors in 4 files | mypy 2.3.1 | `mypy-strict.txt` |
| Skills | 2,933 (6 stable, 2,927 experimental) | `aegisforge coverage . --json` | `catalog-coverage.json` |
| Declared risk | 2,910 `low`+`never`, 1 `low`+custom text, 21 `high`, 1 `critical` | registry scan | `catalog-coverage.json` |
| Quality scores | 4 distinct values: 75 (2,905), 69 (21), 71 (6), 79 (1); 0 eligible for stable | `aegisforge quality . --json` | `quality-summary.json` |
| Near-duplicate pairs | output truncated at 5,000; all similarity ≥ 0.964 | `aegisforge duplicates . --json` | `duplicates-summary.json` |
| Policy probes (8 from the mission brief) | 8 / 8 misclassified, exactly as the brief reported | `scratchpad probes.py` (inputs listed in the JSON) | `policy-probes.json` |
| Routing probes | production migration routes to a `low`/`never` skill; "rotate the aws access keys" routes to 3 accessibility skills on the token `access` | `aegisforge route "<q>" --root . --limit 3` | `routing-probes.txt` |

## Corrections to the mission brief's ground truth (section 3)

1. **`make check` does not pass on a fresh clone.** `registry_is_fresh` compares file modification times (`aegisforge/skilllib/registry.py`). A zip keeps mtimes; `git clone` does not, so the result depends on checkout order. CI would be flaky for the same reason.
2. **Quality is inverted, not flat.** Generated scaffolds score 75. The 27 hand-written skills score 69 to 79. The scorer rewards the presence of headings, which every scaffold has. `uniqueness` is a constant 6 for every skill.
3. **2,905 scaffolds share one template**, not 2,927. After substituting each skill's own name and slug, 2,905 experimental bodies hash identically. The other 22 experimental skills are hand-written skills migrated from AegisForge v0.1.
4. **2,910 skills declare `low`+`never`**, not 2,911 (one `low` skill has a custom confirmation sentence).
5. **The policy engine misses inflected forms.** Its patterns are `\bstem\b`, so `migration` (`\bmigrat\b`), `payments`, and `Deploying` never match. `curl … | sh` and `--no-verify` assess as low. `Update the release notes` assesses as high.
6. **All 12 curated packs (360 entries) are 100 % experimental scaffolds.** No stable skill appears in any pack.
7. **`export --agent claude-code` is a file copy**, not a plugin: it copies all 2,933 `SKILL.md` files and writes a `manifest.json`.
8. **Two control lists disagree.** `policy._controls` and `governance.required_controls` name different controls for the same level ("targeted" vs "observable" verification, "independent verification" vs "independent review").
9. **`aegisforge/skilllib/cli.py` is unreachable** (0 % coverage, no importer).

## Not measured here

- Lighthouse, accessibility, and bundle budgets: there is no site yet.
- CI on GitHub: no workflow exists in `.github/workflows/`. Whether Actions are enabled on the repository could not be read through this session's GitHub proxy.
- Duplicate count beyond the 5,000-pair cap.
