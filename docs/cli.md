# CLI Reference

The `pharaohs` command is designed for humans and automation. JSON is the default for discovery commands; use `--human` where supported for readable terminal output.

| Command | Purpose |
|---|---|
| `assess <task>` | Classify risk and required controls. |
| `validate [path]` | Validate repository, skills, schemas, relationships, packs, and registry freshness. |
| `skills [path]` | List skills with lifecycle and domain filters. |
| `search <query>` | Search metadata with explainable match reasons. Scaffolds are hidden when an authored skill matches; `--include-scaffolds` shows them, each with `tier` and `nearest_specialized`. |
| `route <query>` | Select a conservative skill set and show rejected alternatives. Reports `confident` (and `no confident match` when nothing clears the threshold), `task_risk`, `effective_risk`, `risk_mismatch` warnings and `required_controls`. See [routing evaluation](evaluation/routing.md). |
| `inspect <skill>` | Display one skill's metadata and procedure. |
| `quality [path]` | Score skills on seven explainable dimensions; `--skill` for one ID, `--summary` for the distribution, `--gate` to fail when a `stable` skill scores under 80 or lacks passing scenarios. |
| `duplicates [path]` | Report the total of exact and near-duplicate pairs by classification and tier, with the top 50 (`--limit`, `--all`). |
| `coverage [path]` | Report domain, lifecycle, risk, and skill counts. |
| `relationships [path]` | Validate and display skill graph edges. |
| `packs [path]` | List curated packs and validation errors. |
| `export --agent NAME --output DIR` | Export canonical skills for Claude Code, Cursor, Codex, or generic hosts. |
| `create-skill domain.slug` | Scaffold a draft skill. |
| `evaluate [path]` | Run deterministic policy scenarios. |
| `doctor [path]` | Diagnose readiness. |
| `index [path]` | Rebuild generated registry indexes. |
| `evidence <path>` | Validate an evidence ledger. |
| `scan [paths]`, `scan --diff REV` | Find credentials (AWS, GitHub, private keys, JWTs, Slack, Stripe, Google, high-entropy values with a secret-like name) in files, ledgers or the lines added since `REV`. Output is redacted; exit 1 when anything is found. In a git work tree, only files git does not ignore are read. Mark a deliberate line with `pharaohs-scan: allow`. `--diff REV` compares one revision with the working tree (a range such as `A..B` is refused), reads the working tree, not the index, so content that is staged and then removed is not seen, and scans a file git shows as binary whole. An unreadable or missing file exits 2. A file in UTF-16 or UTF-32 with no byte-order mark is listed as skipped. A password in a URL (`scheme://user:password@host`) is reported. When the password starts with digits and a slash, it reads like a port and a path, and it is not reported if the name before it looks like a host (a dot, as in `bob.smith`, or `localhost`), if the path has a second `/` before the `@`, or if the `@` is followed by a plain version (`registry:4873/left-pad@1.3.0` is a package). Those three are known gaps: `user:2024/…@host` is reported, `bob.smith:2024/…@host` is not. |
| `scan --pins [paths]` | Report GitHub Actions not pinned to a full commit SHA (or a Docker image digest), `package.json` files with no lockfile, and requirements not pinned with `==`. Exit 1 when anything is unpinned. |

Examples:

```bash
pharaohs search "debug a slow API" --root . --limit 10
pharaohs quality . --json
pharaohs duplicates . --all --json > duplicates.json
pharaohs scan --diff HEAD~1
pharaohs coverage . --json
pharaohs export --agent codex --root . --output /tmp/pharaohs-codex
pharaohs create-skill software-engineering.contract-testing
```
