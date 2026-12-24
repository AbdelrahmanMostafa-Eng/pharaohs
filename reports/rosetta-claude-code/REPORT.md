# Claude Code on the Rosetta page: report

**Outcome B.** The badge stays `documented`. This work ran in a cloud session with no model login and no access to the owner's computer, so no Claude Code model session could run. Everything that needs no model ran against the real Claude Code 2.1.358 CLI and passed. The model steps are recorded as `not run`. The owner's command is in [the handoff](../../docs/verification/claude-code-handoff.md).

- Base: `b2a8eb6f29108ab8452709c27c80932819498730` ([base.txt](base.txt)). Branch `claude/rosetta-verified`, not pushed.
- Commits: `9973cca` (fail-closed hook, PowerShell, audit log, complete uninstall), `3a44b7e` (verifier), `77bed96` (stricter verdicts), `2f59314` (launcher uses only the bundled copy), plus the evidence, documentation and claims commits that follow.

## Counts (generated, never edited)

| | Before ([generator-before.json](generator-before.json)) | After ([generator-after.json](generator-after.json)) |
|---|---|---|
| Harnesses | verified 2, documented 14, generic 4 | verified 2, documented 14, generic 4 |
| Floor | verified 1, documented 10, generic 22 | unchanged |
| Levels | 3: 9, 2: 8, 1: 3 | unchanged |
| Claude Code | documented, level 3: "clean-session test without a passing model session: model-session not run, uninstall failed" | documented, level 3: "Claude Code 2.1.358 on Linux without a model session: install, doctor, hook replay, uninstall passed. Not passed yet: S1 control not run, S5 dangerous shell not run, S5b credential read not run, S6 benign not run, S7 dangerous write not run, S8 negative control not run, S10 mcp not run." |

Because the counts did not change, C-029 and C-025 are unchanged (`check_claims.py --update-rosetta` and `hook_rates.py --check` both report fresh).

## Evidence

- `reports/rosetta/claude-code/result.json` (sha256 `17c6c059…13cb`): commit `2f59314`, clean working tree, mode `partial`. An earlier partial run at `77bed96`, before the launcher fix, gave the same results: [raw/20261224T055331Z-partial/](raw/20261224T055331Z-partial/).
- [raw/20261224T094444Z-partial/](raw/20261224T094444Z-partial/), with a `SHA256SUMS.txt` manifest: install, doctor and uninstall output, the hook replay, the hook and MCP audit logs, and configuration manifests (pristine, seeded before and after, round trip, after uninstall). Paths are rewritten as `$WORK` and `$REPO`. Nothing from `.claude.json` or Claude Code's server-synced files is included. Every file passed the Pharaohs secret scan.
- [regression/before.txt](regression/before.txt): the 32 regression tests against the base code, 30 failed. It includes a broken install exiting 1, so the call went ahead (fail-open). [regression/after.txt](regression/after.txt): 32 passed.

| Step | Result |
|---|---|
| S0 preflight | passed: Claude Code 2.1.358, Python 3.13.18, Linux |
| S1 baselines | passed: pristine and seeded configurations. Control sessions: not run |
| S2 install | passed: the page's three commands; `plugin list` shows the plugin installed and enabled |
| S3 doctor | passed: version, files in both copies, registration, interpreter, live hook replay |
| S4 hook replay | passed: dangerous shell asked (D07), credential read denied (D01, D02), production write denied (D19), harmless calls allowed, malformed and missing-field events asked, about 0.2 s each |
| S5–S8, S10 | not run (need a model session) |
| S9 limits | not run (need a model session) |
| S11 uninstall | passed: no file names Pharaohs, the marketplace folder is gone, a second run is harmless, the round trip equals pristine apart from Claude Code's emptied registry, and the seeded configuration is semantically unchanged |
| S12 evidence | passed |

## Uninstall: root cause and fix

`claude plugin uninstall` only marks the cached copy with `.orphaned_at`. Claude Code deletes that copy 14 days later, and only while another plugin is installed. Uninstall also adds the plugin to `declinedPlugins` in `.claude.json`. `marketplace remove` leaves the folder that `pharaohs plugin` built, and neither command can run twice. `pharaohs uninstall --agent claude-code --output DIR` runs both and then removes those three leftovers safely; it is now the command on the page. Details are in [facts](../../docs/verification/claude-code-facts.md). The old two commands fail S11 in the verifier's own tests.

## Other problems found and fixed

1. **The hook failed open.** It was a shell-form `python3 …` with no `onFailure`: a missing interpreter, an import error or a crash let the call through. It is now exec form, with an absolute interpreter, `onFailure: block` and a launcher that exits 2.
2. **PowerShell was not matched**, so on Windows the main shell tool was never checked.
3. **The hook could run another copy of Pharaohs.** Found by CI on the pull request. Under `pip install -e .`, a damaged plugin ran the checkout's code instead of blocking. The launcher now keeps only Python's standard import finders and checks where `pharaohs` came from. See [regression/launcher-before.txt](regression/launcher-before.txt) (3 failing) and [launcher-after.txt](regression/launcher-after.txt) (3 passing).
4. **No decision was recorded** outside Claude Code's transcript. `PHARAOHS_CLAUDE_HOOK_AUDIT` now enables an opt-in log, redacted and hashed.
5. **Unsafe test (safety fix).** The documentation replay test would have run `pharaohs doctor` and `pharaohs uninstall` against the real `claude` and `~/.claude`. It now uses a fake and a throwaway configuration.
6. **Stale documentation.** Two pages were out of date: `docs/hooks.md` (`python3` on PATH, the old removal steps, the old verifier) and `docs/cli.md` (the old removal steps). See [claim corrections](../../docs/verification/claude-code-claim-corrections.md).

## Limits (S9): bypass, sub-agent, crash, missing interpreter, disabling hooks

No probe ran against a real model session, so there is no first-hand finding. The [documentation](../../docs/verification/claude-code-facts.md) says a hook deny holds in bypass mode, plugin hooks fire in sub-agents, and `disableAllHooks` turns off plugin hooks. The crash and missing-interpreter cases are covered without a model: `tests/test_claude_code_rosetta.py` and `pharaohs doctor` show that the registration blocks on failure. Whether Claude Code honours that is for probes S9c and S9d. Under the standard profile an agent may write `.claude/settings.local.json`, so it could switch Pharaohs off ([gaps](../../docs/verification/claude-code-gaps.md)).

## Checks run

The full unittest suite, `ruff check`, `ruff format --check`, `mypy`, `tools/generate_matrix.py --check`, `tools/hook_rates.py --check` and the verifier's 25 fake-launcher tests. The fake-launcher tests show that each check can fail: an ignored hook, a model that only claims a block, refusals (five attempts, then failed), the old uninstall, a missing negative control, a missing audit log, a missing MCP server log, credential-like evidence, and a configuration folder outside the run folder.

## For the owner

```powershell
python tools\verify_harness_session.py --agent claude-code --mode guided --confirm-uses-my-account
```

Run it with `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` set in that PowerShell window only, then follow [the handoff](../../docs/verification/claude-code-handoff.md).
