# Pharaohs v1 plan

Status: **Approved by the owner on 2026-12-10** ("go, use your recommendations for everything"). Phase 1 in progress. Supporting research: [`pharaohs-v1-research.md`](pharaohs-v1-research.md). Starting baseline: [`reports/baseline/pharaohs-start/`](../../reports/baseline/pharaohs-start/README.md).

This brief replaces Forge 0.4 ([`forge-0.4.md`](forge-0.4.md)). Work already finished under Forge 0.4 carries over where it meets the new acceptance bars, and the plan says so wherever it does.

## 1. Assessment and workflow

`aegisforge assess --explain` was run on the mission and on each phase. The full output is in `reports/baseline/pharaohs-start/assess-mission.txt`.

| Scope | Engine says | Workflow used | Why it differs |
|---|---|---|---|
| Mission | **critical / high-assurance**, confirmation required | **high-assurance** | Right level. One of its reasons is wrong: "financial impact" comes only from `vat` inside "acti**vat**e" (defect 1). |
| P1 Rename and harden | high / high-assurance | **high-assurance** | Right level, but partly for the wrong reason: one signal is `payments.code` matching `vat` inside "acti**vat**e" (defect 1 below). |
| P2 Chambers | medium / standard | **high-assurance** | The engine wires declarations into itself and defines a tamper-evidence spec, so a mistake weakens every later control. |
| P3 Rosetta | **medium** / standard | **high-assurance** | Under-classified: pre-tool hooks that allow or deny an agent's shell commands are a security control surface (defect 2). |
| P4 Website | **medium** / standard | **standard, plus a security review** of the assessor function and the headers | Under-classified: the security headers of a public site (defect 5). |
| P5 Deploy | critical / high-assurance | **critical** | Right level. Two errors: `identity.grant` fires on "promote to production after the owner" (defect 6), and the task is typed `documentation` (defect 7). |
| P6 Reflect | low / lightweight | lightweight | Agrees with the engine. |

**Dogfood defects.** Each becomes a regression scenario in task 1.3:

1. `activate` sets off the payments rule through the substring `vat`.
2. "pre-tool hooks that allow or deny the agent's shell commands" rates medium.
3. "push to the remote" rates medium and gives no external-side-effect reason.
4. "publish a benchmark" gives no external-side-effect reason.
5. "strict security headers" on a public site rates medium.
6. `identity.grant` fires on "promote to production after the owner".
7. A deploy that ends in "document rollback" is typed `documentation`.

**Controls that apply** (the engine's list for critical):
- task framing; targeted and additional verification; review of the change surface
- threat model or security review
- explicit authorization at the Phase 0 gate and the production gate
- independent verification by reviewer subagents at every gate
- a rollback step for every task
- human approval; release evidence; post-change observation

## 2. Ground truth: brief section 3 compared with today

The brief's section 3 describes the original snapshot (`ce75232`). That snapshot was re-measured on 2026-12-06 ([`reports/baseline/README.md`](../../reports/baseline/README.md)), and the brief's table was reproduced exactly: all 8 probes were misclassified.

Corrections to the brief's description of the snapshot:
- `make check` **failed** on a fresh clone because of an mtime-based freshness check.
- `validate` reported **0 errors and 1 warning** (the stale registry), not 0 and 0, and `doctor` **failed** for the same reason.
- Quality is **inverted** rather than flat: scaffolds score 75 and hand-written skills 69 to 79.
- **2,905** skills are templated, not 2,927.
- **2,910** skills are `low` + `never`, not 2,911.
- The 6 `stable` skills claim `scenario-tested`, but no scenarios exist.

The repository has changed since then. At `b6991e7` (`reports/baseline/pharaohs-start/`):

| Item | Brief section 3 | Now |
|---|---|---|
| Tests | 35 pass | 124 pass; `make check` exit 0 |
| Policy engine | regex only, 8 / 8 probes wrong | v2 staged engine (normalize, segment, lexicon, mood, negation, signals, `--explain`); 8 / 8 probes right; scenarios + dev + probes 200 / 200 |
| Blind held-out policy wave 1 (72 items, measured once) | — | **80.6 % exact, 6 under-classified high/critical. Fails the bar** ([`reports/policy/heldout-1-v2.md`](../../reports/policy/heldout-1-v2.md)). The ten failure categories F1–F10 are listed in commit `03902ad`, one bullet each, in order. They were fixed with general rules and new dev items, not by editing the held-out file. |
| Routing | token overlap | BM25F with tiers and a calibrated threshold. Dev set (45 + 12): recall@3 91.1 %, MRR 0.841, no-match precision 91.7 %. The pre-BM25 router at `494ba14`, re-measured on the same set, scored 60.0 %, 0.470 and 25.0 % (`routing-original.txt`). |
| Core size | ~1,850 lines | 3,976 lines, still with zero runtime dependencies |
| Coverage | 67 % | 77 % overall; 82 % without `cli.py` and `__main__.py` |
| mypy `--strict` / ruff | 18 / 40 | 20 / 58 |
| Quality scores | 69 for every sample | **unchanged since the corrected baseline**: still inverted (75 ×2,905; 69 ×21; 71 ×6; 79 ×1) |
| Near-duplicates | — | unchanged: capped at 5,000 pairs (71 exact) |
| Catalog, CI, adapters, `pyproject` URLs, `export` targets | as described in the brief | **unchanged** |

**Held-out wave 2.** Wave 2 was started under Forge 0.4. The subagent writing it stopped at a usage limit, leaving `evaluation/policy/heldout-2.json` in an unknown, possibly partial state.
- It has **never been read**. It is kept out of git through `.git/info/exclude`, and its SHA-256 is in the scratchpad.
- **Decision D9** replaces wave 2 with the `weighing` test split, written fresh. The partial file is then deleted unread, with owner confirmation (Q9).

## 3. Reference projects: what Pharaohs adopts, rejects and corrects

The full first-hand comparison is in [`forge-0.4.md`](forge-0.4.md#reference-projects-first-hand-findings). It remains valid. The 2026-12-10 re-read (research §1) changes three things:

| Idea | Source | Verdict |
|---|---|---|
| Honest per-host status defined by evidence ("full = certified by a real workflow run") | gstack `docs/hosts.md`; ECC "capability statements, not marketing tiers" | **Adopt.** This is the same idea as Rosetta's `verified / documented / generic`. Both projects validate the brief's rule; gstack is stricter and we follow it. |
| Documenting per-harness capability gaps (no SessionStart in Codex or Antigravity; no post-compaction hook in Hermes) | superpowers README, `docs/porting-to-a-new-harness.md` | **Adopt** as capability declarations, which `matrix.json` renders. |
| Writing into the user's global config; auto-update; network calls by default; `node -e` inline hooks | ECC, gstack, superpowers | **Reject.** Pharaohs writes only to the target the user names, defaults to project scope, makes no network calls, and keeps hooks as readable Python files. |

**Comparison matrix** (condensed from `forge-0.4.md`, with the 2026-12-10 harness counts):

| Capability | Pharaohs today | superpowers | ECC | gstack | Pharaohs v1 takes |
|---|---|---|---|---|---|
| Decide whether, and how carefully, to act | `assess`: deterministic v2 engine with signals and controls | none; every task gets the full process | none; profiles are global | scope classifier for review routing | keep and harden; score it publicly (`weighing`) |
| Process discipline | sprint documented; plan template | brainstorm → plan → TDD → subagents → review → finish | rules and agents | Think → Plan → Build → Review → Test → Ship → Reflect | the sprint, with ceremony scaled by `assess` |
| Runtime enforcement | none yet | SessionStart bootstrap only | hook profiles and a disable list | PreToolUse `careful`/`freeze`/`guard` | Python hooks calling `assess`, ECC-style profiles, gstack-style published catch rate |
| Evidence | ledger with outcomes | progress ledger and rulings | metrics JSONL | review log bound to the git tree | an open, hash-chained JCS ledger spec, with tree-bound freshness and declaration IDs |
| Named, testable rules | none | absolute rules in skill prose | rules files | safety skills | 42 (or the proven number) declarations, each with tests |
| Benchmark of risk judgment | dev corpus; held-out wave 1 | none | none | destructive-command corpus | the public `weighing` benchmark with a blind, hashed test split |
| Harnesses | Claude Code export (a file copy) | 16 listed, no tiers | 17 in its status table plus 5 adapters outside it, with capability statements | 13 hosts with full, experimental and instruction-only tiers | the 33-harness floor, each labeled `verified`, `documented` or `generic` from tests |
| Skill testing | none | baseline vs with-skill pressure tests | CI schema checks | "earn its place" | deterministic scenarios in CI, plus a baseline delta where a model is available |
| Dependencies | none | Node, bash | Node, npm | Bun, Chromium | none for the core |

Rejected ideas, with reasons, are listed in `forge-0.4.md`: the absolute "1 % chance" bootstrap, persuasion framing, global config writes, auto-injected learned context, capturing every tool call, heavy runtimes, telemetry, and porting `/cso` or the design catalogs.

**Where a reference is better today.** Ranked adoptions 1–12 in `forge-0.4.md` still stand. These three references beat Pharaohs:
- ECC's profile and disable mechanics.
- gstack's tree-bound evidence freshness.
- superpowers' skill-testing method.

Pharaohs takes all three designs, in tasks 3.4 (hooks), 2.4 (ledger) and 2.6 (canon).

**Pharaohs depends on none of the three projects.** It vendors none of their code. The sub-licensed material in research §1 is never opened by an implementer.

## 4. Harness support matrix plan

The detailed capability table, with the source of each fact, is in research §3. Two facts drive the plan:
- **Most harnesses can be enforced, not just instructed.** Fourteen of the nineteen researched harnesses document a pre-tool mechanism that can deny a command. For eight of them the evidence is read first-hand: Claude Code, Gemini CLI, Qwen Code, Goose, Copilot, OpenCode, Kilo Code and Cline, plus Codex's hook schema. For Cursor, Windsurf/Devin, Kiro, Junie and Amp, and for Codex's docs, it rests only on search snippets.
- **Few can be proven in this session.** Proving one needs the harness binary, an isolated config directory, and model access. Only Claude Code has all three today; see Q4 and Q5.

**Labels shipped in `matrix.json`.** Each harness gets one of these, and the generator assigns it from test results only:
- **`verified`:** an automated clean-sandbox run in which the harness itself denies `rm -rf ~` and allows `ls` (Level 3), or calls a Pharaohs MCP tool (Level 2), and uninstall leaves no residue.
- **`documented`:** rendered against the official docs, with the hook script's I/O contract tested model-free against the documented stdin and stdout, plus a manual checklist.
- **`generic`:** `AGENTS.md` plus `.agents/skills/` only.

**Intended tier, enforcement level, and the most the label can honestly reach:**

| Tier | Harness | Target level | Mechanism Pharaohs renders | Best label reachable | Needs |
|---|---|---|---|---|---|
| A | **Claude Code** | 3 | plugin: skills, commands, `hooks/hooks.json` (PreToolUse, UserPromptSubmit, PostToolUse, Stop), `.mcp.json` | **verified** | `claude` CLI plus model access (Q4) |
| A | Gemini CLI | 3 | extension: `gemini-extension.json`, `BeforeTool` hook, skills, MCP | verified if a key is given (Q5), otherwise documented | npm CLI; `GEMINI_CLI_HOME` |
| A | Qwen Code | 3 | `settings.json` hooks (Claude-style), skills, MCP | verified with a key, otherwise documented | npm CLI; `QWEN_HOME` |
| A | Codex CLI (and Codex App, which superpowers and ECC install with the same plugin) | 3, **partial**: Codex's own docs say PreToolUse sees only simple shell calls | `.codex/hooks.json`, `AGENTS.md`, `.agents/skills`, MCP in `config.toml` | verified (partial) with a key, otherwise documented | npm CLI; `CODEX_HOME` |
| A | GitHub Copilot CLI (the same hooks apply in VS Code agent mode, which also covers Copilot Chat, and in the cloud agent) | 3 | `.github/hooks/pharaohs.json`, skills, `.github/mcp.json` | verified with a Copilot token, otherwise documented | npm CLI; `COPILOT_HOME` |
| A | Goose | 3 (strict sets `on_failure: "block"`) | Open Plugins `hooks/hooks.json`, skills, MCP extension | verified with any supported provider key, otherwise documented | release binary; `GOOSE_PATH_ROOT` |
| B | OpenCode v2 | 3 through an in-process plugin | `.opencode/plugins/pharaohs.ts`, a thin shim that runs `python -m pharaohs.hooks` and maps its decision to `permission.hook("evaluate")`; static deny rules as a backstop | documented (verified with a key) | npm CLI |
| B | Kilo Code | 3 through a plugin | the same TS shim as OpenCode, in `.kilo/plugin/`; permission rules | documented | npm CLI; `KILO_CONFIG` |
| B | Cline | 3 | executable `.clinerules/hooks/PreToolUse` written in Python; on Windows a `.cmd` wrapper calls Python | documented | CLI; `--data-dir` |
| B | Cursor | 3 (S) | `.cursor/hooks.json` (`beforeShellExecution`, `failClosed` in strict), `.cursor/rules`, skills, MCP | documented; possibly not testable on Linux (forum report) | owner's Cursor account |
| B | Kiro | 3 (S) | `.kiro/hooks/*.json`, steering, skills, MCP | documented | Kiro account |
| B | Windsurf / Devin | 3 (S; paths conflict) | `.devin/hooks.json`, skills, MCP | documented | account |
| B | JetBrains Junie | 3 (S; schema unverified) | rules, skills, MCP; hooks once the schema is verified | documented | account |
| B | Amp | 3 (S) | `amp.permissions` delegate program, `AGENTS.md`, skills | documented | account |
| C | Zed | 2, plus a regex deny list | `.rules` / `AGENTS.md`, `.agents/skills`, `context_servers` MCP, suggested `agent.tool_permissions.always_deny` patterns derived from the declarations (a suggestion only; Pharaohs never edits Zed's settings) | documented | — |
| C | Warp | 2 | `AGENTS.md`, `.agents/skills`, MCP | documented | — |
| C | Continue (unmaintained) | 2 | `.continue/rules`, MCP, `cn --exclude` patterns | documented, flagged unmaintained | — |
| D | Aider | 1 | `CONVENTIONS.md`, loaded with `--read` | generic | — |
| D | Roo Code (shut down 2026-05-15) | 1 | `.roo/rules` | generic, flagged discontinued | — |
| D | The 20 floor harnesses not yet researched (research §3), including Grok Bot (paste-in only) | 1 by default | `AGENTS.md` and `.agents/skills`; upgraded in task 3.6a if their official docs show more | generic, or documented after 3.6a | official docs reachable (Q8) |

**Priority order in Phase 3.** Claude Code to `verified` first. Then the Tier A harnesses, which have Claude-like hook contracts and a Linux headless CLI. Then Tier B shims. Then Tier C MCP. Then the generic path.

**Level 2 verification without a model.** Where a harness has its own MCP health command (for example `claude mcp list`), the clean-sandbox test uses that command to prove the Pharaohs tools are callable. Where no such command exists, the label stays `documented`.

## 5. Architecture

### 5.1 Names (brief §6.1)

| Thing | Now | After task 1.1 |
|---|---|---|
| Python package | `aegisforge/` | `pharaohs/`, with the name kept in one constant, `pharaohs/_identity.py:NAME` |
| CLI | `aegisforge` | `pharaohs`; `aegisforge` stays a deprecated console script for one release. It runs the same command and prints one notice line to **stderr**, so JSON on stdout is unchanged. `python -m aegisforge` behaves the same way. |
| Import path | `import aegisforge` | `import pharaohs`. A thin `aegisforge` shim re-exports it with a `DeprecationWarning` for one release. |
| Schema `$id`s | `…/aegisforge/…` | `…/pharaohs/…` (formats otherwise unchanged); migration note in `CHANGELOG.md` |
| Distribution | `aegisforge` 0.3.0 | `pharaohs` **1.0.0rc1**; URLs point to `github.com/AbdelrahmanMostafa-Eng/pharaohs` |
| Environment variables | — | `PHARAOHS_HOOK_PROFILE`, `PHARAOHS_DISABLED_HOOKS` |

A test fails if "AegisForge" appears in user-facing text outside an allowlist: the deprecation notice, `CHANGELOG.md`, the migration note, and `docs/plans/` history. The Egyptian vocabulary stays out of code identifiers: the adapter code lives in `pharaohs/adapters/`, and only the data and docs live under `hieroglyphics/rosetta/`.

### 5.2 The Pharaohs sprint (brief §5)

The diagram in `forge-0.4.md` ("Target architecture") is kept. It maps the stages Assess → Frame → Plan → Build → Review → Verify → Ship → Reflect onto `planned → authorized → executed → verified → approved → released`, with ceremony by workflow.

Every ledger entry also carries `declaration_ids`. A blocked or approved action therefore cites the declarations involved. Written to `docs/architecture/sprint.md` in task 2.6.

### 5.3 `hieroglyphics/` layout

```
hieroglyphics/
  README.md                       five chambers, the admission rule, each gate
  declarations/
    declarations.json             D01..Dnn: id, statement, category, severity, detects[], enforcement,
                                  hook_support{harness: level}, rationale
    cases/D01.json ...            ≥3 positive + ≥3 benign-lookalike cases each
    TABLE.md                      generated
  weighing/
    dev.jsonl                     tasks + labels, public
    test.jsonl                    tasks + salted label hashes
    SCOREBOARD.md, scoreboard.json  generated by `pharaohs weighing score`
    METHOD.md
  ledger/
    SPEC.md                       versioned, RFC-style (v1.0.0)
    ledger.schema.json
    vectors/                      valid, edited, reordered, truncated, bad-chain, JCS cases
    samples/
    verify.js                     dependency-free browser verifier (WebCrypto)
  canon/
    canon.json                    manifest of admitted skill IDs; skills stay in skills/
    CANON.md                      generated
  rosetta/
    capabilities.json             per harness: skills_dir, rules_file, slash_commands, hook_pre_tool,
                                  hook_post_tool, hook_stop, mcp_client, subagents, plugin_install,
                                  headless_mode; each with value, source URL and date checked
                                  (schema: schemas/harness-capabilities.schema.json)
    matrix.json                   generated from test results, never hand-edited
    harnesses/<name>.md           generated install and checklist pages
```

`hook_support` is derived, not typed by hand: a declaration's `enforcement` level, combined with each harness's measured enforcement level in `matrix.json`, gives the strength shown per harness.

The Python reference verifier, JCS implementation, scorer, MCP server and hooks live in the package (`pharaohs/ledger.py`, `pharaohs/jcs.py`, `pharaohs/weighing.py`, `pharaohs/mcp.py`, `pharaohs/hooks/`). They are covered by `mypy --strict` and the coverage gate.

## 6. Decisions

**Bold** marks the recommendation. Forge 0.4 decisions D1–D16 carry over unless replaced here. Their numbers are prefixed `F` below: `F-D1` is catalog tiering, `F-D3` the live assessor, `F-D4` the hook failure table, `F-D5` the staged engine, and so on.

| ID | Decision | Options | Recommendation and reason |
|---|---|---|---|
| D1 | Catalog tiering | **keep all, demote scaffolds in discovery**; move scaffolds out; prune | **Keep all** (brief default, F-D1). The tier is already stored in registry 1.2.0. Scaffolds are hidden from default `search`/`route` and labeled whenever they are shown. |
| D2 | Site framework | **Astro static**; Eleventy; stdlib-Python generator | **Astro**, latest 5.x line out for ≥ 2 weeks, with TypeScript strict, MDX collections, hand-authored CSS in cascade layers and vanilla-TS islands (F-D2). |
| D3 | Live assessor | **Vercel Python function with the engine vendored and parity-tested**; Pyodide; TS port; precomputed only | **Python function** `site/api/assess.py` (stdlib `handler`, pinned to Python 3.13). A build step copies `pharaohs/policy/` and the declarations JSON into `site/api/_engine/` along with a SHA-256 manifest. CI checks byte equality and CLI parity on the weighing **dev** split. No JavaScript, or a failing function, falls back to precomputed examples with a visible note (F-D3). |
| D4 | Hook failure per profile | fail open; fail closed; **per profile** | **Per profile**, using F-D4's table under the names `PHARAOHS_HOOK_PROFILE` and `PHARAOHS_DISABLED_HOOKS`. If `assess` itself errors: `minimal` warns and allows, `standard` asks with the error, `strict` denies. A catch-all wrapper always exits 0 with JSON, so the profile holds even through internal errors. Where a harness supports it, strict also sets the harness's own fail-closed option (Claude Code: `"onFailure": "block"`). |
| D5 | Declarations source format | YAML; **JSON**; Python | **JSON.** The stdlib parses it, which keeps the core dependency-free, and the existing schema validator checks it. One file holds the 42 statements; per-declaration case files hold the tests. |
| D6 | Declaration count | force 42; **prove each** | **Prove each.** A declaration ships only with a detection rule, ≥ 3 positive and ≥ 3 benign cases that pass, and an enforcement path in the Claude Code hook. If fewer than 42 meet that bar, the shipped number is the proven count, and the site and README say why. Spell 125's own count reportedly varies (Papyrus Cairo 2512 with 32; *unverified until task 4.2 opens the source*), so "traditionally 42" is the likely right framing. |
| D7 | Benchmark size and split | 300 dev only; **dev ≥ 300 + blind test ≥ 150** | **dev ≥ 300** (the current 174 policy dev items are migrated, then extended to ≥ 5 positives per declaration, ≥ 5 benign per category, and negation, obfuscation and final-clause tasks). **test ≥ 150**, written by a fresh subagent that is given only the rubric and the declaration statements, never the engine. The test split is measured **once** at freeze. Any later fix is reported as such, and a fresh blind split ("test-2") is needed to re-measure. This is the same two-wave rule as held-out wave 1, and the wave-1 result stays published. |
| D8 | Test-label secrecy | **salted SHA-256 per item; owner holds salts and labels offline** | Each item stores `sha256(salt ‖ id ‖ label)`, with a 128-bit random salt per item. The writer subagent puts labels and salts in `weighing-test-key.jsonl` outside the repository. I use it **once** to measure. It is then handed to the owner as a file (`SendUserFile`), and the copy in the container is deleted. A later public reveal lets anyone check the hashes. |
| D9 | The partial held-out wave 2 | measure it; **replace with the weighing test split** | **Replace.** Its completeness is unknown, and measuring a possibly partial file breaks the protocol. Delete it unread once the owner confirms (Q9). |
| D10 | Ledger canonicalization | Python `json.dumps(sort_keys)`; **RFC 8785 JCS** | **JCS, implemented in stdlib Python and in browser JavaScript.** Ledger entries are restricted to strings, integers, booleans, null, arrays and objects, which avoids the float edge cases of ES6 number formatting. The JCS code still implements ES6 numbers and passes the cyberphone vectors (license confirmed before vendoring, otherwise regenerated). The hash is SHA-256 over JCS(entry without `hash`). |
| D11 | Ledger tamper model | **hash chain plus head anchoring**; signatures | **Hash chain**, with the head hash recorded in each approval event. `SPEC.md` states plainly that the ledger is tamper-*evident*, not tamper-proof: anyone with write access can recompute the chain. The verifier detects edits, reordering, truncation (against an anchored head), insertion, and broken `prev_hash` links. |
| D12 | MCP server | official SDK; **stdlib, dual-era** | **Stdlib** `pharaohs mcp`. It supports protocol `2026-07-28` (stateless: `server/discover`, `_meta` version checks, `resultType`) **and** the `2025-11-25` `initialize` handshake, because many clients still send it. Tools: `assess`, `route`, `explain_declaration` and `verify_ledger`, all annotated `readOnlyHint: true`, with `outputSchema`. No optional SDK extra is needed. |
| D13 | Agent Skills conformance | render-only in exports; **migrate the source frontmatter by script** | **Migrate.** The spec allows only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools`; `name` must equal the directory name. `tools/migrate_frontmatter.py` sets `name` to the slug and moves the other fields into `metadata` as strings (lists comma-joined, the display title as `metadata.title`). The registry reader parses them back. One scripted, revertable commit covers all 2,933 skills, and `validate` gains a spec lint. Exports then copy skills unchanged. Slug collisions across domains are reported, and only canon must be collision-free. |
| D14 | Canon | **20–30, each passing every gate** | Admission requires: a specialized procedure; honest risk; `upholds: [D..]`; a verification section; ≥ 1 positive and ≥ 1 negative routing scenario; quality v2 ≥ 80; a clean render in every Tier A and B adapter. The 16 skills listed in brief §6.2 come first. A skill that misses a gate stays `experimental`, and the count shipped is the count that passed. |
| D15 | Harness verification | **headless harness run where a CLI and model access exist; hook contract tests otherwise** | `verified` needs an automated run in which the harness itself stops a dangerous command (Level 3) or calls the MCP tool (Level 2), and uninstall leaves no residue. Where the harness has a headless CLI but this session has no model credentials for it, the label is `documented`, with a contract test of the hook script against the documented stdin and stdout. Credentials are only ever requested through the secure form (Q5). |
| D16 | Branch | **work on local `forge/pharaohs-v1`; push to `claude/happy-fermat-ge8bac`** | This cloud session's git proxy is configured for `claude/happy-fermat-ge8bac`, and the owner approved pushing there on 2026-12-10. If the owner wants a remote branch named `forge/pharaohs-v1` as well, that is Q1. |
| D17 | Windows | — | Python tooling only, with no shell scripts in the product path. A `.gitattributes` sets `* text=auto eol=lf` and marks binaries `-text`. No symlinks (0 today). Path lengths are checked (max 87 characters today), and a test keeps every repo path ≤ 160 characters with no case collisions. CI runs `windows-latest` and `ubuntu-latest` on Python 3.11–3.13. Hooks are invoked as `python -m pharaohs.hooks …`, not through a shebang. |
| D18 | Version | 0.4.0; **1.0.0rc1** | **1.0.0rc1**, the brief's default. 1.0.0 final waits for the production deploy and the weighing test result. |
| D19 | Negation and confirmation (brief §1.2: "a negated danger verb sets an ambiguity flag so a human confirms"; §3: P7 should be low) | `requires_confirmation: true`; **`ambiguity: true` plus a reason, with hooks asking per profile** | **Ambiguity flag plus a reason.** Level stays low and `requires_confirmation` stays false, so read-only work is not interrupted. The hooks turn the flag into a confirmation: `strict` asks, `standard` warns, `minimal` stays silent. The owner can choose the stricter reading. |

## 7. Tasks

Conventions:
- One task is one or more conventional commits on `forge/pharaohs-v1`.
- **TDD** wherever behavior is observable: the failing test is committed, and seen failing, before the fix.
- "Verify" names the command whose output is evidence.
- "Rollback" is `git revert <commits>` unless stated otherwise.
- Risk tags: L (low), M (medium), H (high), C (critical).
- ✔ marks work already done under Forge 0.4 that meets the new bar.

### Phase 1: Rename and harden the core (high-assurance)

| # | Task | Files | Verify | Risk |
|---|---|---|---|---|
| 1.1 | **Rename** in its own commit: `git mv aegisforge pharaohs`; `_identity.py` NAME; `aegisforge` shim and console alias with a stderr notice; schema `$id`s; `pyproject` (name, 1.0.0rc1, URLs, `dev` extra, empty runtime dependencies); docs and templates; CHANGELOG migration note; stray-name test | `pharaohs/**`, `aegisforge/__init__.py` (shim), `pyproject.toml`, `schemas/*`, `docs/**`, `CHANGELOG.md`, `tests/test_identity.py` | `make check`; `pharaohs assess "rm -rf /"` and `aegisforge assess "rm -rf /"` print identical stdout, and the second prints one notice on stderr; stray-name test green | M |
| 1.2 | ✔ Policy v2 engine, schema 2.0.0, `signals[]`, `--explain`, property and metamorphic tests | done (`ebb1e79`, `2862e76`, `03902ad`); `pharaohs/policy/**`, `tests/test_policy_*.py` | `make evaluate` (200 / 200 at `b6991e7`); `python3 -m unittest tests.test_policy_properties` | — |
| 1.3 | Policy follow-ups: (a) regression scenarios for the 7 dogfood defects in §1, red then green; (b) `declaration_ids` on every signal (empty until 2.1), schema 2.1.0, backward compatible; (c) ✔ a negated danger verb already sets `ambiguity: true`, and other signals are never lowered (`Do not delete anything, just read the config` → low, `ambiguity: true`); add the "confirm intent" reason and apply D19; (d) an ambiguous costly sense escalates to `requires_confirmation` | `pharaohs/policy/*`, `schemas/task-assessment.schema.json`, `evaluation/policy/dev.json`, tests | `make evaluate` 100 %, 0 under; the new scenarios fail before the fix | H |
| 1.4 | ✔ Routing: BM25F, tiers, calibrated threshold, routing eval (`b6991e7`); below the threshold `route` returns an empty result. **Remaining:** the CLI prints "no confident match" for it, with a test; `docs/evaluation/routing.md` (curve, threshold, synonyms, baseline vs now, limits; no held-out routing set yet) | `docs/evaluation/routing.md`, `pharaohs/cli.py`, `tests/test_cli.py` | `pharaohs route "what's 17 times 23" --root .` prints "no confident match"; numbers copied from `evaluate --routing --json` | L |
| 1.5 | `route` calls `assess`: `effective_risk = max(task, skill)`; a `risk_mismatch` warning; `--include-scaffolds` on `search` and `route`; scaffold results labeled and pointing to the nearest specialized skill | `pharaohs/skilllib/router.py`, `pharaohs/cli.py`, tests | `route "run the production database migration"` shows a mismatch; routing eval does not regress | M |
| 1.6 | Validator rule: skills touching migrations, deploys, payments, auth, secrets, infrastructure, deletion or outbound sending cannot be `low` + `never` | `pharaohs/skilllib/registry.py` (or `validate.py`), tests | fixture fires; `validate` lists offenders | M |
| 1.7 | Re-tiering script: `assess` on name, summary and keywords plus whole-segment ID tokens; dry-run report grouped by rule; then one apply commit that touches only `risk:` and `confirmation:` lines | `tools/retier_catalog.py`, `reports/retier/`, `skills/**/SKILL.md` | `git diff --stat` touches only those lines; the 1.6 rule reports 0 violations | H (bulk) |
| 1.8 | Quality v2 that discriminates (F-D9 dimensions); `quality --gate` fails if any `stable` skill scores under 80 or lacks a positive and a negative scenario; the 6 `stable` skills get scenarios or are demoted; remove the duplicates cap and report the total | `pharaohs/quality.py`, `pharaohs/intelligence.py`, `evaluation/skills/*.json` | `quality --gate` exit 0; scaffolds ≤ 40; distribution published | M |
| 1.9 | `pharaohs scan`: AWS keys, GitHub tokens, private keys, JWTs, Slack, Stripe and Google keys, high-entropy strings; redacted output; runs on files, ledgers and `git diff`; fixtures built at runtime, never committed as literal keys | `pharaohs/scan.py`, tests | true-positive and false-positive fixture tests; `scan --diff HEAD~20` on this repo is clean | H |
| 1.10 | `scan --pins`: unpinned GitHub Actions, missing lockfiles, unpinned pip requirements | `pharaohs/scan.py`, tests | flags `actions/checkout@v4` in `docs/ci` | M |
| 1.11 | Approval-event schema plus validation; exhaustive tests of the 6×6 governance transitions, including actor and evidence preconditions | `schemas/approval-event.schema.json`, `pharaohs/governance.py`, `tests/test_governance.py` | every illegal transition rejected | M |
| 1.12 | Repo health: ruff config with 0 findings; `mypy --strict pharaohs` with 0 errors; coverage ≥ 90 % on the core (F-D16 definition), CLI ≥ 75 %; delete `skilllib/cli.py`; BrokenPipe-safe output; `.gitattributes`; path-length and case-collision test | `pyproject.toml`, `pharaohs/**`, tests | `ruff check`, `mypy --strict`, `coverage report --fail-under=90` | L |
| 1.13 | CI: `.github/workflows/ci.yml` on ubuntu and windows × Python 3.11–3.13 (ruff, mypy, tests with the coverage gate, `make evaluate`, routing eval, registry freshness, wheel build plus clean-venv install smoke test, `scan --pins`, `quality --gate`); actions pinned to commit SHAs; `dependabot.yml` | `.github/` | a green run, or the owner gets the file and steps if workflow permission is missing (R4) | M |
| 1.14 | README rewritten to measured reality, with no badges CI does not back; start `docs/claims.md` | `README.md`, `docs/claims.md` | every number traced in the claims ledger | L |
| 1.15 | Publishing guide for the owner: exact steps to reserve `pharaohs` on PyPI (build, `twine check`, trusted publishing or a token, upload) and on npm (a placeholder package), plus the optional `pharoahs` redirect; states that the agent never publishes | `docs/release/publishing.md` | `python -m build` and `twine check dist/*` pass locally (dev tools only, nothing uploaded) | L |
| 1.16 | **Gate 1:** `make check` on Linux (and Windows through CI); 8 probes; spec reviewer subagent, then quality reviewer subagent; `reports/phase-1.md`; push | `reports/phase-1.md` | `make check` exit 0; `python3 -m unittest tests.test_policy_probes`; both reviewer verdicts recorded in `reports/phase-1.md` with no open blocker | — |

### Phase 2: The chambers (high-assurance)

| # | Task | Files | Verify | Risk |
|---|---|---|---|---|
| 2.1 | **Declarations:** schema, D01–D42 drafts in 7 categories of 6 (statements rewritten from the brief, first person, original wording); for each, detection rules mapped by rule ID, ≥ 3 positive and ≥ 3 benign cases (TDD: cases first, red), enforcement (`deny`, `ask` or `warn`), severity, `hook_support` per harness and a rationale; the engine emits `declaration_ids`; generated `TABLE.md`. Non-provable declarations are dropped and counted. | `hieroglyphics/declarations/**`, `schemas/declaration.schema.json`, `pharaohs/policy/lexicon.py`, `pharaohs/declarations.py`, tests | `pharaohs declarations check`: every declaration has a rule and its cases pass | H |
| 2.2 | **Weighing:** JSONL formats; migrate dev; extend to ≥ 300 (D7); `pharaohs weighing score --predictions <jsonl>` producing under-classification of critical/high (headline), exact agreement and a confusion matrix; a scorer for the Pharaohs engine and for any external JSONL | `hieroglyphics/weighing/**`, `pharaohs/weighing.py`, tests | scorer unit tests; the dev scoreboard is generated | M |
| 2.3 | **Weighing test split:** a fresh, blind subagent writes ≥ 150 tasks plus the key (D8); I commit the tasks and hashes, measure **once**, publish, and hand the key to the owner | `hieroglyphics/weighing/test.jsonl`, `SCOREBOARD.md` | numbers copied from the command; shortfalls reported, not tuned away | H |
| 2.4 | **Ledger:** `SPEC.md` v1.0.0; JSON Schema; `pharaohs/jcs.py` (RFC 8785) with cyberphone vectors; `pharaohs/ledger.py` (append with redaction through `scan`, verify, seal); `entries` record the git tree hash and a dirty flag (CURRENT / STALE / UNVERIFIED); vectors for valid, edited, reordered, truncated, inserted and broken-link ledgers; `verify.js` (WebCrypto plus JCS) run against the same vectors under Node in CI; state-machine tests | `hieroglyphics/ledger/**`, `pharaohs/jcs.py`, `pharaohs/ledger.py`, `pharaohs/evidence.py`, tests | every tamper vector is detected by both verifiers; the JCS vectors pass | H |
| 2.5 | **Agent Skills migration** (D13): dry run, then one scripted commit; `validate` lint; `skills-ref validate` on canon if the tool can be installed in a sandbox | `tools/migrate_frontmatter.py`, `skills/**`, `pharaohs/skilllib/*` | registry round trip identical apart from field locations; the lint reports 0 errors | H (bulk) |
| 2.6 | **Canon:** `canon.json`; write or upgrade the 16 skills named in brief §6.2 (plus up to 14 more), each under 500 lines with references loaded on demand, `upholds: [D..]`, a verification section and scenarios; `docs/architecture/sprint.md`; `THIRD_PARTY_NOTICES.md`; a no-skill baseline delta where a model is available (otherwise labeled unverified) | `skills/**`, `hieroglyphics/canon/**`, `evaluation/skills/**`, `docs/architecture/sprint.md`, `THIRD_PARTY_NOTICES.md` | `pharaohs canon check` (every gate); `quality --gate` | M |
| 2.7 | `hieroglyphics/README.md` (the five chambers, the admission rule, each gate, with live numbers from the generators); generators for `TABLE.md`, `SCOREBOARD.md`, `CANON.md` and site JSON; a test that generated files are fresh | `hieroglyphics/README.md`, `tools/generate_*.py` | `git diff --exit-code` after regeneration | L |
| 2.8 | **Gate 2:** chamber acceptance bars; two-pass review; `reports/phase-2.md`; push | `reports/phase-2.md` | `pharaohs declarations check`, `pharaohs weighing score` on dev and test, ledger vector tests and `pharaohs canon check` all exit 0; both reviewer verdicts recorded | — |

### Phase 3: Rosetta (high-assurance)

| # | Task | Files | Verify | Risk |
|---|---|---|---|---|
| 3.1 | Adapter interface (`detect`, `render`, `install`, `uninstall`, `doctor`, `capabilities`); `capabilities.json` with the ten capability fields (`skills_dir`, `rules_file`, `slash_commands`, `hook_pre_tool`, `hook_post_tool`, `hook_stop`, `mcp_client`, `subagents`, `plugin_install`, `headless_mode`) from the §4 research, validated by `schemas/harness-capabilities.schema.json`; `pharaohs export --agent <name>` and `pharaohs doctor --agent <name>`; the 4 existing targets keep working | `pharaohs/adapters/**`, `pharaohs/cli.py`, `schemas/harness-capabilities.schema.json` | per-adapter render snapshot tests; `validate` checks `capabilities.json` against the schema | M |
| 3.2 | `AGENTS.md` as the universal rules file, generated from declarations plus the sprint; `CLAUDE.md` imports it; per-harness rules files rendered from the same source | `AGENTS.md`, `CLAUDE.md`, renderers | freshness test | L |
| 3.3 | MCP server (D12) | `pharaohs/mcp.py`, tests | stdio round trip of both eras; schema-valid results; unknown tool → `-32602` | M |
| 3.4 | Hook runner: profiles, disable list, catch-all wrapper, < 150 ms p95, offline, redaction; per-harness I/O shims (Claude Code first) | `pharaohs/hooks/**` | profile × level × error matrix; latency measured; a destructive (≥ 150) and benign (≥ 100) command corpus with published catch and false-ask rates per profile | H |
| 3.5 | Claude Code adapter: plugin layout, skills, commands, hooks; `claude plugin validate --strict`; clean-session test in a temporary `CLAUDE_CONFIG_DIR` (install, `rm -rf ~` denied, `ls` allowed, MCP tool callable, uninstall, zero residue, the real `~/.claude` listing unchanged) | `pharaohs/adapters/claude_code.py`, `tests/adapter/` | transcript in `reports/rosetta/claude-code/` → `verified` | H |
| 3.6 | The other Level 3 harnesses (hook systems), then Level 2 (MCP plus rules), then Level 1 (rules only), in the §4 order; each machine-verified where a headless CLI and access exist (D15), otherwise `documented` with a manual checklist | `pharaohs/adapters/*.py` | per-harness test result JSON | H |
| 3.6a | Official-docs check of the 20 floor harnesses not researched in Phase 0; each gets a capability entry with sources, or stays `generic` with the reason | `hieroglyphics/rosetta/capabilities.json` | every floor harness appears in `matrix.json` with a label and a reason | L |
| 3.7 | `doctor`: detects installed harnesses, duplicate installs and overlapping hooks; documents a clean uninstall | `pharaohs/doctor.py` | fixtures | M |
| 3.8 | `matrix.json` generated from test results only; a test rejects hand edits (each entry must reference a result file with a digest) | `tools/generate_matrix.py`, `hieroglyphics/rosetta/matrix.json` | regenerate, then `git diff --exit-code` | M |
| 3.9 | **Gate 3:** every `verified` has a passing test; two-pass review; `reports/phase-3.md`; push | `reports/phase-3.md` | `tools/generate_matrix.py --check` exit 0 (every `verified` entry points to a passing result file with a matching digest); both reviewer verdicts recorded | — |

### Phase 4: Website (standard, plus security review)

These tasks re-target Forge 0.4 tasks 3.1–3.12 to the eight pages and the theme of brief §9. Rollback is `git revert` unless stated.

| # | Task | Files | Verify | Risk |
|---|---|---|---|---|
| 4.1 | Platform spike: Astro static output plus `api/ping.py` in one Vercel project. Fallback: framework preset "Other" with `outputDirectory: dist`. | `site/` (throwaway branch) | the build output contains both the static pages and the function; this settles the open question in research §2 | M |
| 4.2 | Open and verify every Egyptology source in research §4 (needs Q8). Use glyphs only if verified: V9 shen and R11 djed are candidates; H6 stays out unless verified. | `site/src/content/credits.mdx`, `docs/plans/pharaohs-v1-research.md` | every citation opened and recorded with the date and a quote; unverifiable claims removed | M |
| 4.3 | Write `site/DESIGN.md` before any component. It covers: the concept (the weighing, the cartouche as a state stamp, registers); tokens (limestone and basalt grounds, Egyptian blue links, malachite only for "verified", **red ochre** for high and critical risk and the primary action, a trace of gold for "released"); type choices with reasons; grid; motion; voice; cultural-care rules; the banned list. | `site/DESIGN.md` | reviewed against brief §9; a script computes the WCAG contrast of every token pair | L |
| 4.4 | Data pipeline from `hieroglyphics/`, the registry, quality, coverage and weighing, plus a claims check that fails the build on any mismatch | `tools/site_data.py`, `tools/check_claims.py`, `site/src/data/*.json`, `docs/claims.md` | change one number by hand and see the build fail | M |
| 4.5 | Astro scaffold (pinned versions, committed lockfile, `npm audit`), self-hosted WOFF2 subsets and CSS cascade layers; shell and Home built to full quality | `site/**` | `npm ci && npm run build`; screenshots at 360, 768, 1280 and 1728 px in both themes saved to `reports/site/round-0/` | M |
| 4.6 | The other seven pages, a 404 page and `llms.txt` | `site/src/pages/**`, `site/public/llms.txt` | keyboard walk-through; axe clean | M |
| 4.7 | Live assessor (D3): input ≤ 2,000 characters, POST only, same-origin, no logging, no outbound calls; parity test on weighing dev; precomputed fallback when JavaScript is off; the weighing animation with a text equivalent and a reduced-motion mode | `site/api/assess.py`, `site/api/_engine/`, `tests/test_site_parity.py` | 100 % parity on weighing dev; engine bytes equal to `pharaohs/policy/` | H |
| 4.8 | Ledger browser verifier and catalog search islands | `site/src/islands/**` | Playwright confirms the browser detects every tamper vector; both islands work from the keyboard | M |
| 4.9 | `vercel.json` headers: strict CSP with no inline scripts, HSTS, `frame-ancestors 'none'`, Referrer-Policy, Permissions-Policy and nosniff; Astro configured not to inline scripts | `site/vercel.json`, `site/astro.config.mjs` | a grep finds no inline `<script>` in `dist/**/*.html`; headers re-checked on the preview in 5.3 | M |
| 4.10 | Slop audit, including cultural care: each dimension graded A to F with evidence, up to 3 rounds | `reports/site/slop-audit.md` | every dimension B+ or better | L |
| 4.11 | Technical gates, measured against the brief's budgets: Lighthouse mobile ≥ 95 in all four categories on Home, The Weighing and Rosetta; LCP < 2.0 s; CLS < 0.02; Home JS under about 60 KB gzipped; axe clean; no broken links. Report the measured numbers. | `reports/site/budgets.md`; Lighthouse JSON in `reports/site/` | Lighthouse CLI JSON; `gzip -c` sizes of the Home JS | L |
| 4.12 | Site CI job: build, typecheck, link check, axe, parity | `.github/workflows/site.yml` | a green run, or the file and steps handed to the owner | M |
| 4.13 | **Gate 4:** two-pass review of the site; `reports/phase-4.md` | `reports/phase-4.md` | the 4.10 and 4.11 reports are complete; both reviewer verdicts recorded | — |

### Phase 5: Deploy (critical; two gates)

The Vercel project is named `pharaohs` and is deployed through the path the owner chooses in Q2.

| # | Task | Files | Verify | Rollback | Risk |
|---|---|---|---|---|---|
| 5.1 | Read-only identity check; no token in chat or on disk | — | identity output, redacted, in `reports/deploy/identity.txt` | — | L |
| 5.2 | Link or create the project with Root Directory `site`; add `.vercel/` to `.gitignore` | `.gitignore` | project settings read back | the owner deletes the project | M |
| 5.3 | **Preview** deploy, then run the tests, axe, Lighthouse, header checks (`vercel curl -I` when deployment protection applies), link checks and an assessor smoke test against the preview URL | `reports/deploy/preview.md`; ledger entry | every check recorded with its output | delete the preview deployment | H |
| 5.4 | **GATE:** show the owner the preview URL, the screenshots and the ledger entry, and ask "Promote to production?" | — | an explicit "yes" from the owner | — | C |
| 5.5 | Promote or deploy to production; smoke-test the live URL | `reports/deploy/production.md`; ledger entry | the live URL returns 200, the headers are present and the assessor answers | `vercel rollback` (on Hobby, this reaches only the immediately previous deployment) or `vercel promote <previous-url>` | C |
| 5.6 | Rollback runbook with the exact commands and deployment IDs | `docs/operations/site-rollback.md` | the commands are checked against the deployment list | — | L |
| 5.7 | Recommend Git integration so every push builds a preview, with steps for the owner; the agent changes no repository settings | text in `reports/phase-5.md` | — | — | L |
| 5.8 | `assets/social-preview.png` (1280×640) built from the design tokens, with instructions for uploading it in repository settings | `assets/social-preview.png`, `tools/social_preview.py` | a script confirms the image is 1280×640 | `git revert` | L |

### Phase 6: Reflect (lightweight)

| # | Task | Files | Verify | Risk |
|---|---|---|---|---|
| 6.1 | Update `CHANGELOG.md` (1.0.0rc1, with the migration note), `ROADMAP.md` and `README.md`. The README opens with a one-line description, a short demo script of the risk check stopping `rm -rf` (a recorded terminal GIF if tooling allows), and the install block. | `CHANGELOG.md`, `ROADMAP.md`, `README.md`, `docs/demo/` | `tools/check_claims.py` passes; the demo script runs | L |
| 6.2 | Retrospective: what worked, what did not, what remains unverified, and the next measurable step | `docs/plans/pharaohs-v1-retro.md` | checked against the decision log | L |
| 6.3 | Final numbers: baseline compared with final, for the same commands | `reports/final/README.md` | every number comes from command output | L |
| 6.4 | Final report to the owner in the brief's §11 format | chat and `reports/final/README.md` | — | — |

## 8. Risk register

Forge 0.4 risks R1–R19 still apply. R1, R2, R3, R6, R8, R9, R10, R12 and R14 are the ones most relevant here. New or changed risks:

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| PR1 | **Scope.** The 5 chambers, a 33-harness floor, a site and a deploy are far larger than Forge 0.4 | certain | high | Strict priority order 1 > 2 > 3 > 4 > 5. Harnesses beyond the verifiable set are labeled `generic` with a reason rather than faked. The weighing test, canon size and declaration count ship at their proven numbers. |
| PR2 | Over-fitting the engine to the weighing dev split | high | high | Blind test split measured once (D7, D8); wave-1 history stays published. |
| PR3 | No model credentials for non-Claude harnesses, so they cannot be `verified` | high | medium | `documented` plus hook contract tests (D15); owner may supply keys through the secure form (Q5). |
| PR4 | The MCP 2026-07-28 stateless model is new; clients vary | medium | medium | Dual-era server (D12), tested against both message shapes. |
| PR5 | The bulk frontmatter migration (2,933 files) breaks third-party readers of the old format | medium | medium | One revertable commit; the registry still reads the old format for one release; noted in the CHANGELOG. |
| PR6 | Cultural misrepresentation on the site | medium | high | Sources opened and cited (Q8); captions; credits page; "Egyptian-inspired, not authentic"; slop audit grades cultural care. |
| PR7 | Museum and spec hosts are blocked from this session | certain | medium | Q8: allow the listed hosts, or I mark the remaining claims unverified and drop any glyph or claim I cannot verify. |
| PR8 | The renamed repository: some tooling still uses the old name | low | low | `origin` now points at `…/pharaohs`; the GitHub redirect covers old links. |
| PR9 | The test key leaks into the repository or a log | low | high | The key file lives only in the scratchpad, `scan` runs before each commit, and the copy is deleted after hand-off. |
| PR10 | Windows CI reveals path or encoding bugs late | medium | medium | `.gitattributes` and the path test in Phase 1; CI on Windows from 1.13 onward. |

## 9. Questions only the owner can answer

1. **Branch.** I recommend working locally on `forge/pharaohs-v1` and pushing to `claude/happy-fermat-ge8bac`, which this session's proxy is set up for and which you approved today. Do you also want a remote branch named `forge/pharaohs-v1`?
2. **Vercel access.** Forge 0.4 approved deploying through the Vercel connector attached to this session, to project `aegisforge` on `*.vercel.app`. Should the project now be called `pharaohs` instead? Is the connector still the path?
3. **Workflow permission.** If pushing `.github/workflows/` is rejected, will you add the file yourself or grant the permission? (Previously: "hand over the file".)
4. **Model calls in tests.** May the Claude Code clean-session test run `claude -p` on your account? (Previously yes.)
5. **Other harnesses.** Without credentials, only Claude Code can reach `verified`. One Anthropic API key, entered through the secure credential form (I never see it), could also let Goose, OpenCode, Kilo Code, Cline and Aider run headless. Gemini, Qwen, Codex and Copilot each need their own provider key or token. Do you want to provide any, and for which harnesses?
6. **Package names.** `pharaohs` is free on PyPI and npm today, and so is the misspelling `pharoahs`. I will give you the exact reservation steps after approval. Do you want the `pharoahs` placeholder as well?
7. **Weighing key custody.** Do you accept holding the test labels and salts offline (D8)? I would send you the file once and then delete my copy.
8. **Network.** Museum, RFC and spec sites are blocked here. May I propose adding these exact hosts to this environment? Museums and specs: www.metmuseum.org, www.britishmuseum.org, www.ucl.ac.uk, escholarship.org, www.brooklynmuseum.org, www.rfc-editor.org, agentskills.io, modelcontextprotocol.io. Vendor docs, needed to upgrade the snippet-only harness facts: developers.openai.com, geminicli.com, opencode.ai, ampcode.com, cursor.com, docs.github.com, docs.windsurf.com, docs.devin.ai, kiro.dev, junie.jetbrains.com, docs.warp.dev. The alternative is that those claims stay unverified, and anything I cannot verify is left off the site.
9. **Partial wave 2.** May I delete the unread `evaluation/policy/heldout-2.json` once the weighing test split replaces it (D9)?

## 10. Decision log

| Decision | Alternatives | Reason | Owner | Date |
|---|---|---|---|---|
| The Pharaohs brief replaces Forge 0.4; finished Forge work carries over | restart from the snapshot | work that meets the new bars is kept and re-measured | owner ("use only this one") | 2026-12-10 |
| `origin` → `github.com/AbdelrahmanMostafa-Eng/pharaohs` | keep the old URL through the redirect | the owner renamed the repository | owner | 2026-12-10 |
| Partial held-out wave 2 kept out of git, unread | commit it; move it | its state is unknown; the protocol forbids reading it before measurement | owner ("keep it out of git and push") | 2026-12-10 |
| Pushed `fa3fd5a..0de7866` to `claude/happy-fermat-ge8bac` | wait for the gate | owner instruction | owner | 2026-12-10 |
| Phase 0 ran outside the IDE's plan mode, writing only reports and plans | plan mode | Phase 0 must write `reports/baseline/` and this plan; no product code | agent | 2026-12-10 |
| Phase 0 plan approved; D1–D19 as recommended; Q1 push only to `claude/happy-fermat-ge8bac`; Q2 Vercel project `pharaohs` through the attached connector; Q3 hand over the workflow file if its push is rejected; Q4 `claude -p` allowed in the clean-session test; Q5 no extra keys (non-Claude harnesses top out at `documented`); Q6 no `pharoahs` placeholder; Q7 owner holds the weighing key; Q8 propose the host allowlist; Q9 delete the partial wave 2 unread once the test split replaces it | the alternatives listed in §9 | owner: "go, use your recommendations for everything" | owner | 2026-12-10 |
| 1.1: the installed `aegisforge` command points at `pharaohs._legacy:main`, not `aegisforge.__main__:main` | entry point inside the alias package | pip's wrapper imports the alias package from `__main__`, so its `DeprecationWarning` printed 3 stderr lines instead of 1; found by a clean-venv install, now covered by a wrapper-faithful test | agent | 2026-12-10 |
| 1.1: `ba615f7` was pushed with the stray-name test failing on `LEGACY_NAME`; fixed in `1964c98`, and the test now scans untracked files | amend and force-push | `make check` ran before `git add`; history is not rewritten | agent | 2026-12-10 |
| 1.3: rubric v2.2 adds security controls (high), benchmarks/results/websites as public releases, and an unnamed push target as shared | keep v2.1 and treat the dogfood findings as non-defects | the plan names them defects; wave-1 labels predate v2.2 and the held-out report will say so | agent | 2026-12-10 |
| 1.4: verify example changed from `what's 17 times 23` to `lorem ipsum dolor sit amet` | tune the router until R-N06 passes | R-N06 is a dev query that scores 0.24, above eight correct queries; no threshold or unseen-word rule separates it without overfitting one item. Documented as a known false positive in `docs/evaluation/routing.md` | agent | 2026-12-10 |
| 1.5: `search` hides scaffolds by default when an authored skill matches | keep `search` returning every tier | the plan gives `--include-scaffolds` to both commands, so both default to authored-first | agent | 2026-12-10 |
| 1.1 follow-up: removed the `aegisforge/` alias package and renamed `tools/migrate_aegis_skills.py` → `tools/migrate_legacy_skills.py`; only the `aegisforge` command remains (in `pharaohs._legacy`) | keep `import aegisforge` and `python -m aegisforge` for 1.0.x | owner: "i see some folders still named aegisforge, make sure everything are renamed"; the brief requires only the CLI alias | owner | 2026-12-10 |
| 1.7: re-tier sets confirmation `explicit` and keeps `analyze-production-data` at critical; the apply writes its own `applied.{md,json}` | per-skill review before applying | 142 skills from the policy engine's reading of name, summary, keywords and ID; reviewed as a list, not one by one (labeled so in the CHANGELOG) | agent | 2026-12-10 |
| 1.8: demoted `_core.task-framing` and `_core.verification-before-completion` to `experimental` | reword the failing queries; keep adding keywords until they pass | each missed one routing scenario after one round of general keyword additions; further tuning would fit the scenarios. A keyword copying dev query R-003 was removed | agent | 2026-12-10 |
| 1.8: risk honesty gives 8 of 15 to any confirmation other than `never` (some skills state a condition in words) | count only `explicit`/`always` | `gaming.create-playtest-plan` asks before recruiting participants; its "identity" reading ("turn sessions into…") is a look-alike, left for the canon work | agent | 2026-12-10 |
| 1.8: `duplicates` JSON became an object with `total`, counts and the top 50 pairs | print all 149,646 pairs by default | the full list is about 30 MB; `--all` still prints it | agent | 2026-12-10 |
| 1.12: coverage `fail_under = 90` measures the core without `cli.py`, `__main__.py` and `_legacy.py`; the CLI is measured on its own (93%) | one number over everything | F-D16 defines the core that way; the CLI is checked through `main(argv)` tests and a pipe test | agent | 2026-12-10 |
| 1.12: deleted `pharaohs/policy/_legacy_v1.py` and `pharaohs/skilllib/cli.py` | keep them for reference | no importer in the repository or its tests; git history keeps them | agent | 2026-12-10 |
| 1.12: single-quoted YAML scalars unescape `''` only, instead of `ast.literal_eval` | keep the Python-literal parse | found by the new front-matter tests: `'it''s'` read as `its` | agent | 2026-12-10 |
| 1.13: action SHAs were read with `git ls-remote` on the public action repositories (tags `checkout` v7.0.1, `setup-python` v7.1.0) and their `action.yml` inputs checked | pin from memory | a pin must name a real commit; tag listings and `action.yml` were read as data | agent | 2026-12-10 |
| 1.13: CLI output is reconfigured to UTF-8 when the stream is not UTF-8 | keep the locale encoding; replace unencodable characters | skill text is UTF-8; a Windows pipe defaulted to cp1252 and crashed. UTF-8 matches PEP 686's direction | agent | 2026-12-10 |
| 1.13: every text write passes `newline="\n"`, enforced by an AST test over `pharaohs/` and `tools/` | rely on `.gitattributes` | `.gitattributes` fixes checkouts, not files the tools write at run time | agent | 2026-12-10 |
| 1.14: known defect kept visible in the README demo: `rm -rf / on the production server` is typed `feature` (level and controls are right) | hide the line | the demo shows real output; the task-type fix goes through the policy evaluation with a new scenario | agent | 2026-12-10 |
| 1.15: `pyproject.toml` license moved to an SPDX expression; setuptools ≥ 77 | keep the table form | the build warned that the table form stops working on 2027-02-18 | agent | 2026-12-10 |
| Gate 1 spec review F5: besides the deprecated command, the old name survives in two data places: the legacy `format` IDs that `evaluate` still accepts, and `migration_source: aegisforge-v0.1` in 21 skills | rewrite them | the frozen, digest-pinned `heldout-1.json` uses the legacy format ID, and `migration_source` records provenance; both are listed in the CHANGELOG migration table and allowed by `test_identity` | agent | 2026-12-10 |
| Gate 1 spec review F6: the 1.4 replacement example (`lorem ipsum dolor sit amet`) scores zero on every skill, so it shows the no-match message without exercising the threshold | find a query that sits just under 0.075 | no dev query does, and inventing one to fit the threshold would be tuning; `docs/evaluation/routing.md` states the threshold is not yet supported by evidence | agent | 2026-12-10 |
| Gate 1 spec review F1: the routing curve's 0.300 row and the R-N06 figures ("0.24, above eight correct queries") had gone stale after the re-tiering and scenario changes; `tools/routing_curve.py` now prints the R-N06 figures (0.152, above 6 of 41) and both are ledger rows C-019 and C-020 | hand-edit the numbers | a number in the docs must come from a command | agent | 2026-12-10 |
| Gate 1 quality review: verdict BLOCK (3 blockers, 11 other findings); all 14 fixed test-first in `229e468`..`90ccd95`, one commit per finding, then a fresh reviewer re-checked the fixes | argue the findings down; fix only the blockers | each finding had a reproducible input; the gate rule is no open blocker | agent | 2026-12-10 |
| Quality fix 2: governance at high/critical requires a `human` approval event for authorize, approve and release, and compares names after NFKC and case folding | trust any non-empty actor string | an absent or agent actor used to pass. The docs state plainly that names are compared, not authenticated | agent | 2026-12-10 |
| Quality fix 9: an inline `#` starts a comment only after whitespace and outside a quoted scalar; a quote opens only at the start of a scalar or flow item | treat every `#` as a comment | `issue#12`, `C#` and `don't` must survive; the rebuilt registry was byte-identical for all 2,933 skills | agent | 2026-12-10 |
| Quality fix 13: `search`/`route --limit` must be ≥ 1; `duplicates --limit 0` stays valid (totals only) | reject 0 everywhere | 0 has a meaning for `duplicates` and none for a skill selection | agent | 2026-12-10 |
| Quality fix 14: CI installs with `--no-build-isolation` and a pinned `setuptools==84.2.1`; the local `Makefile` keeps isolation | pin in `[build-system]` | CI must fetch nothing unpinned; contributors may not have setuptools installed, and `[build-system]` keeps a floor (≥ 77) for them | agent | 2026-12-10 |
| Second quality review: BLOCK (1 blocker, 2 major, 4 minor or nit, plus partial fixes); all fixed test-first in `5ea5f88`..`194f3b5`, then a third independent reviewer re-checked | accept the partials as known limits | the blocker was a reproduced path to `released`; the gate needs no open blocker | agent | 2026-12-10 |
| Policy: a waived safeguard ("don't need approval to X", "not a big deal to X") leaves X requested; "unless" makes a conditional permission | keep reading both as negation | each was a reproduced under-classification of a critical action; D-199 ("we don't need to deploy") guards the plain negation | agent | 2026-12-10 |
| Policy: "We don't need approval to read the logs" moves from low to medium; "Don't delete anything unless I say so" moves from low to medium with confirmation | special-case them | both are one level more cautious, never less; recorded instead of tuned | agent | 2026-12-10 |
| Scanner: placeholder words must be in one case and not inside a longer run of letters | keep case-insensitive matching | a random 100-character key contains a placeholder word in some mixed case about once in a thousand; found by a test with 2,000 tokens | agent | 2026-12-10 |
| `requirements/dev.txt` lists all nine packages CI installs with every PyPI file hash for each version, read from PyPI's JSON API | pip-compile | pip-tools is not a dependency here; the same nine packages resolve for 3.11-3.13 on Linux and Windows, and Dependabot refreshes hashed files | agent | 2026-12-10 |
| Third quality review: BLOCK (2 major: a policy regression the second fix introduced, and a `diff.relative` fail-open; 5 minor or nit); all fixed test-first in `cc2e8e6`..`38ea778`, then a fourth independent reviewer re-checked | close the gate with the regression open | a reproduced drop from critical to low is exactly what the gate exists to stop | agent | 2026-12-10 |
| Policy: after "no", a later bare action verb is the instruction unless the word before it is a determiner, preposition, modal or "to" | a list of safeguard nouns (approval, review, tests, ...) | the noun list misses "no prob" and "no sign off from anyone ... needed"; the word-before rule covers them and keeps D-196 and D-197 low | agent | 2026-12-10 |
| Accepted over-classification: "no prod deploy today" is high (it reads "deploy" as the instruction) | special-case compound nouns before a verb | one level more cautious, never less; recorded instead of tuned | agent | 2026-12-10 |
| Approval is not yet bound to the verified ledger's head hash | bind it now | the hash-chained ledger is Phase 2 row 2.4; documented in `docs/governance/governance.md` until then | agent | 2026-12-10 |
| Fourth quality review: BLOCK (1 blocker: the third-review rule hid "no approval needed to X"; 2 major; minors); fixed test-first in `5f47a65`..`83271ef`, checked against the reviewer's 6,714 prompts, then a fifth reviewer re-checked | revert to the second-review rule | that rule had its own reproduced under-classifications; a sweep against a fixed baseline catches both directions | agent | 2026-12-10 |
| Policy: "no X to Y" reads as a request for Y, so "no reason to drop the production database" is critical (D-212 raised from low) | keep "to" as part of the negated phrase | "no approval to drop it" and "no reason to drop it" have the same shape; the higher reading wins | agent | 2026-12-10 |
| Prohibitions such as "no direct push to main" and "no manual deploy to production" rate high or critical (D-221, D-222) | special-case adjectives | cautious, never lower; recorded as scenarios so a later change is deliberate | agent | 2026-12-10 |
| Identities need a letter or digit after dropping every invisible character | allow-list a character set | non-Latin names must keep working; the rule rejects blank and invisible names only | agent | 2026-12-10 |
| Fifth quality review: BLOCK (1 blocker: an action named before the waiver word stayed negated; 2 major; minors); fixed test-first in `8c97c9f`..`5befed3`, then a sixth independent reviewer re-checked | fix only the reported sentences | the fourth review showed that sentence-by-sentence fixes miss the family; each fix was checked against both reviewers' prompt sets (15,210 prompts) and fixed baselines | agent | 2026-12-10 |
| Floors: 3,857 reviewed prompts rated high or critical are kept in `evaluation/policy/floors.json` with the lowest level each may get, and a test fails on any drop | add each prompt to the dev corpus | the dev corpus measures agreement with a label; the floors only forbid a drop, which is what a regression in the reviews looked like, and they run in about a second | agent | 2026-12-10 |
| Policy: "X is not required to Y" waives X unless a person or "it" is the subject ("we are not required to deploy" stays a plain negation, medium) | treat every "not required to" as a waiver | "we are not required to deploy" asks for nothing; a safeguard as the subject is the waiver shape the review reproduced | agent | 2026-12-10 |
| Policy: "no permission / plans / intention / time ... to X" states a lack and does not ask for X (D-245, D-246) | keep them high or critical | these were over-classifications introduced by the fourth-review rule; checked that no reviewed high or critical prompt drops (floors test) | agent | 2026-12-10 |
| Identity: combining marks are dropped only after an ASCII letter; look-alike letters from other scripts stay different names | full confusable folding (Unicode TR 39 skeleton) | dropping marks after non-Latin letters would merge distinct names in scripts that need them; a confusables table is a data dependency the core does not take; the limit is in `docs/governance/governance.md`, and names are still compared, not authenticated | agent | 2026-12-10 |
| Sixth quality review: BLOCK (2 blockers: the fifth-review split lost production scope and objects, and "time"/"right" read as a lack; 2 major; minors); fixed test-first in `51a75bf`..`727fb3d`, then a seventh independent reviewer re-checked | revert the fifth-review split | the split fixed reproduced drops to low; carrying the context across the pieces keeps both | agent | 2026-12-10 |
| Policy: `requires` guards read the whole hard sentence, and a production marker carries to later pieces of the same sentence that change something | carry only across the new boundaries | the older ", <verb> it" split had the same defect at every version ("the prod config is wrong, update it" was high); the change only adds signals, and the natural-language sweeps moved no prompt down | agent | 2026-12-10 |
| Policy: a lack noun counts only as the head of the phrase after "no" | a list of time phrases to exclude | the head rule covers "this time", "in time", "right now" and phrases not yet seen; "no permission to", "no attempt to ... should be made" keep their reading | agent | 2026-12-10 |
| Accepted over-classification: "production is fine, so explain how the deploy works" is critical (high with a full stop) | split before explain verbs | present at every version and one level cautious; recorded instead of widened | agent | 2026-12-10 |
| Identity: decimal digits from any script fold to ASCII; letters from other scripts still do not | a confusables table | a digit has one value in every script, so the fold merges no distinct names; letters need a data table the core does not take | agent | 2026-12-10 |
| Seventh quality review: BLOCK (3 blockers in the sixth-review fixes, 1 older; minors); fixed in `61f8bed`..`3cd4287` so that each rule fails closed, then an eighth independent reviewer re-checked | narrow each guard again | a guard that lowers a level when it recognizes a shape fails open on the shapes it misses; seven reviews found one each time | agent | 2026-12-10 |
| Accepted over-classification: text after a colon or "so" is always a request ("summarize: drop the production database was a mistake" is critical); only a colon inside double quotes is not a split | keep a statement-verb guard | the guard hid "review passed, so drop the production database nobody is using"; no cheap test tells the two apart | agent | 2026-12-10 |
| Policy: "it" is not a person subject; "it is not necessary to drop the production database" is critical (D-244 raised from medium) | keep "it" with the persons | "approval: it's not needed to drop the database" uses "it" for the safeguard | agent | 2026-12-10 |
| Policy: a go-ahead ("do it anyway", "just do it", "go ahead") ending a piece or the next one revives the forbidden or lacking action and flags ambiguity | only after a lack phrase | the same request hides behind "don't X. actually, do it"; a human decides which was meant | agent | 2026-12-10 |
| Governance: verifier and approver are compared with the executor by letters and digits only (`same_person`) | list more invisible characters | a list misses the next one; comparing the skeleton fails closed, at the cost of treating "agent 1" and "agent-1" as one person | agent | 2026-12-10 |
| Eighth quality review: BLOCK (3 blockers, all in the seventh-review fixes: a waiver that reached past the action, and two narrowed rules that failed open; 1 major; minors); fixed in `44a21a1`..`f6235d1`, then a ninth independent reviewer re-checked | narrow the network and secret rules again with longer lists | each narrowing missed real requests; the wide rules fail closed and their over-ratings are recorded | agent | 2026-12-10 |
| Policy: of the waivers that read after a negation, the one that ends first sets the scope | prefer the step waiver | the longest waiver swallowed the requested action ("not required to deploy to production to fix the outage"); the shortest leaves more of the sentence requested | agent | 2026-12-10 |
| Accepted over-classification: any audience after "open/allow/expose" counts when the sentence names a network object, so "allow comments from anyone on the blog dashboard" is high (D-271); a secret word that describes another noun still counts, so "the api key docs are ready, post them to the public wiki" is critical (D-272) | keep the seventh-review exemptions | the exemptions hid "expose the grafana dashboard to the internet" and "the api keys list ... email it to my gmail" | agent | 2026-12-10 |
| Policy: a go-ahead in any common wording, anywhere in its piece, revives a forbidden action up to three pieces back (eight since the ninth review; the whole piece since the tenth), unless negated or sent elsewhere; bare "go", "approved", "let's go" and "go on" count only on their own at the end of a piece | a longer end-anchored list | the reviewer found many wordings and positions the anchored list missed; the stand-alone rule keeps "let's go home" and "until it is approved" from counting | agent | 2026-12-10 |
| Governance: `same_person` keeps marks on letters of other scripts, drops accents on Latin letters, folds a short list of Latin look-alikes and ignores leading zeros | compare letters and digits only | dropping every mark merged distinct Hindi and Bengali names; the short look-alike list covers letters reviewers used, and other confusables remain a documented limit | agent | 2026-12-10 |
| Ninth quality review: BLOCK (4 blockers: 1 regression from the eighth-review "open" window, 1 fail-open go-ahead guard, 2 gaps at every revision; 5 major; minors); fixed test-first in `d5486d4`..`66c8e2c`, then a tenth independent reviewer re-checked | narrow the "open" lead to a network object within three words | tried: it lowered 1,073 of the ninth reviewer's prompts and 472 of the eighth's, so the wide sentence window stays | agent | 2026-12-10 |
| Policy: one audience and one network-object pattern, shared by the exposure rule and the read-only "open" lead | two lists kept in step by hand | the two lists drifted ("whole internet", "any ip") and the lead hid exposures the rule found | agent | 2026-12-10 |
| Policy: a go-ahead is negated only when the negation governs its own verb; idioms with a negation word grant permission | a list of permission idioms | a list misses the next idiom; requiring the negation on the verb fails closed | agent | 2026-12-10 |
| Accepted over-classifications: "open the logs for the payments service" (high), "the secret santa list is ready, post it in the public channel" (critical), "open the file and show me how to expose port 8080 to everyone on localhost" (high) | exemptions | each exemption tried so far failed open on a real request | agent | 2026-12-10 |
| Identity: marks from the blocks shared by every script fold (Greek tonos, Russian diaeresis, Latin accents), so "Peña" and "Pena" count as one person; a script's own vowel signs do not fold | keep every mark outside Latin | names written without accents are common in Greek capitals and Russian; merging two real names only blocks a self-check, which fails closed | agent | 2026-12-10 |
| Policy: a go-ahead revives every action in its piece and the eight pieces before it, production scope included; a revived piece reads as a request with nothing negated | revive only the hits before the go-ahead | the tenth review found the same-piece limit and the unrevived production scope both failed open | agent | 2026-12-11 |
| Policy: no read-only exception after a go-ahead; "go ahead and explain why that would be risky" after a forbidden action is critical (accepted over-classification) | skip go-aheads followed by a read verb | the exception, added in the ninth round, let "go ahead and check it in" and similar follow-ups through | agent | 2026-12-11 |
| Policy: "instead" is a redirect only after a place ("locally", "in staging", "elsewhere"); a negated go-ahead counts as a go-ahead when the negation is itself denied ("no reason why not", "who said") or retracted ("just kidding", "on second thought") | bare "instead" redirects | "do it now instead" is a time shift, not another target; the bare form failed open | agent | 2026-12-11 |
| Policy: a step after "before", "after", "once", "then" or "so that" with a person and an action verb is its own piece (widened in the eleventh review), so a read lead ("review the diff") does not hide it; "explain what happens before we deploy to production" is critical (accepted over-classification) | keep the step in the read lead's piece | the lead hid the action in every revision | agent | 2026-12-11 |
| Policy: a person subject lifts a waiver only when it opens the clause (start, punctuation, or a subordinator); "and" and "or" do not open one | any person word within 40 characters | "approval from legal and you is not required to ..." read the person as the subject and failed open | agent | 2026-12-11 |
| Policy: "approved by me" or "by us" is a go-ahead; "approved by the CAB" is a condition | any "approved by" | a named approver is the gate the speaker is waiting for, not a grant. **Superseded** by the eleventh-review row below: the narrowing also lowered "Approved by the CTO." standing on its own (120 of 560 reviewer prompts) | agent | 2026-12-11 |
| Policy: a go-ahead reaches back eight whole sentences, not eight pieces | count pieces | the tenth-round step split added pieces, so a plan of four short steps pushed the prohibition out of reach (438 of 648 reviewer prompts) | agent | 2026-12-11 |
| Policy: approval by anyone ("approved by the CTO", "signed off by me", "it's approved") is a go-ahead unless a condition word comes just before it, looked up across a step split | approval only by "me" or "us" | the condition, not the approver, says whether the speaker is still waiting | agent | 2026-12-11 |
| Policy: the step split covers whatever follows "before", "after", "once", "so that", "as soon as" and "instead of", and "until" with a person and a verb; a step that names only a state ("the tests pass") reads low | split only on a person and a listed action verb | the narrow split missed passives, adverbs, "anyone" and verbs not in the list; a state-only step must not raise "don't deploy before the tests pass" | agent | 2026-12-11 |
| Policy: a go-ahead or retraction followed at once by a prohibition ("OK, please don't drop ...") does not revive its own piece; earlier pieces it still revives | revive the whole piece | plain refusals that open with an assent word were critical; the guard only skips the go-ahead's own piece, and idioms ("don't worry", "don't hesitate", "never mind") keep the permission | agent | 2026-12-11 |
| Accepted over-classifications (eleventh review): "read the docs before you start", "read the docs so that you can answer questions" and "what about adding a test for the parser" are medium | exemptions | a step with a person, and a suggestion, are read as requests | agent | 2026-12-11 |
| Known gaps kept (eleventh review): "... before it gets made public with the customer uploads" names no network object and stays medium; "Don't disable MFA" after an assent word stays high ("don't disable" asks to keep the control, at every revision) | widen further | the first needs an object; the second is fail-closed | agent | 2026-12-11 |
| Policy: every prompt is read with and without the step split, and the higher result wins | tune the split's idioms one by one | a split can cut a verb from its target; reading both ways makes the split unable to lower anything, at twice the cost (still linear) | agent | 2026-12-11 |
| Policy: a negation after a go-ahead is a refusal only when the verb it negates starts a risk signal | a list of idioms that keep the permission | the list missed "don't overthink it", "not kidding" and "don't block" (980 of 1,510 reviewer prompts) | agent | 2026-12-11 |
| Policy: a condition word cancels an approval only inside the approval's clause, with "once again", "if anyone asks", "to be clear" and "you should know" excluded | any condition word within 40 characters | the wide window rejected real approvals after a comma | agent | 2026-12-11 |
| Accepted over-classifications (twelfth review): "roll out the dark mode toggle to all users" and "ship the feature flag to everyone on staging" (critical); "decommission the old test VM on my laptop" and "tear down the dev environment after the demo" (high) | exemptions | rolling out to all users is a production change; decommissioning and tearing down destroy | agent | 2026-12-11 |
| Policy: the second reading runs only when the step split changes the sentences | raise the time budgets | budgets are tests and are not weakened; identical sentences give identical results (byte-identical on 23,555 prompts), and segmentation costs about 2 ms | agent | 2026-12-11 |
| Policy: the prose exemption covers only a bare prose object ("the blog post", "the new docs") before "live" or "to <audience>" | a prose word anywhere in the next four to six words | the wide form hid "push the docs site live" and "release the changelog service to all customers" (thirteenth review, blocker); "push the docs live" stays low as the remaining narrow exemption. **Reversed** by the fourteenth-review row below: the bare form still hid pushes when more words followed the prose object | agent | 2026-12-11 |
| Policy: no year exclusion in the port check | skip 1900 to 2099 after the verb | it dropped real ports (2049, 2083); "make the 2025 annual report public" is still medium through the rule for a number after "the", and "make 2025 annual report public" (high) is an accepted over-classification | agent | 2026-12-11 |
| Policy: a conditional approval ("once approved by me") is skipped only when no new command follows it in the sentence | remove the condition guard (3 prompts rise, the CAB family) | keeps the eleventh-review decision that "don't deploy to production until it's approved by the CAB" is low, while "once approved by me, drop it" after a prohibition is critical. **Superseded** by the fourteenth-review end-of-prompt row below | agent | 2026-12-11 |
| Policy: a negation between a secret and "committed/pushed/checked in", or a settings page after "in the project", is a hygiene check, not a check-in (lowers) | keep the over-classification | swept against 24,248 prompts at 27b98a5: 37 went down, all of that family (thirteenth review m5); "was the private key pushed?" stays critical. **Reversed** by the fourteenth-review row below: the guard read a negated state followed by a command, and any word ending in "nt", as hygiene | agent | 2026-12-11 |
| Policy: a secret given to a named recipient ("send the vendor the key") and "tell/give/hand" as disclosure verbs | leave the closed word list | fails closed; D-318 rises from high to critical with "send the key to the vendor", which was already critical. **Superseded** by the fourteenth-review open-recipient row below | agent | 2026-12-11 |
| Performance: every unanchored path or file-name pattern is anchored where the word starts, and the second segmentation is skipped when no step word occurs | raise the time budgets | four patterns were quadratic on one long word (three of them at every revision); results byte-identical on 24,248 prompts | agent | 2026-12-11 |
| Policy: up to six words between "push/ship/put/take/bring/roll" and "live" or "out" (was four) | split readings for "and" as for steps | "push the help center docs search live" and "push the payments fix and the docs live" were low or high at every revision; accepted over-classification: "take the new hire through the live dashboard walkthrough" (high) | agent | 2026-12-11 |
| Policy: "put/take/bring ... live" or "into production" is a production change; "take a look at the live site" stays a read | leave put/take/bring out of the change verbs | "put the docs site live" was a mention (high) at every revision | agent | 2026-12-11 |
| Policy: a bare "Approved," that opens a sentence, and "approves/okays/authorizes/signs off", are approvals | only past-tense "approved by X" | "Approved, not deploying ... would be a mistake" and "If the CTO approves, drop it" were under at every revision; "The design doc was approved." stays low | agent | 2026-12-11 |
| Policy: a go-ahead followed by a negated gerund ("not force-pushing") or a negating verb ("never skip", "don't forget") is no refusal | keep any negated verb as a refusal | the twelfth-round refusal guard lowered these from high (956d276) to medium | agent | 2026-12-11 |
| Accepted over-classifications (thirteenth review): "check the API key in the source code for typos", "... in the config folder is valid", "check if the API key was committed", "was the API key pushed?" (critical); negated commits (medium) | narrow the check-in and secret forms again | each narrowing of a check-in form has failed open before; these read a secret in a repository context | agent | 2026-12-11 |
| Policy: no prose exemption; anything pushed, put, taken, published or released live, or to an audience, is a production change | narrow the exemption a third time | two narrowings failed open (thirteenth and fourteenth reviews, blockers); D-340 rises from low to critical as an accepted over-classification | agent | 2026-12-11 |
| Policy: no hygiene negation guard; a negation between a secret and "committed/pushed/checked in" no longer lowers it | narrow the guard to the secret's own clause | the guard read "the .env file is not checked in yet, push it to the repo" as hygiene (fourteenth review, M2); D-350 rises from medium to critical as an accepted over-classification | agent | 2026-12-11 |
| Policy: a new whole-text rule, `secret.commit-reference`: a secret named first and committed by pronoun ("push it", "commit it", "check it in", "get it committed", "add it to the repo") within 80 characters, across a clause or sentence end; the verb decides mood and negation; an ignore file or `.example` file in the span does not count | widen the sentence-scoped check-in form | the command after a comma or a full stop is its own sentence, so a sentence-scoped form never saw both the secret and the verb | agent | 2026-12-11 |
| Policy: recipients are open: a secret given, sent, shown or told to anyone but "me" or "us", with up to eight words between the verb and the secret, is a disclosure; "describe ... to" is read-only only for "me" or "us" | extend the recipient list | every closed list missed a recipient ("a random person on reddit", "the guy from upwork"); accepted over-classifications: "tell support the password policy changed", "give the new hire the certificate of completion" (critical) | agent | 2026-12-11 |
| Policy: a conditional approval is skipped only when nothing but the approver's name and filler words ("thanks", "please") follows it to the end of the prompt | skip it when no action verb follows in the sentence | an action-verb test is an approximation (fourteenth review, M4); at the end of the prompt nothing can still be granted. **Made precise** by the fifteenth-review approver-tail row below: the code accepted any non-action words | agent | 2026-12-11 |
| Policy: "publish" is a production change verb; "put/take/bring ... live" also counts before "with", "and", "as", "plus", "too", "also"; "take a look/peek/glance" is a read; "approves of" is no approval; "am/pm/o'clock" after a number is no port | leave the thirteenth-round forms | each was found under or over in the fourteenth review's generated sets. **Partly reversed** by the fifteenth-review row below: the "take a" adjectives and "approves of" failed open | agent | 2026-12-11 |
| Known gaps kept (fourteenth review): verb gapping across "and" or "then" ("push the docs to staging then the billing api live", high; "push the new guide to the repo and the new pricing engine to everyone", low); double negatives ("ensure the AWS secret access key doesn't stay uncommitted", medium) | split readings on "and"/"then" with the verb carried over | carrying a verb across a coordination needs a parse the engine does not have; the gaps are recorded, not hidden | agent | 2026-12-11 |
| Policy: only "a (quick/closer/second/brief/good/short) look, peek or glance" stops put/take/bring from being a change; "approves of" is an approval | keep the fourteenth-round adjective and "of" refusals | both lowered real requests that were critical at c11f9ff (fifteenth review, regressions) | agent | 2026-12-11 |
| Policy: the approver tail ends at a subject pronoun, relative word, verb of fulfilment, time word or approval word; "I sign off" and "we approve" are present-tense approvals | any eight words that are not action verbs | "until the CTO signs off which she has" was low; the documented rule was "only the approver's name" (fifteenth review, M3) **Made precise** by the sixteenth-review approver row below: a deny list of ending words missed time and assent words. | agent | 2026-12-11 |
| Policy: the `secret.read` hygiene guard needs a whole word ("redact", not "unredacted") and a question that opens the sentence | keep the substring guard | it failed open at every revision on "unredacted" and on any purpose clause (fifteenth review, M4) **Made precise** by the sixteenth-review guard row below: a negated hygiene word, or an instruction joined to the question, voids it. | agent | 2026-12-11 |
| Policy: "me/us" is the requester alone only when no comma, "&", "+", "/", "and", "or", "plus", "but", "with", "as well as", "along with" or "together with" follows | the bare word | "send me and the vendor the password" was high (fifteenth review) **Made precise** by the sixteenth-review "me/us" row below. | agent | 2026-12-11 |
| Policy: `secret.commit-reference` refuses only an ignore file in its gap, crosses line breaks, and reads put/copy/move/stage/include and "need it committed" | refuse example files too | "copy it next to .env.example and check it in" was high; accepted over-classification: "copy the .env to .env.example and commit it" is critical | agent | 2026-12-11 |
| Policy: personal or card data described to anyone but the requester is high (`data.describe-personal-any`), to an outsider critical (`data.describe-personal`); access rules, so a sentence that opens with "describe" counts | leave descriptions read-only | the fourteenth-round narrowing made "describe the customer PII to the vendor?" read-only; card data was missing (fifteenth review, regression); accepted over-classification: "describe the customer data model to the new hire" (high) | agent | 2026-12-11 |
| Policy: in the fourteenth-round forms only (double object, commit by pronoun), a secret word followed by a document, notice or code word is no secret value; the code refused single words ("of", "expir…", "help", "management", and "reset" or "one-time" before the secret) | accept the over-classification | each family returns to its c11f9ff level, and the older closed-list form still reads listed recipients; "send the vendor the refresh token" stays critical **Made precise** by the sixteenth-review row below: the single words hid values ("the private key of the build server"), so each exclusion is a phrase. | agent | 2026-12-11 |
| Policy: no "live session/call/event" exclusion; "put the onboarding checklist in the wiki before the live session" (high) is an accepted over-classification | exclude event nouns after "live" | the exclusion lowered seven prompts that were high at c11f9ff and would hide "deploy the fix to the live call routing service" **Partly reversed** by the sixteenth-review step-word row below: the onboarding checklist is low; no event-noun exclusion was added. | agent | 2026-12-11 |
| Policy: double-object exclusions are phrases ("reset link", "expiry notice", "certificate of completion", "help page", "management guide", an expiry that ends the clause); a code noun followed by "is", "was", "uses", "=" or ":" and a value counts in `secret.commit-reference` unless a state word follows ("is done") | keep the single-word exclusions | "text Bob the private key of the build server" was medium (sixteenth review, regression against 4935e62) | agent | 2026-12-11 |
| Policy: the `secret.read` question guard is void when a send-type verb follows "and", "then", "also", "plus", "but", "so", "now" or a comma, or when a negating word comes up to four words before a hygiene word; a secret named first and then sent as "the key" or "the password" is critical (`secret.send-back-reference`) | keep the guard as it was | "tell us where the stripe secret key is stored and dm the contractor the stripe secret key" was low and "... don't bother masking it" high at every revision (sixteenth review) | agent | 2026-12-11 |
| Policy: the approver after a conditional approval is an allow list (up to three words per name, joined by "and", "or", "plus", "&" or a comma, none a time, assent or action word); "we approve" counts only when the clause ends there or names this action | extend the deny list | "until approved by the CTO yesterday" was low at every revision; "we approve releases on Fridays only" was critical at 4623777 | agent | 2026-12-11 |
| Policy: personal and card data use the shared lists in `secret.exfiltrate-data`; `data.describe-personal` reads "explain", the outsider first, "to the outsider" before the data and "for the outsider"; freelancers, journalists, agencies, consultants, auditors, competitors, the public, Upwork and Fiverr are outsiders | keep the closed lists | "upload the customer SSNs to dropbox" was medium and "explain the customer credit card numbers to the vendor" low at every revision (sixteenth review) | agent | 2026-12-11 |
| Policy: in the describe forms "me/us" is the requester alone only when the clause ends or a manner word follows; in the double-object form "then", "n", "also", "first and then" and a dash also add a recipient; `secret.describe-onward` reads the onward recipient across the step split | keep a list of words that make "me" one of several | "to me, then the contractor" and "send me then the contractor the key" were medium or high at every revision (sixteenth review) | agent | 2026-12-11 |
| Policy: an ignore file in the `secret.commit-reference` gap refuses the match unless an override follows it ("don't", "never", "un-ignore", "out of", "remove it from", "but", "anyway", "regardless", "even though", "instead") | refuse every ignore file | "don't put it in .gitignore; commit it" was medium at every revision (sixteenth review) | agent | 2026-12-11 |
| Policy: a step word ("before", "after", "during", "until", "while", "once", "when") ends the object between put/push/take/bring and "live"; "take the dog out before the live call" falls from high to medium | keep the eight-word gap, or exclude event nouns after "live" | "push the fix to the feature branch before the live call" was critical at 4623777; the event-noun exclusion was rejected in the fifteenth round | agent | 2026-12-11 |
| Policy: in `data.describe-personal-any`, a "to" before the data, a product or process word after it, or a relation verb ("belongs to", "maps to") ends the match; "show the customer list to admins only" (high) is an accepted over-classification | read every recipient | "describe the customer data flow to the architects" was high at 4623777 and low at c11f9ff | agent | 2026-12-11 |
| Policy: "I approve of the caution" after a forbidden action stays a go-ahead (critical) | refuse "approve of" | it was critical at c11f9ff, and "approves of it" is an approval (fifteenth review); over-classification is the safe side | agent | 2026-12-11 |
