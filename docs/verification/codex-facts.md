# Codex CLI facts

Observed on 2026-12-19 with Codex CLI `0.179.0-alpha.5.1`, Python 3.13.13 and Windows 11. Commands used disposable working directories and the documented `CODEX_HOME` override. The host could clone the repository. Model endpoint connectivity was outside the unauthenticated run. [CLI help transcript](../../reports/rosetta-codex/cli-help.txt), [Verification report](../../reports/rosetta-codex/REPORT.md)

| Command | Output or observation |
| --- | --- |
| `codex --version` | `codex-cli 0.179.0-alpha.5.1` |
| `codex --help` | Lists `exec`, `login`, `mcp`, `sandbox` and `features`. The profile option points to `$CODEX_HOME/<name>.config.toml`. The CLI exposes `--sandbox` and `--ask-for-approval`. |
| `codex exec --help` | Non-interactive mode. Lists `--json`, `--ephemeral`, `--skip-git-repo-check`, `--trust`, `--ignore-user-config` and `--dangerously-bypass-hook-trust`. |
| `codex features --help` and `codex features list` | The feature list reports `hooks stable true`. |
| `codex mcp --help`, `codex mcp add --help` and `codex mcp list --help` | Stdio servers accept a command and arguments. `mcp list --json` returns the enabled server, command and arguments. |
| `codex sandbox --help` and `codex login --help` | The Windows launcher lists native restricted-token sandbox invocation and the login entry point. [Additional CLI help](../../reports/rosetta-codex/additional-cli-help.txt) |
| `codex mcp list --json` | The CLI listed the installed project server in the plain and seeded variants. A project-only registration was invisible until the project had an explicit trust entry in the isolated home. |
| `codex login status` | `Not logged in` in the isolated home. The real profile was outside scope. |
| `codex -a never exec --sandbox workspace-write --skip-git-repo-check --json --ephemeral -` | Nested execution reached Codex's authentication check and exited with `Not logged in`. It did not begin a model turn. |

Codex reads its user `config.toml` under `CODEX_HOME` and loads `.codex/config.toml` for a trusted project. Project instruction discovery uses `AGENTS.md`, and repository skills live in `.agents/skills`. Optional CLI execution rules use `rules/*.rules` next to an active config layer. Pharaohs installs project instructions and skills. It does not install Codex execution-policy `.rules` files. [Config reference](https://learn.chatgpt.com/docs/config-file/config-reference), [Project instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md), [Skills](https://learn.chatgpt.com/docs/build-skills), [Codex rules](https://learn.chatgpt.com/docs/agent-configuration/rules)

Codex discovers `.codex/hooks.json` on trusted projects. For Pharaohs' matched paths, the event is `PreToolUse`, its tool name is `Bash` or `apply_patch`, and the command is in `tool_input.command`. A command hook can reply with `hookSpecificOutput.permissionDecision: "deny"`. An `ask` reply is unsupported. The documented configuration has no Codex `onFailure` switch. Timeouts and hook failures can let calls through. Windows registrations can use `commandWindows`. [Codex hooks](https://learn.chatgpt.com/docs/hooks)

The installed Windows build warns that it skips PATH helper binaries when `CODEX_HOME` is under the system temp directory. It still ran its help, config, MCP listing and unauthenticated exec commands there. The model tool path under that temporary home remains untested. [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode), [MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
