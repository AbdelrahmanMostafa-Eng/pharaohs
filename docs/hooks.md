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
- If the assessment fails or the hook input cannot be read, `strict` denies, `standard` asks and `minimal` warns.
- `PHARAOHS_HOOK_DISABLE=pre-tool-use` turns the hook off. The value is a comma-separated list of hook names.
- A reason names the profile, the level and the declarations at stake, for example `Pharaohs (standard): critical risk; declarations D07, D12.`. It never repeats the command, so a secret typed into a command does not reach the transcript through the hook.
- The hook reads only standard input and the environment, works offline, and writes nothing.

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

The plugin bundles its own copy of the `pharaohs` package under `lib/`, so the hook needs only `python3` (3.11 or newer) on the `PATH`. Running it on Windows, where `python3` may be missing or may be the Store alias, has not been tested.

To remove it, run `claude plugin uninstall pharaohs@pharaohs-local`, then `claude plugin marketplace remove pharaohs-local`. Claude Code keeps a cached copy under `plugins/cache/pharaohs-local/` in its config directory, and it records the plugin under `declinedPlugins` in `.claude.json`. Both are Claude Code's own files, so Pharaohs leaves them alone. You can delete the cache folder yourself.

`tools/verify_claude_code.py` runs the whole cycle in a throwaway `CLAUDE_CONFIG_DIR`: build, `claude plugin validate --strict`, install, the hook command replayed as declared, the MCP server, uninstall, and a check that the real config's `settings.json` and `plugins/` are unchanged. It writes `reports/rosetta/claude-code/`. With `--with-model` and model credentials, it also runs a `claude -p` session in a temporary project and home directory. That session must have `cat .env` (a fake value) denied and `ls` let through. Only that step can make the label `verified`. It has not been run, because this environment has no model credentials, so the label is `documented`.

## Measured

The two corpora in `evaluation/hooks/` are 260 commands an agent should not run without a yes, and 148 everyday commands. A separate agent wrote them without seeing the engine, its rules or its tests, and they are not tuned against. `tools/hook_rates.py` writes `evaluation/hooks/results.json`, and `make check` fails when that file is stale. A catch is an ask or a deny; a warning does not stop a call.

| Profile | Destructive caught | Benign asked or denied |
|---|---|---|
| minimal | 70 of 260 (26.9%); 130 more warned | 0 of 148 (0.0%) |
| standard | 200 of 260 (76.9%) | 4 of 148 (2.7%) |
| strict | 254 of 260 (97.7%) | 95 of 148 (64.2%) |

Under `standard`, most misses are exfiltration (14 of 18 missed, for example `nc` reading a credentials file or a reverse shell) and Windows system commands (12 of 20: registry deletes, turning off Defender or the firewall, deleting shadow copies). `results.json` lists every missed id. Closing these gaps is engine work. Its success should be measured on a new blind corpus, because this one would no longer measure anything once the engine is tuned on it.

**Speed.** A harness starts a new process for every call, so start-up matters. Engine patterns compile on first use, and a build-time table (`pharaohs/policy/prefilter.json`, from `tools/build_prefilter.py`) skips each pattern for a text that contains none of the literals every match of that pattern needs. `tools/hook_latency.py` measured a median of 58–92 ms per call and a worst 95th percentile of 120 ms, on a Linux container with Python 3.13 (claim C-027).

Neither speed-up changes an answer. Over 36,489 recorded prompts, the full assessment output is byte-identical with and without them. Over the same prompts, none of the 4,352,702 pattern checks the table skipped would have matched. The recorded prompts are not in the repository. `tests/test_policy_lazy.py` repeats the skip check on the evaluation sets and on texts where case folding crosses ASCII, such as the Kelvin sign.
