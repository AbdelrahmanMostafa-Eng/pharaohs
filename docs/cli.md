# CLI Reference

The `pharaohs` command is designed for humans and automation. JSON is the default for discovery commands; use `--human` where supported for readable terminal output.

| Command | Purpose |
|---|---|
| `assess <task>` | Classify risk and required controls. |
| `validate [path]` | Validate repository, skills, schemas, relationships, packs, and registry freshness. |
| `skills [path]` | List skills with lifecycle and domain filters. |
| `search <query>` | Search metadata with explainable match reasons. |
| `route <query>` | Select a conservative skill set and show rejected alternatives. |
| `inspect <skill>` | Display one skill's metadata and procedure. |
| `quality [path]` | Produce explainable quality scores; use `--skill` for one ID. |
| `duplicates [path]` | Report exact and near-duplicate candidates. |
| `coverage [path]` | Report domain, lifecycle, risk, and skill counts. |
| `relationships [path]` | Validate and display skill graph edges. |
| `packs [path]` | List curated packs and validation errors. |
| `export --agent NAME --output DIR` | Export canonical skills for Claude Code, Cursor, Codex, or generic hosts. |
| `create-skill domain.slug` | Scaffold a draft skill. |
| `evaluate [path]` | Run deterministic policy scenarios. |
| `doctor [path]` | Diagnose readiness. |
| `index [path]` | Rebuild generated registry indexes. |
| `evidence <path>` | Validate an evidence ledger. |

Examples:

```bash
pharaohs search "debug a slow API" --root . --limit 10
pharaohs quality . --json
pharaohs duplicates . --json > duplicates.json
pharaohs coverage . --json
pharaohs export --agent codex --root . --output /tmp/pharaohs-codex
pharaohs create-skill software-engineering.contract-testing
```
