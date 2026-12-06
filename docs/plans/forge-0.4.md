# Forge 0.4 implementation plan

Status: **Approved by the owner on 2026-12-06** ("yes for everything … your recommendations, do them"). Phase 1 in progress.

## Outcome

AegisForge 0.4 has a core whose risk and routing behavior is measured on a held-out corpus. It adds a small, tested methodology layer, delivered as a Claude Code plugin that enforces the governance spine through hooks. A website on Vercel teaches the method, runs the real engine, and shows only numbers produced by commands.

## Scope

- **In scope:** the five phases of the Forge 0.4 brief (harden the core; methodology skills and a Claude Code adapter; the website; a two-gate Vercel deploy; the retrospective).
- **Out of scope:**
  - Runtime dependencies for the core.
  - Rewriting or deleting the 2,905 generated scaffolds. They are re-tiered and demoted in discovery, not removed.
  - Installing anything into the real `~/.claude`.
  - Analytics or a custom domain.
  - Acceptance-testing the Codex, Cursor, and generic exports.
  - Porting any reference project's files.

## Assessment and workflow

`aegisforge assess` on the mission (current engine, run 2026-12-06):

```text
risk_level: critical   workflow: high-assurance   requires_confirmation: true
reasons: production scope; operational or infrastructure impact; the request may require clarification
controls: task framing, targeted verification, additional verification, review change surface,
          threat model or security review, explicit authorization, independent verification,
          rollback or recovery plan, human approval, release evidence, post-change observation
```

**Workflow chosen: high-assurance for the mission.** The engine reached the right level for partly wrong reasons: it reports `external_side_effects: false` for a task that ends in a public deploy. The per-phase results show the same weakness, and they are part of the evidence for Phase 1:

| Phase | Engine says | Workflow used | Why it differs |
|---|---|---|---|
| 1 Harden core | high / high-assurance ("secret handling") | **high-assurance** | Correct level, thin reason. The real drivers are policy behavior that gates other work, a bulk metadata edit of thousands of files, and CI activation. |
| 2 Methodology + adapter | **low / lightweight** | **high-assurance** | Under-classification. Hooks that allow or deny an agent's shell commands are a security control surface. |
| 3 Website | **critical** ("production scope", triggered by *live* in "live assessor") | **standard**, plus a security review of the assessor function | False positive on *live* used as an adjective. Nothing ships until Phase 4. |
| 4 Deploy | critical / high-assurance (`external_side_effects: false`) | **critical** | Right level, but a public deploy is the clearest external side effect there is. |
| 5 Reflect | medium / standard | lightweight | Docs only. |

The controls named above apply: explicit authorization at the Phase 0 gate and the production gate, an independent reviewer subagent at each phase gate, rollback steps per task, and release evidence for Phase 4.

## What Phase 0 found

Full numbers and commands are in [`reports/baseline/README.md`](../../reports/baseline/README.md). These findings change the plan:

1. `make check` **fails on a fresh clone**: registry freshness is mtime-based, so CI would flake.
2. `quality` is **inverted**: scaffolds 75, hand-written skills 69 to 79, zero eligible for stable, including the 6 skills already marked `stable`.
3. The 6 stable skills declare `test_status: scenario-tested`, but **no skill scenarios exist** in the repo. They were promoted on assertion.
4. 2,905 scaffolds share one template. 2,910 skills declare `low`/`never`. All 12 packs are pure scaffolds.
5. The 8 probes reproduce exactly. Inflections also slip (`migration`, `payments`, `Deploying`), as do `curl … | sh` and `--no-verify`.
6. Core coverage is 67 %; `mypy --strict` reports 18 errors; ruff reports 40 findings.
7. `export --agent claude-code` is a file copy, not a plugin.
8. The GitHub repository is **public**, so site links to source will resolve.

## Reference projects: first-hand findings

Three read-only subagents read shallow clones in `/tmp/aegis-ref/*-wrap/` and executed nothing. All three are MIT:

| Project | Commit read | Copyright line (from LICENSE) |
|---|---|---|
| obra/superpowers | `22f0b463` (v7.0.2) | Copyright (c) 2025 Jesse Vincent |
| affaan-m/ECC | `4adeee67` (v2.2.3) | Copyright (c) 2026 Affaan Mustafa |
| garrytan/gstack | `905a8917` | Copyright (c) 2026 Garry Tan |

Sub-licenses to keep out:

- ECC `skills/osint-investigation/` is **CC-BY-SA-4.0**.
- 8 ECC supply-chain skills are Apache-2.0.
- One ECC skill directory is MIT under Matt Pocock's copyright.
- superpowers `skills/writing-skills/references/anthropic-best-practices.md` appears to be a copy of Anthropic's docs with no license header.
- gstack's design-audit rule catalog is partly derived from *impeccable* (Paul Bakaus, Apache-2.0; listed in gstack `NOTICE.md`). Only the categories are paraphrased, with credit.

None of these are used.

### Comparison matrix

| Capability | AegisForge today | superpowers | ECC | gstack | Forge 0.4 takes |
|---|---|---|---|---|---|
| Decide *whether* and how carefully | `assess` with deterministic levels and controls (weak lexicon) | none (every task gets the full process) | none (profiles are global, not per task) | scope classifier for review routing (`lib/autoplan-scope.ts`) | Keep AegisForge's model; harden it (Phase 1) |
| Process discipline | plan template only | brainstorm → plan → TDD → subagents → review → finish, with absolute rules | rules files, "MUST BE USED" agents | Think → Plan → Build → Review → Test → Ship → Reflect role skills | The Sprint, with ceremony scaled by `assess` |
| Plan format | outcome, tasks, rollback | Interfaces, `Run:`/`Expected:` per step, Review Focus, proportion check | — | CEO / eng / design plan reviews | superpowers' step schema plus our risk tag and rollback per task |
| Review | independent-review skill (text only) | one reviewer, spec then quality, "do not trust the report", capped fix loop, rulings | code-reviewer agent | blocking floor with 4-part proof; specialists dispatched by diff scope; gate-integrity catalog | two separate reviewer subagents; blocking needs proof; gate-integrity checks; rulings in the ledger |
| Runtime enforcement | none | SessionStart bootstrap only | ~28 hook registrations; profiles `minimal/standard/strict`; disable list; per-class fail-open or fail-closed | `careful` / `freeze` / `guard` PreToolUse hooks; 98.1 % catch on 948 destructive commands, 0.39 % false asks (their README) | Our hooks call `assess`; ECC's profile mechanics; gstack's measurement method |
| Install hygiene | none | — | install-state ledger with sha256, per-target doctor, duplicate and scope detection | writes into global settings by default | ECC's doctor and duplicate detection, isolated to the plugin; never touch global config |
| Agent-surface security | trust-model doc | — | AgentShield (external npm; can upload config) | `repo-trap-scan.ts` (~58 static rules); `/cso` removed after losing to a plain prompt | Our own static scanner (`scan --agent-config`) from public rule categories |
| Evidence | ledger with outcomes, approval, verifier | progress ledger plus `Ruling:` lines | local metrics JSONL | review log bound to commit, tree, and a dirty fingerprint; CURRENT / STALE / UNVERIFIED | Hash-chained ledger, tree-bound freshness, ruling entries |
| Learning | none | — | instincts injected automatically (an injection path) | learnings re-injected (inferred poisoning surface) | Lessons *proposed* from the ledger; a human promotes them; nothing is auto-injected |
| Skill testing | none (claims `scenario-tested`) | baseline without the skill, pressure scenarios, repetitions; evals in an external repo | CI schema checks | "earn its place" against a plain-model baseline; contract Stop hook | Deterministic routing scenarios in CI, plus a recorded baseline delta |
| Catalog | 2,933 entries (2,905 templated) | 15 skills | 328 skills, 72 agents, 99 commands | ~62 skills, Core-10 default | Specialized-first; scaffolds demoted and labeled |
| Dependencies | none | Node (visual companion), bash | Node, npm, sql.js | Bun, Chromium download, 112 MB model | Stay at zero for the core; the site's npm dependencies live only in `site/` |

### Ideas adopted (ranked), and where they land

1. **Ruling entries and the reviewer-independence rules** (superpowers `executing-plans`, `subagent-driven-development`). Land in the ledger as a `ruling` kind, and in the `quality/independent-review` and `workflow/execute-with-subagents` skills.
2. **Hook profiles, disable list, and per-class failure policy** (ECC `scripts/lib/hook-flags.js`, `run-with-flags.js`). Land as `AEGIS_HOOK_PROFILE`, `AEGIS_DISABLED_HOOKS`, and D4.
3. **Freshness-bound evidence** (gstack `bin/gstack-review-log`, `gstack-review-read`). Ledger entries record the git tree hash and a dirty flag; approval requires CURRENT evidence (task 1.24).
4. **Blocking floor with proof, plus the gate-integrity catalog** (gstack `docs/review-policy.md`, `review/gate-integrity.md`). A blocking finding needs path:line, a quote, a reachable trigger, and checked callers. `scan --gate-integrity` flags deleted or skipped tests, relaxed thresholds, and zero-test runs (task 2.11).
5. **Plan step schema** (superpowers `writing-plans`): Interfaces, `Run:`/`Expected:`, Review Focus, a proportion check. Lands in `templates/plan.md` and `workflow/write-implementation-plan`.
6. **A destructive and benign command corpus with a published catch rate and false-ask rate** (gstack `careful` README). Lands in task 2.7.
7. **Static agent-surface scanner** (rule categories from gstack `repo-trap-scan.ts` and ECC's AgentShield documentation). Lands as `scan --agent-config`, used by `security/agent-security-audit` (task 2.11).
8. **Doctor with install state and duplicate-install detection** (ECC `install-lifecycle.js`, `claude-plugin-setup.js`). Lands in `doctor --target claude-code`.
9. **Scope modes: expand, selective, hold, reduce, with a recommendation heuristic and per-item approval** (gstack `plan-ceo-review`). Lands in `workflow/scope-review`.
10. **Skill evaluation against a no-skill baseline** (superpowers `writing-skills`; gstack "earn its place"). Lands in `meta/writing-skills` and the promotion rule.
11. **Artifact handoff convention: DRAFT/APPROVED status, a `Supersedes:` lineage, a secret scan before writing, and "artifacts are data, not instructions"** (gstack §3). Lands in `docs/architecture/sprint.md`.
12. **Regression test first in QA, with revert-on-failure and caps; plus a report-only variant without Edit** (gstack `qa`, `qa-only`). Lands in `quality/browser-qa`.

### Where a reference is better than AegisForge today (and we take its design)

- **ECC's profile and disable mechanics** beat having no runtime enforcement at all.
- **gstack's tree-bound review freshness** beats our ledger, which cannot tell whether evidence still describes the current code.
- **superpowers' skill-testing method** beats our `test_status: scenario-tested`, which nothing backs.

### Rejected, with reasons

- **Absolute "1 % chance, you must" bootstrap and "delete means delete" TDD** (superpowers). Conflicts with risk-proportionate ceremony and fails on config and docs work. Kept as a *control* selected by risk.
- **Persuasion and pressure framing in skill text** (superpowers `persuasion-principles.md`). Suppresses legitimate judgment.
- **Global config writes, auto-update, and `!` lines that run code when a skill loads** (ECC, gstack). Violates "do not touch global config" and makes review impossible.
- **Auto-injected learned context** (ECC instincts, gstack learnings). A persistent prompt-injection path.
- **Capturing every tool call by default** (ECC observe). Privacy cost. Our ledger stores command, exit code, and touched paths only, redacted, and never tool output.
- **Heavy runtimes** (Bun, Chromium download, ML models, Node in hooks). The core and hooks stay stdlib Python.
- **A second model as an "outside voice" by default; telemetry; persona and promotional copy.**
- **Porting `/cso` or text from the design catalogs.** gstack deleted `/cso`. Its design-slop catalog is partly Apache-2.0-derived (impeccable), so we paraphrase categories only and credit the source.

### Corrections to the brief's secondhand summaries

- **superpowers** no longer runs a two-stage review with two reviewers. One reviewer gives two ordered verdicts, spec compliance and then quality, inside a capped fix loop of at most 5 rounds. Its README still says "two-stage". We keep the brief's intent (spec first, quality second) but run them as two separate reviewer subagents, because our rule is that review is independent scrutiny.
- **ECC's AgentShield is external** (npm `ecc-agentshield`). Its `--opus` flag uploads config and its `--fix` flag edits automatically. We build our own scanner (`aegisforge scan --agent-config`) from its documented rule categories, not from its code.
- **gstack's `/cso` (OWASP + STRIDE) was removed in v1.104.** By gstack's own measurement it found fewer real advisories than a plain "audit for security problems" prompt (Opus 8/51 with the skill vs 12/51 without). `security/agent-security-audit` is therefore written from the public OWASP and STRIDE frameworks, and it stays `experimental` until it beats a no-skill baseline.
- **gstack's `freeze` is not a security boundary.** It restricts Edit, Write, and NotebookEdit only; Bash is unrestricted. Our `freeze` documents the same limit rather than implying more.
- **ECC's continuous learning is not human-gated end to end.** An optional Haiku observer writes instinct files, and SessionStart injects them automatically. Because observations include tool output, that is a persistent prompt-injection path. We adopt only the shape: confidence, evidence, scope, and pruning, with human promotion.

## Platform facts confirmed in Phase 0

### Claude Code

Version 2.1.337 is installed in this container. Sources: code.claude.com/docs/en/plugins, /plugins/manifest-reference, /plugins/marketplace-reference, /plugins/cli-reference, /hooks, /skills, /headless, /settings, /changelog.

- **Layout.** `.claude-plugin/plugin.json` (only `name` is required), `skills/<n>/SKILL.md`, `commands/*.md`, `agents/*.md`, `hooks/hooks.json`. Paths resolve via `${CLAUDE_PLUGIN_ROOT}`. Do not also declare `hooks/hooks.json` in the manifest. The docs say a manifest `hooks` key merges with the default file, and ECC's `PLUGIN_SCHEMA_NOTES.md` reports that declaring the default path causes a duplicate-load error. `claude plugin validate --strict` settles this in task 2.6.
- **No rules or permissions in plugins.** A plugin cannot ship settings or permissions, and a root `CLAUDE.md` in a plugin is not loaded. The bootstrap must therefore arrive as a skill plus SessionStart `additionalContext`, which is capped at 10,000 characters.
- **Hook contract.**
  - PreToolUse: `hookSpecificOutput.permissionDecision` = `allow | deny | ask | defer`, with a reason.
  - Stop and PostToolUse: `decision: "block"` with `reason`.
  - Exit code 2 blocks. Any other non-zero exit is a non-blocking error.
- **Hooks fail open by default.** Crashes and timeouts let the action proceed. `"onFailure": "block"` makes a handler fail closed (v2.1.295+).
- **Hook stdin fields.** `tool_name`, `tool_input`, `tool_response`, `session_id`, `cwd`, `stop_hook_active`, `last_assistant_message`, `source`.
- **Install and uninstall.**
  - Load without installing: `claude --plugin-dir <dir>`.
  - Lifecycle: `claude plugin validate <dir> --strict`, `claude plugin marketplace add ./m`, `claude plugin install <p>@<m> --scope user`, `claude plugin uninstall <p> --scope user`, `claude plugin marketplace remove <m>`.
  - Uninstall leaves cache directories behind until the isolated `CLAUDE_CONFIG_DIR` itself is deleted.
- **Headless runs.** `claude -p … --plugin-dir … --output-format stream-json --verbose --permission-mode dontAsk`. Denials appear as `permission_denials`. Do **not** pass `--bare` (it skips plugin hooks). There is no documented model-free hook test mode, so we test the hook script directly with documented stdin JSON.
- **Unverified:** whether `~/.claude.json` moves with `CLAUDE_CONFIG_DIR`; the full permission-rule grammar.

### Vercel

Sources:
- vercel.com/docs/functions/runtimes/python, …/python/python-version, …/python/api-directory
- vercel.com/docs/project-configuration/vercel-json
- vercel.com/docs/cli/deploy, /cli/promote, /cli/rollback
- vercel.com/docs/deployments/promote-preview-to-production

Facts:
- **Python versions: 3.12 (default), 3.13, 3.14.** 3.11 is not available on Vercel. The function pins 3.13; the core keeps 3.11+ for local use and CI.
- **Function shape.** A file-based function in `api/*.py` must expose `handler` (a `BaseHTTPRequestHandler` subclass), `app`, or `application`. The stdlib `handler` form needs **no dependencies**.
- **Bundle limits.** Python bundles may be up to 500 MB (Node 250 MB), and `excludeFiles` trims them. We will ship well under 1 MB.
- **Headers.** `vercel.json` `headers: [{source, headers: [{key, value}]}]`.
- **Deploy commands.**
  - Preview: `vercel deploy`.
  - Production: `vercel deploy --prod`, or `vercel promote <url>`.
  - Rollback: `vercel rollback [url]`. On **Hobby, rollback only reaches the immediately previous production deployment.**
- **Deployment protection.** Preview deployments may sit behind it. `vercel curl` handles that; a plain `curl -I` may return an auth page instead of our headers.
- **Unverified:**
  - Whether `api/*.py` builds alongside the Astro framework preset in one project.
  - Whether files outside the Root Directory can be imported.

  The design below avoids depending on the second: the engine is vendored into `site/api/`. The first is checked by a spike (task 3.1), with a fallback.
- **Not installed:** the Vercel CLI is absent in this container. The owner cannot run `vercel login` here because this is a cloud session (see Q2).

## Target architecture: the AegisForge Sprint

```text
          Assess ──▶ Frame ──▶ Plan ──▶ Build ──▶ Review ──▶ Verify ──▶ Ship ──▶ Reflect
artifact  assessment  design    plan     ledger    findings   verifier   approval  lessons
          .json       doc       .md      entries   +rulings   entry      event     proposals
state     planned ─────────────────────▶ authorized ▶ executed ──────▶ verified ▶ approved ▶ released
                                          (high+:                                 (critical:
                                           actor required)                         human approval)
lightweight:      Assess ─────────────────▶ Build ─────────────────▶ Verify (targeted) ▶ Ship
standard:         Assess ──────▶ Plan ────▶ Build ──▶ Review ──────▶ Verify ──────────▶ Ship ──▶ Reflect
high-assurance:   every stage; Plan, independent Verify and authorization cannot be skipped
```

Each stage reads the previous stage's artifact and appends to the evidence ledger. Task 2.1 writes the final diagram to `docs/architecture/sprint.md`; the Method page renders that file.

## Decisions

The recommendation is in bold. The owner can override any of them at the gate.

| ID | Decision | Options | Recommendation and reason |
|---|---|---|---|
| D1 | Catalog tiering | **A** keep all, compute a `tier` (specialized or scaffold), demote scaffolds in discovery; B move scaffolds to an optional extras area; C prune duplicates | **A.** Reversible, keeps every ID stable for existing users, and lets the site show the honest ratio. B moves about 24 MB of files for no behavioral gain. C deletes content the owner wrote. The tier comes from `quality.maturity: scaffold` plus the template hash, not from a hand-maintained list. |
| D2 | Site framework | **Astro static**; Eleventy; a stdlib-Python static generator | **Astro 5.x static, TypeScript strict, MDX content collections, vanilla-TS islands.** This is the brief's default. A Python generator would keep the project npm-free but loses typed content collections and costs more hand-built tooling than it saves. |
| D3 | Live assessor | **Vercel Python function with vendored engine**; Pyodide in the browser (multi-MB download); TypeScript port; precomputed only | **Python function** (`site/api/assess.py`, stdlib `handler`). A build step copies `aegisforge/policy.py` and its v2 helper modules into `site/api/_engine/` with a SHA-256 manifest. CI checks byte equality and checks output parity with the CLI on the golden corpus. Precomputed examples are the no-JS and failure fallback. The port is rejected because it drifts; Pyodide is rejected because it breaks the 60 KB budget. |
| D4 | Hook failure policy per profile | see table below | **Fail closed only in `strict`.** Details below the table. |
| D5 | Policy engine v2 architecture | regex patch; **staged deterministic pipeline**; ML classifier | **Staged pipeline:** normalize (NFKC, confusables, zero-width, case) with a span map → clause segmentation → signal lexicon with inflections and command patterns → word-sense rules → negation scope → max-level aggregation with combination rules. ML is rejected: it is non-deterministic, needs dependencies, and cannot explain spans. |
| D6 | Negation semantics (P7) | low and silent; **low with ambiguity**; medium | **`risk_level: low`, `workflow: lightweight`, `ambiguity: true`**, plus a `negated` signal and the reason "negated destructive verb: confirm intent". Negation never removes a non-negated signal. `requires_confirmation` keeps its current formula. The Claude Code hook asks on this case only in `strict`. |
| D7 | Held-out protocol | one held-out set; **two waves** | **Two waves.** Wave 1 (≥ 60 scenarios) is written by a subagent that is denied the `aegisforge/` sources and given only the labeling rubric. It is frozen by SHA-256 and run once, and its numbers are published as is. If it misses the bar, fixes are made against the dev set, and a **fresh** subagent writes wave 2 for the final number. Both waves are reported. |
| D8 | Registry freshness | mtime; **content digest** | **Content digest:** SHA-256 over the sorted `(path, sha256(file))` pairs of every `SKILL.md`, stored in `registry/manifest.json`. This is deterministic on any checkout. Measured on a 7.7 MB catalog in Phase 1. |
| D9 | Quality v2 dimensions | tweak weights; **replace dimensions** | **Replace.** New dimensions: specialization (not a scaffold, unique body hash), scenario evidence (positive and negative routing scenarios exist and pass), verification specificity (commands or observable criteria), risk honesty (declared risk ≥ `assess` on the skill's own name and summary), procedure depth, valid references, and a size bound. Target: scaffolds ≤ 40; specialized and scenario-tested ≥ 80. |
| D10 | Re-tiering rule | substring regex (false positives such as `bassline` → `ssl`); **policy engine on metadata plus a whole-segment lexicon** | **Use `assess` itself** on name, summary and keywords, plus whole-segment matching of ID tokens. Writes a dry-run report (`reports/retier/`), then applies through one scripted commit that only touches the `risk:` lines. |
| D11 | Plugin naming and layout | — | Plugin `name: "aegis"`, which gives `/aegis:assess`. The 8 sprint entry points are `commands/*.md`, user-invoked and thin, and load skills. Methodology skills are `skills/<slug>/` with distinct names so no command and skill collide. Only specialized skills are exported (not 2,933). |
| D12 | Session state for the Stop check | assess every tool call only; **add UserPromptSubmit** | **Add a UserPromptSubmit hook.** It assesses the user's prompt once and stores the result in `.aegis/session/<id>.json`. Stop uses this to know whether the workflow is standard or higher. This hook is not in the brief's list, but the Stop requirement needs it. |
| D13 | Ledger integrity | signatures; **SHA-256 hash chain** | **Hash chain** (`prev_hash` and `hash` per entry; `evidence verify`, `evidence seal`). Stated limit: it is tamper-*evident*, not tamper-proof. Anyone with write access can recompute the chain, so the head hash is anchored in the approval event. |
| D14 | Deploy path from a cloud container | Vercel CLI with `vercel login`; **the Vercel connector already attached to this session**; a token via the secure credential form; Git integration | **Owner decides (Q2).** Recommendation: the attached Vercel connector, which needs no token in chat or on disk. Then recommend Git integration for previews on every push (task 4.7). |
| D15 | Where skill scenarios live | inside the skill folder; **`evaluation/skills/<skill-id>.json`** | **The evaluation folder.** superpowers learned that test scenarios shipped inside installed skills leak into agent context. Positive scenario: a query whose route top-3 must include the skill. Negative: a lookalike query whose top-3 must exclude it. Both are deterministic and run in CI. |
| D16 | "Core" for the ≥ 90 % coverage gate | everything; **library modules** | **`aegisforge/` minus `cli.py` and `__main__.py`**, measured with line and branch coverage together. The CLI gets its own floor of ≥ 75 %, covered through `main(argv)` tests. |

### D4: hook failure policy by profile

| Profile | critical | high | medium + ambiguous negation | engine raises an exception | interpreter missing |
|---|---|---|---|---|---|
| `minimal` | deny | allow + warning | allow | allow + warning (`systemMessage`) | proceeds (Claude Code default) |
| `standard` (default) | deny | ask | allow | ask, with the error in the reason | proceeds; `doctor` flags it |
| `strict` | deny | ask | ask | deny | blocked (`onFailure: "block"`) |

- The hook script wraps everything in a catch-all and always exits 0 with JSON, so profile semantics hold even on internal errors.
- `onFailure: "block"` is written only into the strict export. It needs Claude Code 2.1.295 or later, which `doctor` checks.
- `AEGIS_DISABLED_HOOKS` takes stable IDs: `session-start`, `prompt`, `pre-tool`, `freeze`, `careful`, `post-tool`, `stop`.

## Acceptance criteria

| ID | Criterion | Verification | Status |
|---|---|---|---|
| AC-1 | Baseline and final numbers for tests, evaluation, coverage, and quality are in `reports/` | `reports/baseline/README.md` (done), then `reports/final/README.md` | baseline done |
| AC-2 | Held-out policy: 0 under-classified high or critical; ≥ 90 % exact-level agreement overall; confusion matrix in `docs/evaluation/` | `aegisforge evaluate evaluation/policy/heldout-*.json --json` | unverified |
| AC-3 | Routing: ≥ 40 queries with expected top-3; calibrated threshold; recall@3 and no-match precision published | `aegisforge evaluate --routing evaluation/routing/*.json` | unverified |
| AC-4 | The 8 probes classify as the brief specifies | `tests/test_policy_probes.py` | unverified |
| AC-5 | The adapter passes the clean-session test and uninstalls with zero residue | `tests/adapter/clean_session.py` with a transcript in `reports/adapter/` | unverified |
| AC-6 | Every `stable` skill scores ≥ 80 and has at least one positive and one negative scenario | `aegisforge quality . --gate` in CI | unverified |
| AC-7 | CI is active, or the owner has the exact file and steps | `.github/workflows/ci.yml` and a green run, or a handoff note | unverified |
| AC-8 | Site slop audit B+ or better on every dimension; budgets measured; headers verified on the preview | `reports/site/` | unverified |
| AC-9 | Production deployed only after an explicit owner "yes"; smoke test passed; rollback documented | evidence ledger entry | unverified |
| AC-10 | `THIRD_PARTY_NOTICES.md` exists; the Method page credits all three projects with links | file plus a link check | unverified |

## Tasks

Conventions for every task:
- Work lands on the branch chosen in Q1.
- One task is one or more conventional commits.
- "Verify" is the command whose output goes into the evidence ledger.
- "Rollback" is `git revert <commits>` unless stated otherwise.
- **TDD:** failing tests are committed and seen failing before the implementation commit.
- Risk tags: L (low), M (medium), H (high), C (critical).

### Phase 1: Harden the core (high-assurance)

| # | Task | Files | Verify | Risk |
|---|---|---|---|---|
| 1.1 | Content-digest registry freshness (TDD: a stale mtime must not fail; a changed content must) | `aegisforge/skilllib/registry.py`, `registry/manifest.json`, `tests/test_skilllib.py` | `touch -d 2001-01-01 registry/*.json && make check` green; editing one SKILL.md then `doctor` fails | M |
| 1.2 | Evaluation format v2: `split`, `tags`, confusion matrix, per-category recall; migrate the 9 scenarios | `aegisforge/evaluation.py`, `evaluation/policy/dev.json`, `schemas/evaluation-scenario.schema.json` | `aegisforge evaluate evaluation/policy/dev.json --json` reports a matrix | L |
| 1.3 | Dev corpus of ≥ 90 labeled scenarios: the 8 probes, inflections, commands, injection/exfiltration, money/identity/credentials, negation, word-sense lookalikes, obfuscation, risk hidden in the final clause | `evaluation/policy/dev.json` | **Red:** record the failing count against the current engine | L |
| 1.4 | Held-out wave 1 (≥ 60) by a separate subagent without engine access; freeze by SHA-256 | `evaluation/policy/heldout-1.json`, `docs/evaluation/heldout-protocol.md` | `sha256sum` recorded; file not executed until 1.12 | L |
| 1.5 | Normalizer with span map (NFKC, confusables, zero-width, whitespace, casefold); unit and randomized tests | `aegisforge/policy_text.py`, `tests/test_policy_text.py` | `python -m unittest tests.test_policy_text` | M |
| 1.6 | Clause segmentation and negation scope ("don't forget to X" stays affirmative; "without" scopes to the next gerund) | `aegisforge/policy_text.py`, tests | targeted tests red → green | M |
| 1.7 | Signal lexicon v2 with inflections, command-level patterns, injection and exfiltration, payments/identity/credentials | `aegisforge/policy_signals.py`, tests | dev-corpus category recall ≥ 0.95 for high and critical | H |
| 1.8 | Word-sense rules: `post`, `live`, `release notes`, `drop`, `key`, `token`, `migrate`, `delete` on code vs data, `production-ready`; ambiguity escalates | `aegisforge/policy_signals.py`, tests | lookalike scenarios pass; never lowers a co-occurring signal | H |
| 1.9 | Aggregation, `signals[]` (id, category, span, text, level, negated), schema version, `assess --explain`; one shared control list | `aegisforge/policy.py`, `governance.py`, `schemas/task-assessment.schema.json`, `cli.py` | old JSON keys unchanged (contract test); `assess --explain "rm -rf /"` shows spans | H |
| 1.10 | Property tests (stdlib `random`, fixed seeds): appending danger never lowers the level; case, whitespace, zero-width and confusable invariance; determinism | `tests/test_policy_properties.py` | 2,000 generated cases per invariant pass | M |
| 1.11 | Re-run `evaluation/scenarios.json` compatibility plus the 8 probes | `tests/test_policy_probes.py` | 8/8; the old 9 still pass or an explained relabel is recorded in the decision log | M |
| 1.12 | **Measure held-out wave 1 once.** Publish the confusion matrix; on a shortfall, fix on dev and run wave 2 | `docs/evaluation/policy-v2.md` | numbers copied from the command output, not typed | H |
| 1.13 | Routing evaluation set: ≥ 40 queries with expected top-3, plus ≥ 10 that should not match (written before BM25; red) | `evaluation/routing/dev.json` | `aegisforge evaluate --routing` red | L |
| 1.14 | BM25 with field weights and a small synonym table (`aws`, `k8s`, `db`…); tier-aware results, scaffolds excluded unless nothing else matches; `--include-scaffolds` | `aegisforge/skilllib/router.py`, tests | recall@3 and MRR improved vs baseline, measured | M |
| 1.15 | Calibrated "no confident match" threshold | `router.py`, `docs/evaluation/routing.md` | threshold chosen from the dev curve and reported | M |
| 1.16 | `route` calls `assess`; `effective_risk = max(task, skill)`; `risk_mismatch` warning | `router.py`, `cli.py`, tests | production migration route shows a mismatch warning | M |
| 1.17 | Validator rule: sensitive categories cannot declare `low`+`never` | `aegisforge/skilllib/registry.py`, tests | rule fires on a fixture; `validate` lists offenders | M |
| 1.18 | Re-tiering script: dry-run report, review, then apply | `tools/retier_catalog.py`, `reports/retier/`, `skills/**/SKILL.md` (risk lines only) | `git diff --stat` shows only `risk:` lines; `validate` reports 0 rule violations | H (bulk) |
| 1.19 | `tier` field in the registry; `coverage` reports tiers; remove the 5,000 cap on duplicates (report the total) | `registry.py`, `intelligence.py` | `coverage --json` shows tiers | L |
| 1.20 | Quality v2 plus a `--gate` mode (stable ≥ 80 with positive and negative scenarios); add scenarios for the 6 stable skills or demote them (Q7) | `aegisforge/quality.py`, `evaluation/skills/*.json` | `quality --gate` exit 0; scaffolds ≤ 40 | M |
| 1.21 | Approval-event schema plus validation | `schemas/approval-event.schema.json`, `aegisforge/governance.py` | schema tests | M |
| 1.22 | `aegisforge scan`: AWS keys, GitHub tokens, private keys, JWTs, Slack/Stripe/Google keys, high-entropy strings; redacted output; runs on files, ledgers, and `git diff`. Test fixtures are built at runtime, never committed as literal keys. | `aegisforge/scan.py`, tests | true-positive and false-positive fixture tests; `scan --diff` on the repo is clean | H |
| 1.23 | `scan --pins`: action SHAs, lockfiles, pip pins | `aegisforge/scan.py` | flags `actions/checkout@v4` in the template | M |
| 1.24 | Hash-chained ledger, `evidence verify` and `evidence seal`; entries record the git tree hash and a dirty flag, so evidence is CURRENT, STALE, or UNVERIFIED; approval requires CURRENT; old ledgers still load (with a warning) | `aegisforge/evidence.py`, `governance.py`, tests | an edit or reorder is detected; evidence goes STALE after a code change; the example ledger round-trips | M |
| 1.25 | Exhaustive governance tests: 6×6 transitions plus actor and evidence preconditions | `tests/test_governance.py` | all illegal transitions are rejected | L |
| 1.26 | `pyproject`: URLs, 0.4.0, `dev` extra, single-source version, ruff config; zero ruff and `mypy --strict` errors | `pyproject.toml`, `aegisforge/__init__.py` | `ruff check` and `mypy --strict aegisforge` both exit 0 | L |
| 1.27 | Coverage ≥ 90 % on the core (D16); CLI ≥ 75 % | tests | `coverage report --fail-under=90` | L |
| 1.28 | CI: `.github/workflows/ci.yml` (3.11–3.13; ruff; mypy; coverage gate; freshness; wheel build plus clean-venv install; scan; pins); SHA-pinned actions; `dependabot.yml` | `.github/` | a green run on GitHub, or a handoff if the push needs workflow permission (Q4) | M |
| 1.29 | Remove the unreachable `skilllib/cli.py` (Q6) | — | `grep` shows no importer; tests pass | L |
| 1.30 | Rewrite the README to match measured reality; start `docs/claims.md` | `README.md`, `docs/claims.md` | every number traced to a command in the claims ledger | L |
| 1.31 | **Gate:** `make check`; probes; held-out numbers; spec reviewer, then quality reviewer (separate subagents); phase report | `reports/phase-1.md` | reviewer sign-off recorded in the ledger | — |

### Phase 2: Methodology layer and Claude Code adapter (high-assurance)

| # | Task | Files | Verify | Risk |
|---|---|---|---|---|
| 2.1 | Sprint diagram and stage-to-artifact contract | `docs/architecture/sprint.md` | rendered and reviewed | L |
| 2.2 | `THIRD_PARTY_NOTICES.md` (written before any ported structure lands) | root | copyright lines match the LICENSE files byte for byte | L |
| 2.3 | Root `CLAUDE.md` that imports `@AGENTS.md` | root | `claude -p` in the repo shows AGENTS rules loaded (if a model is available) | L |
| 2.4 | Skills, one task each, all < 150 lines with references loaded on demand: `_core/using-aegisforge`, `workflow/frame-the-problem`, `scope-review`, `write-implementation-plan`, `architecture-review`, `execute-with-subagents`, `retro-and-lessons`; strengthen `test-driven-development` and `systematic-debugging`; `quality/independent-review`, `browser-qa` (+ report-only variant); `security/agent-security-audit`; `operations/ship-and-release`, `canary-and-rollback`; `design/design-system-and-slop-audit`; `meta/writing-skills` | `skills/**`, `evaluation/skills/*.json` | per skill: `validate`, `quality --skill <id>` ≥ 80, scenarios pass. `stable` only if every gate passes. | M |
| 2.5 | Writing-skills protocol applied where a model is available: baseline without the skill, with the skill, and the delta recorded | `reports/skills/` | labeled **unverified** if model runs are unavailable | M |
| 2.6 | `export --target claude-code` (alias of `--agent`): manifest, specialized skills, 8 commands, `hooks/hooks.json`, vendored engine with digest | `aegisforge/export/claude_code.py` | `claude plugin validate dist/claude-code --strict` exit 0 | H |
| 2.7 | Hook runner: profiles, disabled list, `freeze` (Edit/Write only; documented as not a boundary for Bash), `careful`; catch-all wrapper | `aegisforge/hooks/runner.py`, `evaluation/commands/*.json` | model-free matrix test: profile × level × error → expected JSON. **Command corpus** (≥ 150 destructive, ≥ 100 everyday benign): publish the catch rate and false-ask rate per profile | H |
| 2.8 | PostToolUse ledger append (hash-chained, redacted through `scan`, no tool output stored) | `runner.py` | a secret in a command is stored redacted | H |
| 2.9 | UserPromptSubmit assessment plus the Stop done-claim check (honors `stop_hook_active`) | `runner.py` | fixture transcripts: blocks only when there is no verification entry | M |
| 2.10 | `doctor --target claude-code`: installs, duplicates, scopes, python version, CLI version, engine digest, clean-uninstall steps | `aegisforge/doctor.py` | runs against the isolated config before and after install | M |
| 2.11 | `scan --agent-config` (static checks of `.claude/` settings, hooks, permissive allows, `.mcp.json`, auto-run editor tasks, devcontainer, git `hooksPath`/`sshCommand`/filters, unicode smuggling, symlink escapes) and `scan --gate-integrity` on diffs (deleted or skipped tests, relaxed thresholds, suppression pragmas, zero-test runs) | `aegisforge/scan.py`, tests | fixture repos: each rule fires once and stays quiet on its benign twin | H |
| 2.12 | Clean-session acceptance test: temp project plus a temp `CLAUDE_CONFIG_DIR`; validate, install, model-free hook checks (`rm -rf ~` denied, `ls` allowed), an optional model-in-loop run (Q5), uninstall, zero-residue check, real `~/.claude` listing unchanged | `tests/adapter/clean_session.py` | transcript saved to `reports/adapter/` | H |
| 2.13 | Label the other exports "generated, not acceptance-tested" | `aegisforge/export/*`, `adapters/*/README.md` | — | L |
| 2.14 | **Gate:** clean-session pass; quality gate; two-pass independent review | `reports/phase-2.md` | — | — |

### Phase 3: Website (standard + security review of the assessor)

| # | Task | Files | Verify | Risk |
|---|---|---|---|---|
| 3.1 | Platform spike: a minimal Astro static build plus `api/ping.py`, checked with `vercel build` locally if auth allows, otherwise as the first preview in Phase 4. Fallback: framework preset "Other" with `outputDirectory: dist`. | `site/` (throwaway branch) | build output contains both the static pages and the function | M |
| 3.2 | `site/DESIGN.md`: concept, tokens, grid, type, motion, voice, imagery, banned-pattern list. **No components before this exists.** | `site/DESIGN.md` | reviewed against brief §7–8 | L |
| 3.3 | Data pipeline: `tools/site_data.py` → `site/src/data/*.json` from registry, quality, coverage, evaluate, and routing; `tools/check_claims.py` fails the build on mismatch | `tools/`, `docs/claims.md` | tamper one number and see the build fail | M |
| 3.4 | Astro scaffold with pinned dependencies and a committed lockfile; CSS layers and custom properties; self-hosted OFL fonts (WOFF2 subsets, metric-matched fallbacks) | `site/` | `npm ci && npm run build`; `npm audit` | M |
| 3.5 | Shell plus Home at full quality → screenshots at 360/768/1280/1728 px in both themes → self-critique | `site/src/**` | `reports/site/round-0/` | L |
| 3.6 | Method, Assess (two tabs), Catalog (matrix plus search), Evidence, Docs, Trust and roadmap, 404 | `site/src/**` | keyboard walk-through; `axe` clean | M |
| 3.7 | `site/api/assess.py` with vendored engine: ≤ 2,000 chars, POST JSON only, same-origin, no input logging, no outbound calls; golden-corpus parity test vs the CLI | `site/api/`, `tests/test_site_parity.py` | parity 100 % on the corpus | H |
| 3.8 | Build-time OG images from real data | `site/` | images present; no runtime requests | L |
| 3.9 | `vercel.json`: strict CSP (no `unsafe-inline` for scripts), HSTS, `frame-ancestors 'none'`, Referrer-Policy, Permissions-Policy, nosniff; Astro configured not to inline scripts | `site/vercel.json`, `astro.config.mjs` | built HTML has no inline `<script>` (grep) | M |
| 3.10 | Slop audit with grades A to F and evidence, up to 3 rounds | `reports/site/slop-audit.md` | every dimension B+ or better | L |
| 3.11 | Technical gates: Lighthouse mobile (Home, Assess, Catalog), LCP, CLS, JS size, links, `axe` | `reports/site/` | measured numbers, not targets | L |
| 3.12 | Site CI job: build, typecheck, links, `axe`, parity | `.github/workflows/site.yml` | green run or handoff | M |

### Phase 4: Deploy (critical; two gates)

| # | Task | Verify | Rollback |
|---|---|---|---|
| 4.1 | Confirm the deploy identity read-only through the path chosen in Q2 (no token in chat or files) | identity check output, redacted | — |
| 4.2 | Link or create the project with Root Directory `site`; add `.vercel/` to `.gitignore` | project settings read back | delete the project (owner) |
| 4.3 | **Preview** deploy; run tests, `axe`, Lighthouse, `vercel curl -I` header checks, links, and assessor smoke **against the preview URL** | `reports/deploy/preview.md` plus a ledger entry | — |
| 4.4 | **GATE:** show the owner the preview URL, screenshots, and ledger entry, and ask "Promote to production?" | explicit "yes" from the owner | — |
| 4.5 | Promote or deploy to production; smoke-test the live URL | `reports/deploy/production.md` | `vercel rollback` (Hobby: previous deployment only) or `vercel promote <prev-url>` |
| 4.6 | Document rollback with the exact command and the deployment IDs | `docs/operations/site-rollback.md` | — |
| 4.7 | Recommend Git integration; give the owner the steps | text in the report | — |

### Phase 5: Reflect (lightweight)

| # | Task | Verify |
|---|---|---|
| 5.1 | `CHANGELOG.md` (0.4.0), `ROADMAP.md`, `README.md` | claims check passes |
| 5.2 | `docs/plans/forge-0.4-retro.md`: what worked, what didn't, what remains unverified, next measurable step | — |
| 5.3 | `reports/final/README.md`: baseline vs final for the same commands | numbers from command output |

## Risk register

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | The policy overfits to the dev corpus | high | high | Two-wave held-out protocol (D7); wave numbers published as measured |
| R2 | v2 over-asks in hooks, so users disable them | medium | high | Benign-command corpus (≥ 50 everyday commands) with a published ask-rate; profiles; `careful` warns rather than blocks |
| R3 | Hooks fail open on crash or timeout (Claude Code default) | certain | high | Catch-all wrapper; `onFailure: "block"` in strict; `doctor` checks the version and interpreter |
| R4 | Pushing `.github/workflows/` needs workflow permission | medium | medium | Hand over the file and steps (AC-7) |
| R5 | Resolving action commit SHAs is blocked by this session's GitHub proxy scope | medium | low | Try the public API; otherwise the owner supplies the SHAs or approves Dependabot pinning |
| R6 | Vercel auth: the owner cannot run `vercel login` inside a cloud container | certain | high | Q2 options; no token ever in chat |
| R7 | `api/*.py` plus the Astro preset in one project is unverified | medium | medium | Spike 3.1; fallback preset "Other" |
| R8 | Strict CSP vs inlined Astro scripts or styles | medium | medium | Configure no inlining; grep the built HTML; hashes as a fallback |
| R9 | Preview deployment protection hides headers from `curl -I` | high | low | `vercel curl`, or a protection bypass the owner sets |
| R10 | The bulk re-tiering commit is hard to review | medium | medium | Dry-run report grouped by rule; the diff touches only `risk:` lines; one revertable commit |
| R11 | No model credentials for the model-in-loop clean-session step | medium | medium | Model-free hook tests are the gate; the model step is labeled unverified, with a script for the owner |
| R12 | Accidental copying from reference repos | low | high | Rewrite-only rule; the quality reviewer greps for long overlaps; the sub-licensed directories are never opened by implementers |
| R13 | Font acquisition or licensing | low | medium | OFL faces from the npm `@fontsource` packages; subset with `pyftsubset` (dev-only) |
| R14 | Site numbers drift from the repo | medium | high | The claims check fails the build (3.3) |
| R15 | Container reclaimed before work is pushed | medium | high | Push at every gate to the branch chosen in Q1 |
| R16 | The held-out writer sees engine code | low | high | The subagent prompt forbids `aegisforge/`; its tool log is reviewed before freezing |
| R17 | Scope and time: 15 skills, adapter, and site is large | high | medium | Priority order 1 > 2 > 3 from the brief; a skill that misses its gates stays `experimental` rather than being cut short |
| R18 | The brief's starting palette and type (bone off-white, display serif, ember accent, hairline rules, mono labels) sit close to two of the "three looks" that gstack's slop detector names as AI-default: cream + serif + terracotta, and hairlines + italic serif + tiny mono labels | high | high | `DESIGN.md` keeps the Logbook *concept* and makes the ledger structure the identity (stamped state transitions, tabular evidence). It moves the surface away from those looks: no cream ground, an ember that is not terracotta, no italic display, mono at reading size. The slop audit grades this explicitly |
| R19 | Methodology skills that do not beat a no-skill baseline (gstack's `/cso` precedent) | medium | medium | `stable` requires the deterministic gates; the behavioral delta is recorded where a model is available, and skills without one say so |

## Questions only the owner can answer

1. **Branch.** The brief says `forge/v0.4`. This cloud session is configured to develop on `claude/happy-fermat-ge8bac`, and pushing elsewhere needs your explicit permission. Which branch should Forge 0.4 use? May I push to it at each phase gate? Unpushed work is lost if the container is reclaimed.
2. **Vercel access.** This is a cloud session, so you cannot run `vercel login` in it. Options:
   - (a) the Vercel connector already attached to this session (recommended);
   - (b) a token you enter in the secure credential form, which I never see;
   - (c) you connect the GitHub repo to Vercel yourself, and previews come from pushes.
3. **Vercel project.** Which project name and team scope? Is a default `*.vercel.app` URL acceptable?
4. **Workflow permission.** If pushing `.github/workflows/` is rejected, are you willing to add the file yourself, or grant workflow permission?
5. **Model use in tests.** May the clean-session test run `claude -p` against your account for the model-in-loop step (a few short prompts)?
6. **Removals.** May I delete the unreachable `aegisforge/skilllib/cli.py`? Should the generic `skill` and `skill-md` console scripts stay as aliases or be deprecated?
7. **Stable skills.** The 6 `stable` skills claim `scenario-tested`, but no scenarios exist. If one cannot reach the new gate in Phase 1, may I demote it to `experimental`? I recommend yes.

## Decision log

| Decision | Alternatives | Reason | Owner | Date |
|---|---|---|---|---|
| Phase 0 ran outside plan mode | Stay in plan mode | Phase 0 itself must write `reports/baseline/` and this plan; no product code was written | agent | 2026-12-06 |
| Mission workflow is high-assurance; per-phase overrides recorded above | Follow the engine literally | The engine misreads Phases 2 and 3 (see the assessment table) | agent, pending owner approval | 2026-12-06 |
| D1–D16 accepted as recommended | see the Decisions table | owner: "yes for everything … your recommendations, do them" | owner | 2026-12-06 |
| Q1: stay on `claude/happy-fermat-ge8bac`; push at each phase gate | `forge/v0.4` | the session is configured for this branch; the owner approved pushing | owner | 2026-12-06 |
| Q2–Q3: deploy through the attached Vercel connector; project `aegisforge` on `*.vercel.app` | CLI login; secure credential form; Git integration | no token in chat or on disk | owner | 2026-12-06 |
| Q4: hand over the workflow file if the push is rejected | — | — | owner | 2026-12-06 |
| Q5: the clean-session test may call the model | model-free only | — | owner | 2026-12-06 |
| Q6: delete `skilllib/cli.py`; keep the `skill`/`skill-md` aliases, marked deprecated | remove the aliases now | removing aliases would break existing users; deprecate first | owner | 2026-12-06 |
| Q7: demote stable skills that fail the new gate | keep them stable on assertion | no skill stays `stable` on assertion | owner | 2026-12-06 |
