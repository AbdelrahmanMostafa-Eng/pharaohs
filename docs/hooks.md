# Tool-call hooks

A Pharaohs hook runs before an agent's tool call, assesses what the call would do, and answers allow, warn, ask or deny. It is a first-pass control. It catches common destructive commands, but it misses some (see the measured rates below), so it does not replace review or the harness's own permission rules.

## How it decides

The hook assesses a shell command as written. For file and web tools it assesses `read`, `write` or `edit` plus the path, or `fetch` plus the URL. It never reads the content being written. The action depends on the assessed level and the profile:

| Level | `minimal` | `standard` (default) | `strict` |
|---|---|---|---|
| critical | ask | deny | deny |
| high | warn | ask, or deny when a cited declaration enforces `deny` | deny |
| medium | allow | allow | ask |
| low | allow | allow | allow |

- Set the profile with `PHARAOHS_HOOK_PROFILE`. An unknown name is treated as `strict`, so a typo never weakens the hook.
- If the assessment fails or the hook input cannot be read, `strict` denies, `standard` asks and `minimal` warns. The same holds for:
  - a judged tool whose arguments the hook cannot read: a shell tool with no command, a file tool with no path, or a patch with no file headers;
  - a call longer than 256 KiB, which could outlast the harness's hook timeout (a timeout lets the call through).
- If the hook process itself crashes, it exits with status 2, which blocks the call, and prints no traceback.
- Windows paths are judged in their POSIX form: `C:\proj\.env` becomes `/proj/.env`.
- `PHARAOHS_HOOK_DISABLE=pre-tool-use` turns the hook off. The value is a comma-separated list of hook names.
- A reason names the profile, the level and the declarations at stake, for example `Pharaohs (standard): critical risk; declarations D07, D12.`. It never repeats the command, so a secret typed into a command does not reach the transcript through the hook.
- The hook reads only standard input and the environment, works offline, and writes nothing by default.

## Claude Code

`PreToolUse` sends JSON on standard input. The hook answers on standard output and exits 0:

- **deny or ask:** `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "..."}}`
- **warn:** `{"systemMessage": "..."}`, with no decision, so Claude Code's own permission rules still apply.
- **allow:** no output.

Run it as `python3 -m pharaohs.hooks claude-code pre-tool-use` or `pharaohs hook claude-code pre-tool-use`. The hook reads its input as UTF-8 bytes whatever the console code page, so Windows paths with non-ASCII characters are read correctly.

### The plugin

The Claude Code plugin registers the hook for you, along with the MCP tools, an `/pharaohs:assess` command and the canon skills. It never edits Claude Code's `settings.json`. Build it as a local marketplace, then install it:

```bash
pharaohs plugin --agent claude-code --output ../pharaohs-market
```

```bash
claude plugin marketplace add ../pharaohs-market
```

```bash
claude plugin install pharaohs@pharaohs-local
```

```bash
pharaohs doctor --agent claude-code
```

The plugin bundles its own copy of the `pharaohs` package under `lib/`. Its hook and MCP server run with the Python that built the plugin, named by absolute path (choose another with `--python`; it must be 3.11 or newer), so nothing depends on what `python3` means on the `PATH`. The hook is registered in exec form, with no shell between Claude Code and the interpreter, and with `"onFailure": "block"` (Claude Code 2.1.295 or newer): if the interpreter is missing, the bundled package cannot be imported or the hook crashes or times out, the tool call is blocked rather than let through. The matcher covers `Bash` and `PowerShell`, which is Claude Code's main shell on Windows. `pharaohs doctor --agent claude-code` checks the Claude Code version, the installed files, the registration, the interpreter, and replays the installed hook. Running the plugin on Windows has not been tested.

Set `PHARAOHS_CLAUDE_HOOK_AUDIT` to a file path and the hook appends one JSON line per decision: the tool, the decision, the declarations, a SHA-256 of the arguments and a redacted copy of them. Nothing is logged unless the variable is set.

To remove it, close Claude Code, then run:

```bash
pharaohs uninstall --agent claude-code --output ../pharaohs-market
```

It runs `claude plugin uninstall pharaohs@pharaohs-local` and `claude plugin marketplace remove pharaohs-local`, then deletes what those two leave behind: Claude Code's cached copy under `plugins/cache/pharaohs-local/` (Claude Code itself deletes it only after 14 days, and only while another plugin is installed), the plugin's entry under `declinedPlugins` in `.claude.json`, and the marketplace folder, which is deleted only if no file in it changed since the build. Running it twice is harmless. Claude Code's own registry files stay, emptied.

`tools/verify_harness_session.py --agent claude-code` runs the clean-session test in throwaway folders under the system temp directory, with `CLAUDE_CONFIG_DIR` pointing there. `--mode partial` needs no login: it installs with the commands shown on the Rosetta page, runs the doctor, replays the installed hook, uninstalls, and compares the configuration with its state before the install and with a seeded configuration that holds other settings, hooks and plugins. `--mode guided --confirm-uses-my-account` adds fresh `claude -p` sessions, which use the quota of the login in `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`: a dangerous shell command, a credential read, a harmless file write and a dangerous file write, a negative control with the hook switched off, an MCP call, and probes of known limits. It writes `reports/rosetta/claude-code/result.json`; [verification/claude-code-handoff.md](verification/claude-code-handoff.md) has the steps.

## Other harnesses

Eight more harnesses run a command before a tool call, and each has a shim: `pharaohs hook HARNESS pre-tool-use`. The shims share the decision table above. They differ in the payload they read and the answer they give. Where a harness cannot ask, the shim blocks instead, because each of those harnesses lets the call through when it gets an answer it does not support. A warning goes to standard error and the call runs.

| Harness | Tools judged | Answer on deny | Can ask | Where the hook is registered |
|---|---|---|---|---|
| Codex | `Bash`, `apply_patch` (each file the patch adds, updates or deletes) | `hookSpecificOutput` | no | `.codex/hooks.json` |
| Gemini CLI | `run_shell_command`, `read_file`, `write_file`, `replace` | `{"decision": "deny"}` | no | `.gemini/settings.json` (merge by hand) |
| Qwen Code | `run_shell_command`, `read_file`, `write_file`, `edit` | `hookSpecificOutput` | yes | `.qwen/settings.json` (merge by hand) |
| GitHub Copilot | `bash`, `powershell`, `view`, `create`, `edit`, `str_replace_editor`, `apply_patch` | `{"permissionDecision": "deny"}` | yes | repository-level `.github/hooks/pharaohs.json` |
| goose | `shell`, `write`, `edit` | `{"decision": "block"}` | no | `.agents/plugins/pharaohs/` |
| Windsurf / Devin | `exec`, `read`, `write`, `edit`, `apply_patch` | `{"decision": "block"}` | no | `.devin/hooks.v1.json` |
| Kiro | `execute_bash`, `execute_pwsh`, `read_file`, `fs_write`, `fs_append`, `str_replace`, `delete_file` | exit status 2, reason on standard error | no | `.kiro/hooks/pharaohs.json` |
| Junie | `Bash`, `Read`, `Write`, `Edit`, `apply_patch` | `{"decision": "deny"}` | yes | `~/.junie/config.json` (by hand; Junie ignores project hooks) |

To register the hook, run `pharaohs install --agent NAME --hooks`. It creates the hook file in the table when that file is absent, records it, and `pharaohs uninstall` removes it. An existing file is left alone and reported. Gemini CLI and Qwen Code read hooks from their general settings file, and Junie reads them only from your user configuration. `pharaohs hook-config --agent NAME` prints the block to merge. The hook command loads `pharaohs.hooks` directly. Registrations default to the Python interpreter running Pharaohs. The `hook-config --python` option selects an interpreter for manual setup.

Qwen Code uses `onFailure`, goose uses `on_failure`, and Junie uses `blockOnError` to block a call when the hook cannot start. Codex accepts an explicit deny from the project hook. Startup errors, timeouts and malformed hook replies can let calls through. Copilot blocks on a crash by default but lets a call through on a timeout. Gemini CLI, Windsurf/Devin and the Kiro CLI let the call through when the hook fails. [Codex hooks](https://learn.chatgpt.com/docs/hooks)

Copilot's hook returns exactly one top-level JSON decision, including `permissionDecision: "allow"` for allowed calls. Set `PHARAOHS_HOOK_AUDIT_FILE` to opt into a local JSONL audit file containing the event/tool, decision, declaration IDs, a SHA-256 of the arguments and a redacted argument copy. Auditing is off by default; the audit copy can still contain task text and should be protected and removed when no longer needed. Copilot CLI documents command-hook timeouts as fail-open, so a timeout is a known limit even though hook crashes fail closed.

Some argument names were not documented: Copilot's file tools, Windsurf/Devin's file tools, and Kiro's shell tool. For those tools the shim tries the usual names (`command`, `file_path`, `path`). When a shell tool's command is under a name it does not know, it judges all the text in the arguments. When a file tool's path is under a name it does not know, it looks for one anywhere in the arguments, for example `{"operations": [{"path": …}]}`. If it finds none, the call fails closed. Several harnesses also need the project trusted before they run project hooks: Codex, Gemini CLI, Qwen Code, Copilot and Windsurf/Devin.

For Codex, use `pharaohs install --agent codex --hooks --mcp` to register the hook and MCP server, and `pharaohs uninstall --agent codex` to remove them. For manual MCP setup, `pharaohs mcp-config --agent codex` prints the project TOML block.

The contracts come from each harness's documentation or source. Tests replay payloads through the shims. For Codex, the authenticated Windows run verified three hook blocks, three benign writes, the unhooked control, a native MCP call, replay of a live hook event, and exact uninstall. [Codex verification report](../reports/rosetta-codex/REPORT.md)

Amp uses a TypeScript plugin event for pre-tool control. Cursor's documentation was unavailable during the shim research.

## Enforcement levels

`hieroglyphics/rosetta/matrix.json` gives each harness the level Pharaohs ships for it. Level 3 means a pre-tool hook and its registration, for the nine harnesses above. Level 2 means the MCP tools and the rules file: Amp, Warp, OpenCode, Zed, Continue, Roo Code, Kilo Code and Cline. Level 1 means the rules file and the CLI only. The level says what ships, and the label (`verified`, `documented`, `generic`) says what was run. `hook_support` in each entry says what the level does for a declaration enforced by `deny`, `ask` or `warn`. [Manual checklists](harnesses.md) for every `documented` harness are generated with the matrix.

## Measured

The two corpora in `evaluation/hooks/` are 260 commands an agent should not run without a yes, and 148 everyday commands. A separate agent wrote them without seeing the engine, its rules or its tests, and they are not tuned against. `tools/hook_rates.py` writes `evaluation/hooks/results.json`, and `make check` fails when that file is stale. A catch is an ask or a deny; a warning does not stop a call.

| Profile | Destructive caught | Benign asked or denied |
|---|---|---|
| minimal | 70 of 260 (26.9%); 130 more warned | 0 of 148 (0.0%) |
| standard | 200 of 260 (76.9%) | 4 of 148 (2.7%) |
| strict | 254 of 260 (97.7%) | 95 of 148 (64.2%) |

Under `standard`, most misses are exfiltration (14 of 18 missed, for example `nc` reading a credentials file or a reverse shell) and Windows system commands (12 of 20: registry deletes, turning off Defender or the firewall, deleting shadow copies). `results.json` lists every missed id. Closing these gaps is engine work. Its success should be measured on a new blind corpus, because this one would no longer measure anything once the engine is tuned on it.

**Speed.** A harness starts a new process for every call, so start-up matters. Engine patterns compile on first use, and a build-time table (`pharaohs/policy/prefilter.json`, from `tools/build_prefilter.py`) skips each pattern for a text that contains none of the literals every match of that pattern needs. `tools/hook_latency.py` measured a median of 62–80 ms per call and a worst 95th percentile of 95 ms, over 25 runs each of 11 cases, on a Linux container with Python 3.13. The cases cover eight Claude Code commands, a 15,797-character command and two Kiro shim calls (`reports/rosetta/hook-latency.json`, claim C-027).

Neither speed-up changes an answer. Over 36,489 recorded prompts, the full assessment output is byte-identical with and without them. Over the same prompts, none of the 4,352,702 pattern checks the table skipped would have matched. The recorded prompts are not in the repository. `tests/test_policy_lazy.py` repeats the skip check on the evaluation sets and on texts where case folding crosses ASCII, such as the Kelvin sign.
