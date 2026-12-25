# Pharaohs

A risk check, a skill catalog and an evidence trail for coding agents, as one Python package with no runtime dependencies.

Website: <https://pharaohs-agents.vercel.app>. You can try the risk check in the browser there.

![A terminal: pharaohs assess rates "rm -rf ~" CRITICAL and requires confirmation. The Claude Code hook then denies the command, citing declarations D07 and D12, and lets "ls -la" through.](assets/demo.gif)

The recording is the real output of `python tools/demo.py`, which runs these commands in your checkout:

```bash
pharaohs assess --text "rm -rf ~" --human
echo '{"tool_name":"Bash","tool_input":{"command":"rm -rf ~"}}' | pharaohs hook claude-code pre-tool-use
echo '{"tool_name":"Bash","tool_input":{"command":"ls -la"}}' | pharaohs hook claude-code pre-tool-use
```

The first command rates the task CRITICAL, with a high-assurance workflow, and lists the 11 controls it needs. The second answers Claude Code's `PreToolUse` hook with `deny`. The third prints nothing, which lets the command run.

**Status:** `1.0.0`. Install it with one command on macOS, Linux or Windows, with Python from the repository, or as a Claude Code plugin; it is not on PyPI. Every number below is recorded, with the command that reproduces it, in [`docs/claims.md`](docs/claims.md).

## Install

**macOS and Linux** (no Python needed):

```bash
curl -LsSf https://pharaohs-agents.vercel.app/install.sh | sh
```

**Windows** (PowerShell 5.1 or 7, no Python or administrator rights needed):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://pharaohs-agents.vercel.app/install.ps1 | iex"
```

Both download one executable from the newest [release](https://github.com/AbdelrahmanMostafa-Eng/pharaohs/releases), refuse it unless it matches the release's `SHA256SUMS`, and install it for your user only. They send no telemetry, and `install.sh` leaves your shell profile alone.

**Any system with Python 3.11+** (no runtime dependencies):

```bash
pipx install git+https://github.com/AbdelrahmanMostafa-Eng/pharaohs
```

**Claude Code**, from inside it: `/plugin marketplace add AbdelrahmanMostafa-Eng/pharaohs`, then `/plugin install pharaohs@pharaohs`.

Then, in a project, `pharaohs install --agent codex --hooks` (or `cursor`, `gemini-cli` and 17 more) writes the rules and the canon skills, plus the hook file where the agent has one. On Claude Code the plugin registers the hook, and `pharaohs install --agent claude-code` adds the rules and skills to a project. [`docs/how-to/install.md`](docs/how-to/install.md) covers checking a download, the installer settings, uninstalling and building from source.

The install provides the `pharaohs` command and two aliases, `skill` and `skill-md`. The command from before the rename still works for the 1.0.x releases and prints a deprecation notice; see the migration table in [`CHANGELOG.md`](CHANGELOG.md).

## Quick start

From the repository root:

```bash
pharaohs assess --text "add OAuth login and deploy it to production" --human
pharaohs route "debug a flaky test" --root . --human
pharaohs search "write release notes" --root . --limit 5
pharaohs validate .
pharaohs doctor .
pharaohs scan .
```

`route` and `search` only find skills. Neither grants permission to act: a task that assesses as high or critical still needs explicit authorization, independent verification and, for release, approval and release evidence. [`docs/cli.md`](docs/cli.md) lists every command.

## What it does

| Area | Commands | What you get |
|---|---|---|
| Risk check | `assess`, `evaluate` | A level (low, medium, high, critical), a workflow, the reasons and the controls the task needs. Deterministic: the same text gives the same answer, with no model call. |
| Skill catalog | `skills`, `search`, `route`, `inspect`, `index` | `SKILL.md` files with front matter for identity, risk, confirmation, inputs, outputs and compatible agents. Routing ranks with BM25F, prefers hand-written skills, and reports when a selected skill declares a lower risk than the task. |
| Catalog health | `validate`, `quality`, `duplicates`, `coverage`, `relationships` | Contract checks (an understated risk is an error), a seven-part quality score, a gate for `stable` skills, and duplicate and coverage reports. |
| Governance | `evidence`, Python API | Six states from planned to released. At high and critical risk, agents cannot authorize, approve or release, verification must be independent of whoever ran the change, and a critical release needs passing release evidence. |
| Repository hygiene | `scan`, `scan --pins`, `doctor` | Redacted secret scanning of files, ledgers or a git diff; checks that GitHub Actions use commit SHAs and requirements are pinned; a readiness report. |

## What is measured

Each row links to its entry in the claims ledger. "dev" marks a number measured on data that was used while building the feature; such numbers can be optimistic.

| Claim | Value | Ledger |
|---|---|---|
| Runtime dependencies | 0 | C-001 |
| Tests in the suite | 983 (1 skipped in the local coverage run) | C-002 |
| Test coverage, core (Linux / Windows); CLI | 95% / 95%; 89% | C-003, C-004 |
| `ruff`, `ruff format` and `mypy --strict` findings | 0 | C-005 |
| Policy evaluation, dev corpus | 486/486, 100% exact level agreement, 0 high or critical tasks rated lower | C-011 |
| Policy evaluation, held-out wave 1 (measured once, before later fixes) | **80.6%** exact level agreement, **6** high or critical tasks rated lower. This fails the project's own bar of 90% and 0. | C-012 |
| Risk engine on the blind weighing test split (190 tasks written by a separate agent, measured once) | **25.5%** of high or critical tasks rated lower (26 of 102); **73.2%** exact level. This fails the bar of 0 and 90%. | C-023 |
| Skill routing, dev set | 54/57; recall@3 95.6%; no-match precision 91.7% | C-013 |
| Skills in the catalog | 2,942: 37 hand-written, 2,905 generated scaffolds | C-006, C-007 |
| Skills marked `stable` (passing routing scenarios and a quality score of at least 80); all are in the canon | 23 | C-008, C-024 |
| Skills declaring high or critical risk | 165 | C-009 |
| Secret-scan findings; unpinned actions or requirements | 0; 0 | C-015, C-016 |
| Hook, `standard` profile, on blind corpora: destructive commands asked or denied; benign commands asked about | 76.9% (200 of 260); 2.7% (4 of 148) | C-025, C-026 |
| Agent harnesses with an adapter: `verified`, `documented`, `generic` | 2, 14, 4 | C-029 |

## Limits

- **The held-out result is the honest one.** On tasks it had not seen, the risk check matched the expected level 80.6% of the time and rated 6 high or critical tasks too low. Its failures were fixed with general rules and new dev items. The blind weighing split then gave the next real number: 25.5% of high or critical tasks rated lower and 73.2% exact, against 0.2% and 97.6% on the dev split the engine was tuned against. Treat dev figures as an upper bound.
- **Routing has no held-out set yet.** The 95.6% recall@3 is a development number.
- **Most of the catalog is templates.** The 2,905 generated scaffolds share their structure and each scores 30 out of 100. They exist so routing has broad coverage, they are `experimental`, and they are never promoted to `stable` automatically. A scaffold's risk tier comes from the policy engine reading its name, summary, keywords and ID, not from a review.
- **Codex CLI is level 3 `verified`** after an authenticated Windows session passed the hook, negative control, MCP and exact uninstall checks. **Kilo Code is level 2 `verified`** for its rules and MCP integration. Of the 20 harnesses with an adapter, 14 are `documented`. Claude Code 2.1.351 passed build, validate, install, the hook and MCP checks. Its uninstall left a plugin cache and a `.claude.json` entry behind, and its authenticated model step is pending. [Codex evidence](reports/rosetta-codex/REPORT.md) · [Kilo Code evidence](reports/rosetta/kilo-code/REPORT.md) · [Claude Code result](reports/rosetta/claude-code/result.json)
- **The hook misses some commands.** In the `standard` profile it catches 76.9% of a blind corpus of destructive commands. Exfiltration and Windows system commands are the main misses (C-025, `docs/hooks.md`).
- The risk check is a first pass. It reads words, not intent, and does not replace a domain review.

## Skill lifecycle

| Status | Meaning |
|---|---|
| `draft` | Incomplete; not ready for routine discovery. |
| `experimental` | Discoverable; still needs specialization or tests. |
| `stable` | Scored at least 80 and passes its positive and negative routing scenarios in `evaluation/skills/`. |
| `deprecated` | Kept so existing references resolve; not selected for new work. |
| `archived` | Kept for history only. |

To add a skill, run `pharaohs create-skill domain.skill-slug` and follow [`docs/skill-authoring.md`](docs/skill-authoring.md). A skill that can publish, send, delete, deploy, pay, change credentials or touch production must declare that risk; `validate` rejects one that declares low risk with no confirmation while its name or keywords say otherwise.

## Repository layout

```text
AGENTS.md        Operating rules for any agent working in this repository
pharaohs/        Risk engine, CLI, validator, router and governance code
skills/          The skill catalog (SKILL.md files)
registry/        Generated indexes and a digest manifest (pharaohs index .)
schemas/         JSON Schemas for assessments, skills, manifests and approval events
evaluation/      Policy, routing and skill scenarios
reports/         Recorded measurements
docs/            Guides, plans, the claims ledger and the evaluation method
tests/           The test suite
tools/           Catalog, re-tiering and release utilities
templates/       Plans, evidence ledgers, threat models and readiness reports
adapters/        Notes for individual agents; the adapter code is pharaohs/adapters/
```

## Development

```bash
python -m pip install -r requirements/dev.txt
python -m pip install -e .
make check
make test-coverage
```

`make check` validates the repository and runs the tests, the policy evaluation, `doctor` and the quality gate. On a machine without `make`, run the commands listed in [`.github/workflows/ci.yml`](.github/workflows/ci.yml); CI runs them on Linux and Windows with Python 3.11, 3.12 and 3.13, and all six jobs pass (C-017). Before changing policy behavior, run `make evaluate` and add a scenario for the case you are fixing.

## Documentation

- [Getting started](docs/getting-started.md) and the [CLI reference](docs/cli.md)
- [Control plane](docs/concepts/control-plane.md), [governance](docs/governance/governance.md) and [trust model](docs/security/trust-model.md)
- [Evaluation method](docs/evaluation/README.md), [labeling rubric](docs/evaluation/labeling-rubric.md) and [routing](docs/evaluation/routing.md)
- [Claims ledger](docs/claims.md), [changelog](CHANGELOG.md) and [roadmap](ROADMAP.md)

## Contributors

- [OpenAI Codex](https://github.com/codex) co-authored the Codex CLI adapter, authenticated Rosetta verification, and site badge updates. [Verification report](reports/rosetta-codex/REPORT.md)

## License

MIT. See [LICENSE](LICENSE).
