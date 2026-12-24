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
| `export --agent NAME --output DIR` | Copy the whole catalog to `DIR/skills/`, and write the agent's native files (the canon skills in its skills directory) under `DIR`. `manifest.json` lists both. NAME is any harness in `hieroglyphics/rosetta/capabilities.json`. |
| `install --agent NAME [--project DIR] [--root REPO] [--hooks] [--mcp]` | Write the agent's native files into a project and record each one, with its SHA-256, in `.pharaohs/installs/NAME.json`. Refuses to change a file it did not write, or to follow a symbolic link out of the project. A harness that also reads `.agents/skills` (Gemini CLI, Qwen Code, goose, Copilot, Cursor) gets its skills there, so installs for several harnesses share one copy. A canon skill the harness already loads, unchanged, from another of its skills folders is not written again. When another install wrote that copy, the record shares it, so uninstalling the other harness leaves it in place. Installing Claude Code after Copilot or Cline names the harness that now loads the skills twice, and reinstalling that harness fixes it. `--hooks` also creates the harness's own hook file where it has one (see [hooks](hooks.md)), and `--mcp` its own MCP server file. An existing file is left alone and reported. A hook or MCP block that belongs in shared settings or your user configuration is named, with the `hook-config` or `mcp-config` command that prints it. The install record is written atomically and never through a symbolic link. |
| `uninstall --agent NAME [--project DIR]` | Remove the files the install wrote, and the directories it created if they are empty. A file edited since the install is kept and listed. |
| `plugin --agent claude-code --output DIR [--root REPO]` | Build the Claude Code plugin (hook, MCP server, `/pharaohs:assess`, canon skills, a bundled copy of the package) as a local marketplace in `DIR`, which must be missing or empty. Prints the two `claude plugin` commands that install it. See [hooks](hooks.md). |
| `hook HARNESS EVENT` | Judge one tool call from a harness hook: JSON on stdin, the harness's decision format on stdout. `claude-code`, `codex`, `gemini-cli`, `qwen-code`, `copilot`, `goose`, `windsurf`, `kiro` and `junie`, each with `pre-tool-use`. Profile from `PHARAOHS_HOOK_PROFILE` (`minimal`, `standard`, `strict`); `PHARAOHS_HOOK_DISABLE=pre-tool-use` turns it off. Also `python -m pharaohs.hooks HARNESS EVENT`. See [hooks](hooks.md). |
| `hook-config --agent NAME [--python PY]` | Print a harness's pre-tool hook registration as JSON: the path, its scope (`file`: `install --hooks` creates it; `merge`: a settings file you merge by hand; `user`: your user configuration) and the content. See [hooks](hooks.md). |
| `mcp [--root REPO]` | Serve four read-only MCP tools over stdio: `assess`, `route`, `explain_declaration` and `verify_ledger`. Dual-era: MCP 2026-07-28 (stateless, `_meta` on every request, `server/discover`) and, through `initialize`, 2025-11-25, 2025-06-18 or 2025-03-26 (the client's version is echoed). `route` uses the catalog when `--root` is a Pharaohs checkout, and otherwise the skills an install put in the project; `verify_ledger` reads only files inside `--root`. Standard library only. |
| `mcp-config --agent NAME [--python PY]` | Print a harness's MCP server registration (`PY -m pharaohs mcp`): the path, its scope (`file`: `install --mcp` creates it; `merge`: a settings file you merge by hand; `user`: your user configuration) and the text. Sixteen harnesses have one; formats were read from each harness's documentation on 2026-12-17 and none has been run with the server. |
| `doctor PATH --harnesses [--json]` | Survey the project at PATH without changing it. It lists the harnesses whose folders are present and the Pharaohs installs recorded under `.pharaohs/installs/`. It also lists harness programs found on `PATH`, and reads Claude Code's `plugins/installed_plugins.json` and `settings.json` (read only) to report the Pharaohs plugin when it is enabled. It fails on a skill that one harness would load twice (for example, Copilot reads `.github/skills`, `.agents/skills` and `.claude/skills`, and the plugin plus `install --agent claude-code` load the canon twice) and on more than one Pharaohs hook registered for the same harness, the plugin's included. |
| `doctor PATH --agent NAME` | Check one agent's install in the project at PATH: the record, and whether each file is present and unchanged. |
| `create-skill domain.slug` | Scaffold a draft skill. |
| `evaluate [path]` | Run deterministic policy scenarios. |
| `doctor [path]` | Diagnose readiness. |
| `index [path]` | Rebuild generated registry indexes. |
| `evidence <path>` | Validate an evidence ledger. |
| `scan [paths]`, `scan --diff REV` | Find credentials (AWS, GitHub, private keys, JWTs, Slack, Stripe, Google, high-entropy values with a secret-like name) in files, ledgers or the lines added since `REV`. Output is redacted; exit 1 when anything is found. In a git work tree, only files git does not ignore are read. Mark a deliberate line with `pharaohs-scan: allow`. `--diff REV` compares one revision with the working tree (a range such as `A..B` is refused), reads the working tree, not the index, so content that is staged and then removed is not seen, and scans a file git shows as binary whole. An unreadable or missing file exits 2. A file in UTF-16 or UTF-32 with no byte-order mark is listed as skipped. A password in a URL (`scheme://user:password@host`) is reported. When the password starts with digits and a slash, it reads like a port and a path, and it is not reported if the name before it looks like a host (a dot, as in `bob.smith`, or `localhost`), if the path has a second `/` before the `@`, or if the `@` is followed by a plain version (`registry:4873/left-pad@1.3.0` is a package). Those three are known gaps: `user:2024/…@host` is reported, `bob.smith:2024/…@host` is not. |
| `scan --pins [paths]` | Report GitHub Actions not pinned to a full commit SHA (or a Docker image digest), `package.json` files with no lockfile, and requirements not pinned with `==`. Exit 1 when anything is unpinned. |

### Removing Pharaohs cleanly

1. For each harness you installed, run `pharaohs uninstall --agent NAME --project DIR`. A file you edited after the install is kept and listed; remove it yourself if you no longer want it.
2. For the Claude Code plugin, close Claude Code and run `pharaohs uninstall --agent claude-code --output ../pharaohs-market` (the folder you built it into). It removes the plugin, its marketplace, the copy Claude Code caches and the folder (see [hooks](hooks.md)).
3. Run `pharaohs doctor DIR --harnesses`. `installs` and `pharaohs-hooks` should both read `none`. `.pharaohs/` is removed once its last install record is gone.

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
