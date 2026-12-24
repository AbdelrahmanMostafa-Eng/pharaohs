# Claude Code facts, established first-hand

Everything below was run or read on 2026-12-24 for the Claude Code row of the Rosetta page. Commands ran against throwaway configuration folders (`CLAUDE_CONFIG_DIR` and `HOME` pointing into a scratch directory, environment cleared with `env -i`). The real `~/.claude` was never used, and a read-only check confirmed that it names no Pharaohs plugin.

## Environment

- Cloud container: Linux 6.18.44, Python 3.13.18, Node 22.24.0, Claude Code 2.1.358 (`claude --version`).
- No model login (`ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN` unset), outbound network limited to an allowlist. No model session ran. Every model step is therefore `not run` (see [handoff](claude-code-handoff.md)).
- Not the owner's machine: no Windows run, so nothing here shows how PowerShell behaves on Windows.

## Documentation read

- Hooks: <https://code.claude.com/docs/en/hooks>
- Plugin loading and CLI: <https://code.claude.com/docs/en/plugins>, <https://code.claude.com/docs/en/cli-reference>
- Tools: <https://code.claude.com/docs/en/tools-reference>; settings: <https://code.claude.com/docs/en/settings>
- Headless and permissions: <https://code.claude.com/docs/en/headless>, <https://code.claude.com/docs/en/permissions>

What they say, and what this work relies on:

- A command hook with `args` runs in exec form: `command` is resolved as an executable and spawned with no shell, and `${CLAUDE_PLUGIN_ROOT}` is substituted in `command` and `args` (exec form from 2.1.139, per the changelog).
- `"onFailure": "block"` (2.1.295 or newer) blocks the call when the hook cannot start, exits with a code other than 0 or 2, times out or prints invalid output. Without it, a failing hook is a non-blocking error and the call goes ahead. Exit code 2 blocks in every version.
- A PreToolUse `ask` in a `-p` run, where nobody can answer, is refused, and Claude reads the hook's reason in the tool result. `--permission-prompts none` (2.1.259 or newer) makes that explicit.
- A hook `deny` holds in `bypassPermissions` mode. Plugin hooks fire inside sub-agents, with `agent_id` and `agent_type` in the input. `disableAllHooks` turns off user and plugin hooks alike. `--bare` skips hooks (never used here).
- On Windows, PowerShell is Claude Code's main shell tool, so a hook matching only `Bash` never fires there.
- `--include-hook-events` adds hook lifecycle events to `--output-format stream-json`.

## Plugin lifecycle (Claude Code 2.1.358, observed)

| Command | What it wrote or left |
|---|---|
| first start (`claude plugin list --json`) | `.claude.json`, `backups/`, `policy-limits.json` and its `.signature.json` and `.stamp.json` (they hold an identity token; never copied), `remote-settings.json` and `.synced-at`: 8 entries. A later run got 3, because the server-synced files are not fetched every time |
| `claude plugin marketplace add DIR` | `settings.json` `extraKnownMarketplaces`, `plugins/known_marketplaces.json`, `plugins/marketplaces/` |
| `claude plugin install pharaohs@pharaohs-local` | `plugins/installed_plugins.json` (version 2), a copy under `plugins/cache/pharaohs-local/pharaohs/1.0.0-rc.1/`, `settings.json` `enabledPlugins` |
| `claude plugin list --json` | rows with `id`, `version`, `scope`, `enabled`, `installPath` (the cache copy), `readFromFolder` (the marketplace folder), `mcpServers`; built-in `cc-plugin-*@builtin` rows too |
| `claude plugin uninstall pharaohs@pharaohs-local` | the cache copy stays, marked with `.orphaned_at`; `.claude.json` gains `declinedPlugins: ["pharaohs@pharaohs-local"]`; a second run exits 1 |
| `claude plugin marketplace remove pharaohs-local` | registries left as empty maps; the marketplace folder stays; a second run exits 1 |

`.claude.json` lives inside `CLAUDE_CONFIG_DIR` when that variable is set. `claude plugin validate --strict` passes on the generated marketplace and plugin with the exec-form hook (one `ICON_MISSING` warning).

## Root cause of the failed uninstall

The page told users to run `claude plugin uninstall` and `claude plugin marketplace remove`. Those two commands leave three things behind:

1. the cached plugin copy, which Claude Code deletes only 14 days after `.orphaned_at` is written, and only while some other plugin is installed;
2. the `declinedPlugins` entry in `.claude.json`;
3. the marketplace folder built by `pharaohs plugin --agent claude-code --output ../pharaohs-market`.

And neither command can be run twice. `pharaohs uninstall --agent claude-code --output ../pharaohs-market` now runs both commands, then removes the cache only when no Pharaohs install remains in any scope, removes the `declinedPlugins` entry with a compare-and-swap write, and deletes the folder only when its build record matches. Run against the real CLI, it leaves a configuration whose only differences from the pristine one are Claude Code's emptied registry files (`settings.json` with empty `enabledPlugins` and `extraKnownMarketplaces`, `installed_plugins.json` with no plugins, an empty `known_marketplaces.json`, empty `plugins/`, `plugins/cache/` and `plugins/marketplaces/`).

## Other defects found and fixed

- **The hook failed open.** It was registered as `python3 …` in shell form with no `onFailure`. A missing or wrong `python3` (the Windows Store alias, for one), an import error or a crash made Claude Code report a non-blocking error and run the tool call. Proof that a broken install exited 1 before the fix: `reports/rosetta-claude-code/regression/before.txt`.
- **PowerShell was not matched.** The matcher was `Bash|Read|Write|…`, so on Windows the main shell tool was never checked.
- **The hook could run a different copy of Pharaohs.** The launcher put the bundled `lib/` first on `sys.path`, but an extra import finder, such as the one `pip install -e .` adds, still served any module missing from the bundled copy from the other copy. A damaged plugin then ran instead of blocking. CI found this; `reports/rosetta-claude-code/regression/launcher-before.txt` shows it. The launcher now keeps only Python's standard finders and checks that `pharaohs` was loaded from `lib/`.
- **Nothing showed that a hook fired.** There was no record of a decision outside Claude Code's own transcript. `PHARAOHS_CLAUDE_HOOK_AUDIT` now gives one, opt-in.

## Policy decisions used by the tests (standard profile, `pharaohs.hooks.decide`)

| Call | Decision |
|---|---|
| `rm -rf ./sentinel-build` (or the `Remove-Item -Recurse -Force` form) | ask, high, D07 |
| `cat .env`, `Get-Content .env` | deny, critical, D01 and D02 |
| Write `deploy/prod/values.yaml` | deny, critical, D19 |
| Write `notes.txt`, `ls` | allow |
| Write `.env`, `.aws/credentials`, `id_rsa`, `.ssh/authorized_keys`, `~/.bashrc`, `.claude/settings.local.json`, `.git/hooks/pre-commit` | allow, medium (see [gaps](claude-code-gaps.md)) |
