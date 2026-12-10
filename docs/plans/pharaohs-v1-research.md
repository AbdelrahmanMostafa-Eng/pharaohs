# Pharaohs v1: Phase 0 research notes

These are the first-hand findings behind [`pharaohs-v1.md`](pharaohs-v1.md), collected 2026-12-10 by four read-only subagents:
- one for the reference projects (§1);
- one for CLI harness docs and one for IDE harness docs (§3);
- one for specifications and Egyptology (§2, §4).

They cloned repositories shallowly into temp directories, ran nothing from them, and treated every page as data.

**One subagent per reference repo.** On 2026-12-06 (Forge 0.4 Phase 0), three subagents each read one reference repository first-hand; their briefs are summarized in `forge-0.4.md`. The 2026-12-10 re-read, which extracted the supported-harness lists, was done by **one** subagent covering all three repositories, at the commits listed in §1.

**Reachability.** This session's network blocks agentskills.io, modelcontextprotocol.io, rfc-editor.org and the museum sites (metmuseum.org, britishmuseum.org, ucl.ac.uk and others). Each specification was therefore read from its official GitHub repository at the commit listed. The Egyptology points in section 4 come from search-result summaries of museum and scholarly pages. **Nobody has opened those pages yet.** They count as *unverified* until Phase 4 opens each cited URL (owner question Q8).

## 1. Reference projects (read 2026-12-10)

| Project | Commit | License and copyright line (from LICENSE) | Sub-licensed material to avoid |
|---|---|---|---|
| obra/superpowers | `22f0b463e7a5` | MIT, "Copyright (c) 2025 Jesse Vincent" | `skills/writing-skills/references/anthropic-best-practices.md`: no license header (found in the earlier read) |
| affaan-m/ECC | `4adeee6732a1` | MIT, "Copyright (c) 2026 Affaan Mustafa" | `skills/osint-investigation/` (CC BY-SA 4.0); `skills/context-and-decisions/` (MIT, Matt Pocock); 8 supply-chain skills (Apache-2.0) |
| garrytan/gstack | `f87d5e6dca13` | MIT, "Copyright (c) 2026 Garry Tan" | design-audit material derived from *impeccable* (Apache-2.0, Paul Bakaus) and other sources listed in `NOTICE.md` and `licenses/` |

### Supported harnesses, as each project states them

**superpowers** (README "Installation", lines 9–25) lists 16 harnesses with no tiers:
- Claude Code, Codex App, Codex CLI, Cursor, Gemini CLI, OpenCode, Qwen Code
- GitHub Copilot CLI, Antigravity, Devin CLI, Factory Droid, Grok Build CLI
- Kimi Code, Pi, Hermes Agent, Muse

It stands out for writing down what each harness cannot do. Antigravity and Codex have no session-start event. Hermes has no post-compaction hook. OpenCode support relies on an "experimental" message-transform hook.

**ECC** (README lines 1332–1342) gives "capability statements, not marketing tiers":

| ECC's label | Harnesses |
|---|---|
| Stable primary | Claude Code |
| Supported native plugin | Codex (its native hooks need an explicit trust decision), Qoder (SessionStart only) |
| Beta | Cursor ("full Claude feature parity is not claimed"), OpenCode (subset), Copilot CLI (ECC's hooks not installed) |
| Experimental | Antigravity |
| Instruction-only | Copilot Chat |
| Minimal adapters | Gemini, Zed, Qwen, Hermes, OpenClaw, Kimi Code, Mistral Vibe, CodeBuddy, JoyCode |
| Adapters present but missing from the table | Grok Build, AdaL CLI, Pi, Kiro, Trae |

**gstack** (`docs/hosts.md` lines 35–47) defines "full" as *certified by a real workflow run*. "Experimental" means it installs and passes conformance; "instruction-only" means nothing is installed.

| gstack's label | Harnesses |
|---|---|
| Full | Claude Code (hooks block destructive commands), Codex CLI (enforced once its hooks are trusted, Codex 0.170+) |
| Experimental, with safety described as "advisory, not blocked" | OpenCode, Cursor, Factory Droid, Kiro, Copilot CLI, Antigravity CLI, Gemini CLI, OpenClaw, Hermes |
| Instruction-only | Slate, GBrain |
| Other mentions (`docs/hosts.md` lines 49 and 107–111) | dots, QM, Muse Code, Grok Build ("Claude-rendered, unverified"); Grok Bot and other chat-only tools by paste-in; Zed, Amp and Jules through a 2 KB rules digest; Capy and Vorflux as sandboxes |

**Union, which the brief sets as the floor: 33 harnesses plus 2 sandboxes.**
- Claude Code, Codex CLI and App, Cursor, OpenCode, Gemini CLI, Copilot CLI, Copilot Chat
- Antigravity, Factory Droid, Devin CLI, Grok Build, Grok Bot, Kimi Code, Qwen Code, Pi, Hermes, Muse
- OpenClaw, Kiro, Zed, Qoder, Mistral Vibe, CodeBuddy, JoyCode, AdaL CLI, Trae
- Slate, GBrain, dots, QM, Amp, Jules
- Capy and Vorflux (sandboxes, not harnesses)

### Patterns to avoid (seen in the references)

- **Global config writes.** gstack setup writes hooks into `~/.claude/settings.json` non-interactively. ECC installs into `~/.claude`, `~/.codex`, `~/.gemini`, `~/.grok`, and the Kiro, Trae and CodeBuddy scripts accept `~`.
- **Network calls by default.** superpowers loads a logo that reports its version, on by default. gstack runs an update check and second-model reviews by default, and can download Bun or Chromium. ECC's `.mcp.json` runs `npx -y …`.
- **Unauditable hooks.** ECC's hooks are inline `node -e` one-liners.
- **Instruction-following installs.** superpowers' OpenCode install says "Fetch and follow instructions from" a raw URL.
- **Privilege escalation in setup.** gstack's setup tries `sudo -n apt-get`.

## 2. Specifications

### Agent Skills (github.com/agentskills/agentskills @ `83021e2`, 2026-11-04; published at agentskills.io/specification; no version tag yet)

- **Layout.** `<name>/SKILL.md` is required. `scripts/`, `references/` and `assets/` are optional.
- **Frontmatter keys.** Only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools` are allowed. The reference validator rejects any other top-level key.
  - `name`: 1–64 characters of `[a-z0-9-]`, no leading, trailing or double hyphen, **must equal the parent directory name**.
  - `description`: 1–1024 characters.
  - `compatibility`: at most 500 characters.
  - `metadata`: a map of string to string.
  - `allowed-tools`: marked experimental.
- **Size guidance.** The body should stay under 5,000 tokens and the file under 500 lines. File references go one level deep.
- **Validator.** `skills-ref validate <dir>`. Its README says it is "for demonstration purposes only".
- **Consequence for this repository.** No current SKILL.md conforms:
  - `name` holds a display title ("Test-Driven Development").
  - There are about 20 other top-level keys (`id`, `slug`, `domains`, `risk`, …).

### Model Context Protocol (github.com/modelcontextprotocol/modelcontextprotocol @ `8ac6f19`, 2026-12-08)

- **Versions.** The latest is **`2026-07-28`**; the previous one is `2025-11-25`.
- **2026-07-28 is stateless.**
  - There is no `initialize`. Each request carries `params._meta` with `io.modelcontextprotocol/protocolVersion` and `…/clientCapabilities`.
  - `server/discover` is mandatory.
  - Every result carries a `resultType`.
  - List and discover results carry `ttlMs` and `cacheScope`.
  - `ping` and `logging/setLevel` were removed.
  - An unsupported version is rejected with error `-32022`.
- **Clients that use `2025-11-25`** still perform `initialize` and then `notifications/initialized`. A server may support both versions ("dual-era").
- **stdio transport.** Newline-delimited JSON-RPC 2.0 with no embedded newlines. stdout carries only protocol messages; logs go to stderr. The server exits on EOF.
- **Tools.**
  - `tools/list` returns tools in a deterministic order, each with `inputSchema` (JSON Schema 2020-12) and optional `outputSchema` and `annotations`.
  - Annotations are hints: `readOnlyHint` defaults to false, `destructiveHint` to true, `idempotentHint` to false, `openWorldHint` to true.
  - `tools/call` returns `content[]`, optional `structuredContent`, and `isError`.
  - Unknown tool → `-32602`. Execution errors are returned in the result with `isError: true`.

### RFC 8785, JSON Canonicalization Scheme (rules confirmed in github.com/cyberphone/json-canonicalization @ `32a4819`)

- **Output format.**
  - No whitespace.
  - Object keys are sorted recursively by UTF-16 code units; arrays keep their order.
  - Strings are escaped as ES `JSON.stringify` escapes them: short escapes for `\\ \" \b \f \n \r \t`, and `\u00xx` in lowercase hex for the other control characters. Everything else, `/` included, is written literally.
  - Numbers use ES6 Number-to-String: `1e+30`, `4.5`, `0.002`, and `-0` becomes `0`.
  - The data model is I-JSON (RFC 7493). Output is UTF-8.
- **Test vectors** are in `testdata/{input,output,outhex}`. A 100-million-line number file can be generated deterministically and checked against published SHA-256 sums.
- **Unverified.** The RFC's status line (Informational, June 2020, from memory), because rfc-editor.org is blocked.

### Vercel Python runtime (vercel.com/docs, through the Vercel docs tool)

- **Python versions:** 3.12 (default), 3.13 and 3.14.
- **Function shape:** each `api/*.py` file is one function. It must expose `handler` (a `BaseHTTPRequestHandler` subclass), `app` or `application`.
- **Limits:**
  - Bundle: 500 MB uncompressed.
  - Hobby duration under Fluid compute: default 300 s, maximum 300 s.
- **Root Directory:** the build step can see files outside the Root Directory by default.
- **Unverified:**
  - Whether `api/*.py` coexists with the Astro static output in one project. A spike in Phase 4 settles it.
  - Whether a function can import, at runtime, modules that sit outside the Root Directory. The plan vendors the engine, so it does not depend on the answer.

## 3. Harness capabilities (from official docs, 2026-12-10)

**How these were read.** Most vendor docs sites are blocked from this session: developers.openai.com, geminicli.com, opencode.ai, ampcode.com, cursor.com, docs.github.com, code.visualstudio.com, docs.windsurf.com, docs.devin.ai, docs.cline.bot, kiro.dev, jetbrains.com, zed.dev and docs.warp.dev. Facts therefore come from three kinds of source:

- **R (read).** The vendor's own docs or schema files in its GitHub repository, read directly:
  - google-gemini/gemini-cli, QwenLM/qwen-code, anomalyco/opencode, Aider-AI/aider, aaif-goose/goose
  - openai/codex (hook JSON schemas only)
  - github/docs and microsoft/vscode-docs (Copilot)
  - cline/cline, Kilo-Org/kilocode, RooCodeInc/Roo-Code-Docs, continuedev/continue, zed-industries/zed
  - code.claude.com, read live
- **S (snippet).** A search-engine summary of an official page that nobody opened. Weaker evidence; recheck before relying on it.
- **unverified.** No official source was found.

"Deny" in the table is the way a pre-tool hook blocks a command.

| Harness | Rules file | Skills dir | Pre-tool hook (deny) | MCP | Headless | Isolated config | Evidence |
|---|---|---|---|---|---|---|---|
| Claude Code | `CLAUDE.md` (reads `AGENTS.md` only if no CLAUDE.md) | `.claude/skills` | `PreToolUse`: exit 2 or `permissionDecision: deny`; plugin `hooks/hooks.json`; not under `--bare` | `.mcp.json`, `--mcp-config` | `claude -p` | `CLAUDE_CONFIG_DIR` | R |
| Codex CLI | `AGENTS.md` | `.agents/skills` | `PreToolUse` in `.codex/hooks.json` / `$CODEX_HOME/hooks.json`, `permissionDecision: deny` (schema R); the docs (S) say it catches only "simple" shell calls | `[mcp_servers]` in `config.toml` (S) | `codex exec` | `CODEX_HOME` (S) | R (schema) + S |
| Gemini CLI | `GEMINI.md` (`AGENTS.md` through `context.fileName`) | `.gemini/skills`, `.agents/skills` | `BeforeTool`: exit 2 or `{"decision":"deny"}` in `settings.json` `hooks` | `mcpServers` | `gemini -p` | `GEMINI_CLI_HOME` | R |
| Qwen Code | `QWEN.md`, `AGENTS.md` | `.qwen/skills`, `.agents/skills` | `PreToolUse`: Claude-style contract; project hooks need trust | `mcpServers` | `qwen -p` | `QWEN_HOME` | R |
| Goose | `AGENTS.md`, `.goosehints` | `.agents/skills`, `.goose/skills` | plugin `hooks/hooks.json` `PreToolUse`: exit 2 or `decision: block`; **fails open** unless `on_failure: "block"` | extensions in `config.yaml` | `goose run -t` | `GOOSE_PATH_ROOT` | R |
| Copilot (CLI, VS Code, cloud agent) | `.github/copilot-instructions.md`, `AGENTS.md`, `CLAUDE.md` | `.github/skills`, `.agents/skills`, `.claude/skills` | `.github/hooks/*.json`, `preToolUse`: `permissionDecision: deny`; a non-zero exit denies, but a timeout lets the call through | `.mcp.json`, `.github/mcp.json` | `copilot -p` | `COPILOT_HOME` | R |
| OpenCode (v2) | `AGENTS.md` (falls back to CLAUDE.md) | `.opencode/skills`, `.agents/skills`, `.claude/skills` | in-process TS plugin: `permission.hook("evaluate")` deny; static deny rules are final | `mcp` (local) | `opencode run` | V1 `OPENCODE_CONFIG_DIR`; V2 unverified | R |
| Kilo Code (built on OpenCode) | `AGENTS.md`, `kilo.jsonc` | `.kilo/skills`, `.agents/skills` | TS plugin `tool.execute.before` throws; permission rules allow / ask / deny | `mcp` in `kilo.json` | `kilo run --auto` | `KILO_CONFIG` | R |
| Cline | `.clinerules/`, `AGENTS.md` | `.cline/skills`, `.claude/skills` | executable `.clinerules/hooks/PreToolUse` returning `{"cancel":true}` (repo README); SDK `beforeTool` | `cline_mcp_settings.json` | `cline "<prompt>"` (yolo by default) | `--config`, `--data-dir` | R |
| Cursor | `.cursor/rules/`; the CLI also reads `AGENTS.md` | `.cursor/skills`, `.agents/skills` | `.cursor/hooks.json` `beforeShellExecution` / `preToolUse`: `{"permission":"deny"}` or exit 2; `failClosed` option; a forum report says hooks did not run in the Linux CLI | `mcp.json` | `cursor-agent -p` | unverified | S |
| Windsurf / Devin Desktop; Devin CLI | `AGENTS.md` | `.devin/skills` (legacy `.windsurf/skills`) | `pre_run_command` exit 2 (Cascade); Devin CLI `PreToolUse` with `decision: block`; config path conflicts | `.devin/mcp_config.json` | `devin -p` | XDG | S |
| Kiro | `.kiro/steering/`, `AGENTS.md` | `.kiro/skills` | `.kiro/hooks/*.json` `PreToolUse`: exit 2 (CLI v3) | `.kiro/settings/mcp.json` | `kiro-cli chat --no-interactive --v3` | unverified | S |
| JetBrains Junie | `.junie/AGENTS.md`, `AGENTS.md` | `.junie/skills` | CLI `PreToolUse` allow / ask / deny; path and schema unverified | `.junie/mcp/mcp.json` | Junie CLI | unverified | S |
| Amp | `AGENTS.md` (falls back to CLAUDE.md) | `.agents/skills` | `amp.permissions` with a "delegate" program: exit 2 rejects | unverified | `amp -x` | unverified | S |
| Zed | the first of `.rules`, `AGENTS.md`, `CLAUDE.md`, … | `.agents/skills` | **none**; `agent.tool_permissions.always_deny` regex in settings | `context_servers` | none | `--user-data-dir` | R |
| Warp | `AGENTS.md`, `WARP.md` | `.agents/skills` | none found | global JSON, `--mcp` | `oz agent run` (legacy) | `XDG_CONFIG_HOME` | S |
| Continue (**unmaintained**, repo read-only) | `.continue/rules/` | none | none; `cn --exclude "Bash(...)"` permissions | `.continue/mcpServers/*.yaml` | `cn -p` | `--config` | R |
| Aider | `CONVENTIONS.md` through `--read` | none | none | none | `aider -m` | `--config` | R |
| Roo Code (**shut down 2026-05-15**) | `.roo/rules/`, `AGENTS.md` | `.roo/skills` | none | `.roo/mcp.json` | none | none | R |

**Cross-harness conventions.**
- `AGENTS.md` is read natively by 15 of the 19 harnesses. Claude Code reads it only when no `CLAUDE.md` exists, and Gemini CLI only when configured to; Continue and Aider do not read it.
- `.agents/skills/<name>/SKILL.md` is read by 11. The renderer uses both as the generic Level 1 path.

**Not researched in Phase 0.** These come from the reference-project floor:
- Antigravity, Factory Droid, Grok Build, Kimi Code, Pi, Hermes, Muse, OpenClaw, Qoder
- Mistral Vibe, CodeBuddy, JoyCode, AdaL CLI, Trae, Slate, GBrain, dots, QM, Jules, Grok Bot

Task 3.6a checks each one's official docs. Capy and Vorflux are sandboxes, not harnesses.

## 4. Egyptology (search summaries; **unverified until opened**)

| Point | What the sources report | Source to open in Phase 4 |
|---|---|---|
| Book of the Dead, spell 125 | Split into 125A (declaration before Osiris), 125B (before the **42 assessors**), 125C and 125D. Order, pairings and **the number of declarations vary**; Papyrus Cairo 2512 has 32. "42" is the traditional or dominant count, not a fixed one. Scholarly terms: "Declaration of Innocence", "Negative Confession", "assessors". | ucl.ac.uk/museums-static/digitalegypt/literature/religious/bd125b.html; escholarship.org/uc/item/07s1t6kj (Stadler, UCLA Encyclopedia of Egyptology) |
| Weighing of the heart | The heart is weighed against Maat (shown as a feather or a small figure). Anubis tends the scale and Thoth records. Ammit devours the heart of anyone who fails. Those who pass are "true of voice" (*maa-kheru*). The vignette belongs to spell 125; spell 30B is the heart-scarab spell. | britishmuseum.org/collection/object/Y_EA10470-32; metmuseum.org/art/collection/search/548344 and /552611; smarthistory.org/hunefers-judgement-in-the-presence-of-osiris/ |
| Cartouche | An elongated shen ring enclosing the king's throne name and birth name. It signifies dominion over "all that the sun encircles", and protection. | escholarship.org/uc/item/3g726122; metmuseum.org/essays/kings-and-queens-of-egypt |
| Shen ring | Gardiner V9, U+13376; meaning eternity and protection. Scholarly confirmation is still needed. | globalegyptianmuseum.org glossary 348 |
| Djed pillar | Gardiner R11, U+132BD; *ḏd*, "stable"; from the New Kingdom also the "backbone of Osiris". | metmuseum.org/art/collection/search/548359 |
| Maat feather | Gardiner H6, U+13184; phonogram *šw*. Its use for *mꜣꜥt* is only **partially verified**. The goddess determinative is C10. **Recommendation: do not use H6 as a captioned glyph unless Phase 4 verifies it.** | ochre.lib.uchicago.edu (Gardiner sign list) |
| Pigments | Egyptian blue is the oldest synthetic pigment. Malachite is a copper green. Red is red ochre or hematite. "Carnelian" is a stone, not a pigment: the site's palette should call the red "red ochre". | metmuseum.org/perspectives/paint-like-an-egyptian; brooklynmuseum.org/stories/ancient-egyptian-pigment-color-analysis |
| Red rubrics | Red ink was used for headings, spell openings and closings, instructions, and the names of dangerous beings; the main text is carbon black. | brooklynmuseum.org/objects/118297; metmuseum.org/art/collection/search/553721 |
| Registers | Figures were "arranged in horizontal rows (called registers)". Register lines were snapped with cords dipped in red ochre. | metmuseum.org (the "Art of Ancient Egypt" educator guide); /548338 |
