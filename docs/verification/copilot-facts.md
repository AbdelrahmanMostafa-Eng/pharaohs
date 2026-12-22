# GitHub Copilot facts and verification boundary

Recorded on the Windows owner workstation on 2026-12-22. Documentation facts below are distinguished from
runtime observations; documentation does not count as a clean-session test.

## Local environment checks

| Check | Command | Result |
|---|---|---|
| Host | PowerShell `$PSVersionTable` / Python `platform.platform()` | Windows 11; Python 3.14.7. |
| Current branch | `git branch --show-current` | `github-copilot/rosseta-verified`. |
| Copilot launcher | `Get-Command copilot` | A VS Code `copilot-shim` launcher is on PATH. |
| CLI version | `copilot --version` | `GitHub Copilot CLI was not found. Run copilot in a terminal to install it, or see https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli` |
| VS Code | `code --version` | `1.149.1`. |
| VS Code extension | `code --list-extensions --show-versions` filtered to `GitHub.copilot` | Not found. |
| Cloud-agent markers | Check only whether `COPILOT_AGENT_PROMPT`, `GITHUB_COPILOT_API_TOKEN`, and `GITHUB_ACTIONS` are set | All absent; this is a local Windows session, not a cloud agent. |
| Copilot home | Check only whether `COPILOT_HOME` is set | Unset. Its value and the real `~/.copilot` directory were not read. |
| Network | Fetch the official documentation listed below | Documentation pages were reachable. A guessed hook how-to URL returned 404 and was not used as evidence. |

The version command failed because the VS Code shim could not find the GitHub Copilot CLI. No Copilot model session,
authentication probe, or quota-consuming operation was attempted. No credential value was read, printed, copied,
or saved. No VS Code settings or real Copilot configuration were inspected.

## Official documentation facts (not runtime-tested here)

Sources: [Copilot hooks reference](https://docs.github.com/en/copilot/reference/hooks-reference),
[Copilot CLI configuration directory](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference),
[Copilot CLI command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference),
[CLI tool permissions](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/allowing-tools),
[VS Code agent hooks](https://code.visualstudio.com/docs/agent-customization/hooks), and
[VS Code custom instructions](https://code.visualstudio.com/docs/agent-customization/custom-instructions).

- CLI user data defaults to `~/.copilot`; `COPILOT_HOME` relocates it. Documented contents include
  `settings.json`, `mcp-config.json`, `skills/`, `hooks/`, and internal `config.json`. The CLI reads personal
  hooks from `$COPILOT_HOME/hooks/*.json` and repository hooks from `.github/hooks/*.json`.
- Repository instructions include `.github/copilot-instructions.md` and `AGENTS.md`. The Copilot CLI reference
  also documents personal instruction files under the Copilot home. Skills are documented under the user
  `skills/` directory; the generated project skills location has not been accepted by a live CLI in this run.
- Project MCP configuration can be stored in `.github/mcp.json`; user MCP configuration is in `mcp-config.json`.
  Definitions are keyed by name under `mcpServers`. The adapter merges its `mcpServers.pharaohs` entry into the
  project file without replacing other JSONC content.
- Hook configuration is JSON with `version: 1`; command hooks support `preToolUse`, `bash`, `powershell`,
  `command`, and (CLI only) `exec` plus `args`. Do not combine `exec` with shell command fields.
  `timeoutSec` defaults to 30 seconds. The adapter sets it to 30.
- CamelCase `preToolUse` input uses `toolName` and `toolArgs`. PascalCase `PreToolUse` input uses the VS Code
  compatible `hook_event_name`, `tool_name`, and `tool_input` fields. The shim handles both shapes.
- A `preToolUse` response may set `permissionDecision` to `allow`, `deny`, or `ask`; deny requires
  `permissionDecisionReason`. Cloud treats `ask` as deny. CLI autopilot also cannot prompt for `ask`.
- Copilot CLI command-hook crashes/non-zero exits fail closed for `preToolUse`; timeouts are documented as
  fail-open. Invalid hook configuration can be skipped, while invalid runtime output and input behavior have not
  been tested against an installed CLI.
- Repository hooks require workspace admission/trust. A narrowly scoped `--allow-tool` can allow the sentinel
  command for the CLI session; broad allow-all flags are not used. Permission option behavior was not exercised.
- VS Code's documentation says the Copilot harness shares the hook format with Copilot CLI and offers Workspace
  and User hook sources. The VS Code Copilot extension is not installed here, so this remains documentation only.
- Cloud agent hooks are loaded from repository `.github/hooks/*.json`; only `bash` or `command` entries are
  honored. Tool permissions are pre-granted and `ask` is treated as deny. The CLI's `powershell` entry is not a
  cloud hook. The cloud agent was not tested.
- The hook reference says subagent hook events include agent identity fields, but whether this adapter's
  `preToolUse` hook fires for a delegated tool call was not tested.

## Windows commands actually run

```powershell
Get-Command copilot
copilot --version
code --version
code --list-extensions --show-versions
python tools\verify_harness_session.py --agent copilot --mode fake
python -m unittest tests.test_verify_copilot tests.test_adapters.CopilotMergeTests tests.test_hook_harnesses.CopilotTests tests.test_hook_harnesses.BlockDecisionTests tests.test_hook_files
```

The fake verifier ran install, doctor, direct hook payloads, audit checks, idempotence, and plain/seeded inverse
checks inside a disposable system-temp directory. It did not launch a fake or real Copilot executable.
