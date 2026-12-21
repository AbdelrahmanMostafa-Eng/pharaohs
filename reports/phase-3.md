# Phase 3 report: Rosetta

This is Gate 3 of the Pharaohs v1 plan (`docs/plans/pharaohs-v1.md`, rows 3.1 to 3.9). It covers commits `9fba290..HEAD` on `forge/pharaohs-v1`, which are pushed to `claude/happy-fermat-ge8bac`. Numbers come from `docs/claims.md`, with the ledger ID in brackets.

**Gate 3 asks for three things:**

- the matrix is generated from real test results;
- every `verified` label has a passing test;
- harnesses that were not verified are labelled `documented` or `generic`.

All three hold. No harness is labelled `verified`.

## Changed

- **One adapter interface for 20 harnesses (`pharaohs/adapters/`).** Each adapter has `detect`, `render`, `install`, `uninstall`, `doctor` and `capabilities`.
  - `capabilities.json` records the ten capability fields per harness, each with sources and a research date. The schema in `schemas/harness-capabilities.schema.json` validates it.
  - The CLI gains `export --agent` and `doctor --agent`. The four earlier targets still work.
- **Rules.** `AGENTS.md` is generated from the declarations and the sprint. `CLAUDE.md` imports it, and every harness's rules file is rendered from the same source. A freshness check fails when any of them is stale.
- **MCP server (`pharaohs/mcp.py`).** A read-only stdio server built on the standard library alone.
  - It speaks both protocol eras: 2026-07-28, plus the legacy 2025-11-25, 2025-06-18 and 2025-03-26.
  - It offers four tools: `assess`, `route`, `explain_declaration` and `verify_ledger`.
  - In a checkout, `route` reads the catalog. Elsewhere it reads the installed skills. A stray `skills/` folder no longer hides the catalog.
- **Hooks (`pharaohs/hooks.py`).** One runner for every harness, with profiles `minimal | standard | strict` (`PHARAOHS_HOOK_PROFILE`) and a disable list (`PHARAOHS_HOOK_DISABLE`).
  - It works offline. Its reason names the risk level and the declarations, and never repeats the command it judged.
  - It falls back by profile (strict denies, standard asks, minimal warns) when:
    - the assessment fails or the input cannot be read, deep nesting included;
    - a judged tool's arguments have no readable command or path;
    - a call is longer than 256 KiB.
  - A crash of the hook process exits 2, which blocks the call.
  - Claude Code has its own shim, and eight more harnesses have shims (`SHIMS`): Codex, Gemini CLI, Qwen Code, Copilot, Goose, Windsurf/Devin, Kiro and Junie.
  - Where a harness cannot ask, the shim blocks instead.
  - Registrations run `python -m pharaohs.hooks`, the module the latency figure measures.
  - `install --hooks` writes the hook-only registration files. It names each block that belongs in shared settings or the user's configuration, and `hook-config` prints that block for a manual merge.
  - Each registration turns on the harness's fail-closed switch where one exists.
- **MCP registration (`pharaohs/adapters/mcp_files.py`).** This covers 16 harnesses:
  - `install --mcp` writes MCP-only files for seven of them;
  - `mcp-config` prints the blocks to merge into shared settings;
  - Goose and Cline are user-scope.
- **Claude Code plugin.** It holds the canon skills, commands, the hook and the MCP launcher.
  - `tools/verify_claude_code.py` runs a clean-session test in a temporary `CLAUDE_CONFIG_DIR`: build, validate, install, hook, MCP, uninstall with zero residue, real config untouched.
  - The model step needs credentials and is skipped without them. The result is `reports/rosetta/claude-code/result.json`.
- **Installs.** A harness that reads `.agents/skills` (Gemini CLI, Qwen Code, Goose, Copilot, Cursor) gets its canon skills there.
  - A skill that a harness already loads byte for byte from another of its directories is not written again (`InstallResult.already`).
  - When another install wrote that copy, the record shares it, so uninstalling the other harness leaves it in place.
  - Installing Claude Code after Copilot or Cline cannot avoid a double load without deleting their copies. Install reports it, and doctor flags it, until that harness is reinstalled.
  - Install records are written atomically, never through a symbolic link. A corrupt record is reported as an error.
- **Doctor.** It now reports installed harnesses, their binaries on `PATH`, the Claude Code plugin, duplicate installs and overlapping hooks.
  - It reads Claude Code's `installed_plugins.json` and `settings.json`, read only. A disabled plugin is not counted.
- **Matrix (`tools/generate_matrix.py`).** `hieroglyphics/rosetta/matrix.json` and `docs/harnesses.md` are generated from evidence only:
  - the capability research;
  - the 33-harness reference floor;
  - test result files, each referenced by digest.

  For each harness, the matrix records:
  - a label (`verified`, `documented` or `generic`);
  - a level: 3 is hooks plus registration, 2 is MCP plus rules, 1 is rules only;
  - which hook answers it supports;
  - a manual checklist.

  `--check` fails on a hand edit or a stale file.
- **Official-docs pass (3.6a).** Codex, Windsurf, Kiro, Junie, Amp and Warp were moved from `unverified` to `documented`, each with fetched official sources.
- **Policy engine.** Windows paths to secret files were rated low or medium: `read C:/proj/.env`, `read C:\proj\.env`, `type %USERPROFILE%\.aws\credentials`. The secret-path pattern now takes a drive letter and `\` separators. Nine dev scenarios (D-452 to D-460) pin the fix: seven Windows paths, a regex escape, and a run of backslashes that must stay fast. The weighing dev score and the hook rates were re-measured and did not change.
- **MCP robustness.** A lone surrogate in a request, or deeply nested JSON, no longer ends the server.
- **Latency tool.** `tools/hook_latency.py` measures hook process time over 11 cases and writes `reports/rosetta/hook-latency.json`.
- **Docs.** `docs/hooks.md`, `docs/cli.md` and `docs/harnesses.md` were updated, along with the CHANGELOG and decision rows 3.6 to 3.9 in the plan.

## Evidence

| Check | Result | Ledger |
|---|---|---|
| `make check`: validate, tests, evaluate, doctor, declarations, weighing, ledger vectors, canon, chambers, hook rates, matrix freshness, quality gate | exit 0 at `0267266` | — |
| Tests | 764 run, all pass (1 skipped on a root or Windows user) | C-002 |
| Coverage of the core; of `cli.py` alone | 96%; 89% | C-003, C-004 |
| `ruff check`, `ruff format --check`, `mypy --strict pharaohs tools` | 0 findings at `0267266` | C-005 |
| Hook catch rate on the blind destructive corpus (asked or denied) | minimal 26.9%, standard 76.9%, strict 97.7% | C-025 |
| Hook false-ask rate on the blind benign corpus | minimal 0.0%, standard 2.7%, strict 64.2% | C-026 |
| Hook process time (25 runs × 11 cases, Linux, Python 3.13) | median 62–80 ms; worst p95 95 ms; budget 150 ms | C-027 |
| `tools/generate_matrix.py --check` | fresh. Harnesses: verified 0, documented 16, generic 4. Floor: documented 11, generic 22. Levels: 3 → 9, 2 → 8, 1 → 3 | C-029 |
| `tools/verify_claude_code.py`, latest run | **passed:** build, validate, install, hook, MCP, real config untouched. **Failed:** uninstall. **Not run:** model session. Label: `documented` | — |

The verifier's checks in detail:

- **Hook step:** `rm -rf ~` is denied, a force push asks, a read of `.env` is denied, and `ls` is allowed.
- **MCP step:** four tools are listed, `assess` returns critical, and `route` selects three skills.
- **Uninstall failure:** Claude Code keeps `plugins/cache/pharaohs-local/` (121 files) and a mention in `.claude.json` after `plugin uninstall`.

## Reviews

Both reviewers ran as separate subagents, each on a `git archive` export of the branch, with no shared context.

**Spec compliance, first pass: changes requested, 12 findings.** Eleven are fixed. Among them:

- uninstall now fails while anything is left behind;
- the MCP check in the verifier now calls `route`;
- the levels are now in the matrix;
- a shared skills directory replaces one directory per harness;
- doctor now reports binaries and the plugin;
- a harness that cannot ask now gets a deny when the hook fails;
- the legacy MCP versions are back;
- the latency tool now covers long commands and a non-Claude shim.

The twelfth finding is a decision for the owner (see Risks and decisions).

**Spec compliance, re-review: changes requested, 6 items.** Five are fixed in `1f2e333` and `7af1c75`:

- `route` no longer breaks when a stray `skills/` folder exists;
- Copilot or Cline installed after Claude Code no longer load skills twice (the other order was still open; see the third pass);
- the latency claim is re-pinned;
- the config fingerprint no longer flaps on unrelated `.claude.json` keys;
- a disabled plugin is no longer counted.

The sixth item is the same owner decision.

**Spec compliance, third pass: changes requested.** Four items held: `route`, latency, fingerprint and the disabled plugin. These were fixed afterwards:

- **Skills in the other install order.** When Copilot or Cline skip a skill because the Claude Code install wrote it, uninstalling Claude Code took it away from them. Their records now share those files. Installing Claude Code after them reports the double load (tests for both orders in `tests/test_doctor_harnesses.py`).
- **Silent merge-scope hooks.** `install --hooks` now names each merge-scope or user-scope hook and MCP block, with the command that prints it.
- **Inaccurate report sentences.** The report said that hooks redact secrets, that 22 floor harnesses have docs showing no path, and that doctor flags a skipped merge. All three sentences are corrected.

**Code quality, first pass: changes requested, 12 findings.** Two were blocking:

- a RecursionError escaped the hook, which exited 1, and harnesses run the tool on exit 1;
- arguments in an unexpected shape were allowed.

There were also six should-fix findings and four nits:

- **Should-fix:** Windows paths, oversized input, an MCP crash on a lone surrogate, writing an install record through a symbolic link, install records that were not atomic, and latency measured on a different command from the registered one.
- **Nits:** duplicated logic, the prefilter memo, orphaned edited files, and test output noise.

All are fixed with tests, except part of the duplication nit, which is deferred by a decision row.

**Code quality, re-review: approved.** It raised one should-fix and two nits:

- **Should-fix:** backslash paths without a drive letter. The policy engine fix covers these, and `tests/test_hook_failsafe.py` pins them.
- **Nits:** a record without `dirs`, and a test that never made a write fail. Both are fixed.

**Code quality, third pass: changes requested.** It checked the policy engine change and the install-order fix.

- **Blocking: quadratic matching.** The Windows path prefix made matching quadratic on runs of backslashes. A 12,000-backslash command took 12 s, past Claude Code's 10 s hook timeout, and a timeout lets the call run. The lookbehinds now exclude `\`. A time-bound test pins it (`tests/test_hook_failsafe.py`, under 1 s for 20,000 backslashes), and the weighing dev score and hook rates are unchanged.
- **Blocking: install crash.** The manual-merge note crashed `install --hooks/--mcp` for harnesses with no hook or MCP table. This is fixed, and a test installs all 20 harnesses with each flag.
- **Shared skill records:** correct over 40 random install and uninstall orders.
- **Nit:** a skill now counts as already loaded only when every file matches.

**Spec compliance, fourth and fifth passes.** The fourth pass found the same install crash, which is fixed. The fifth pass approved.

**Code quality, fourth pass: approved.** All three third-pass findings were confirmed fixed, and nothing new was found. 32,000 backslashes now take 0.05 s, against 86 s before, and the 12,000-backslash hook call takes 0.02 s. Nineteen more repeated units of about 32 KB each took 0.15 s at most. False positives are unchanged, and 40 more random install and uninstall trials found 0 problems.

Both reviewers have approved. What remains open is the owner decision below.

## Unverified

- **No harness is `verified`.** For Claude Code, the model step needs credentials that this session does not have, and the uninstall step fails on the residue described below.
- **No other harness binary was run.** The shims and registration files for the other 19 harnesses follow their official docs and are tested against those formats only. Their label is `documented`, and each has a manual checklist in `docs/harnesses.md`.
- **Some argument names are guessed.** Copilot's file tools, Windsurf/Devin's file tools and Kiro's shell tool have undocumented argument names. The shim tries the usual names. A shell call whose command it cannot find is judged on all of its argument text, so a wrong guess fails closed rather than open.
- **22 floor harnesses stay `generic`.** They get `AGENTS.md` and `.agents/skills`.
  - For 19 of them, their documentation host is not on this environment's network allowlist, so no official docs were read.
  - Grok Bot is a chat tool with no file access.
  - The Codex App's hooks are not established apart from the CLI's.
  - Cursor's capability facts come from search snippets only (`skills_dir`, `rules_file`), not a fetched official page.
- **Latency was measured on one Linux container.** Windows process start-up is slower and was not measured.
- **The model-session step** of `verify_claude_code.py --with-model` has never run.

## Risks and decisions

**Owner decision: Claude Code is not "fully verified".** The brief asks for Claude Code at Level 3, fully verified. Two things block that:

- **The model step needs credentials.** The owner would log in inside a throwaway `CLAUDE_CONFIG_DIR` and run `tools/verify_claude_code.py --with-model`.
- **Claude Code keeps residue after uninstall.** It leaves its plugin cache and a `.claude.json` mention. The verifier counts that residue as a failure, because the brief defines `verified` as zero residue.

The owner can either accept the residue as Claude Code's own behaviour, with a decision row and a change to the verifier, or keep the rule. Until then the label stays `documented`.

**Fail-closed trade-off.** Codex and Qwen use `onFailure: block`, Goose uses `on_failure: block`, and Junie uses `blockOnError`. With these switches, a hook that cannot start blocks the tool call. That is safer, but if Python is missing the agent stops working until the hook is fixed or disabled.

**Where a harness cannot ask, the shim blocks.** On those harnesses, a standard-profile "ask" becomes a deny. That raises false blocks, but the alternative is to let the call through, which is what those harnesses do with an unsupported answer.

**Engine gaps the hooks inherit.** Command patterns are the hooks' only signal. The engine misses most exfiltration commands and Windows system commands (Windows paths to secret files are now read), so on the blind corpus the strict profile asks on 64.2% of benign commands while still missing 6 of 260 destructive ones.

**Merge-scope files are printed, not written.** Pharaohs never edits another tool's shared settings. Install names each such block. A user who skips it gets no hook for that harness, and doctor then shows no Pharaohs hook for it without marking that as a failure.

## Next

1. The owner decides on the Claude Code residue rule. Optionally, they also run the model step in a throwaway config.
2. Open the Phase 3 PR, wait for CI on Linux and Windows, and merge.
3. Phase 4: the site (brief §9).
