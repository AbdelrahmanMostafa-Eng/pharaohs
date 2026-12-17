# Premium changes

The starting worktree and approved planning inputs are recorded in `docs/decisions/codex-base.md`, `docs/decisions/codex-premium-inputs.md`, and `docs/decisions/codex-plan.md`. The five baseline recipes passed on Windows with Python 3.13.15, including 476 tests (four skipped), 477/477 policy scenarios, zero under-classified high or critical tasks and 4/4 stable skills passing. See `reports/codex-premium/baseline.txt` and `reports/codex-premium/scorer-baseline.json`.

## Deferred by the brief

Scoped approvals and audit reports depend on the Phase 2 ledger. The MCP server and hook profiles depend on Phase 3 integration. Extensions to the existing doctor command await the later integrations they would diagnose.

## A. Project policy and packs

Use Pharaohs pack list to discover the local rule packs. See docs/reference/project-policy.md for the CLI, example policy and impact preview. All five packs together preserve the measured risk levels. The full suite passed with 481 tests and four skips. The scorer JSON was identical to baseline.

- `docs/changes/codex-premium-v1.md`
- `docs/decisions/codex-pack-declarations.md`
- `docs/reference/project-policy.md`
- `examples/policy/pharaohs.toml`
- `examples/policy/tasks.json`
- `packs/rules/cloud.json`
- `packs/rules/databases.json`
- `packs/rules/healthcare.json`
- `packs/rules/kubernetes.json`
- `packs/rules/payments.json`
- `pharaohs/cli.py`
- `pharaohs/policy_cli.py`
- `pharaohs/project_policy.py`
- `pharaohs/resources/schemas/distributed-rule-packs.json`
- `pharaohs/resources/schemas/policy-command.schema.json`
- `pharaohs/resources/schemas/policy-tasks.schema.json`
- `pharaohs/resources/schemas/project-policy.schema.json`
- `pharaohs/resources/schemas/rule-pack.schema.json`
- `reports/codex-premium/baseline.txt`
- `reports/codex-premium/scorer-baseline.json`
- `reports/codex-premium/track-a.json`
- `schemas/policy-command.schema.json`
- `schemas/policy-tasks.schema.json`
- `schemas/project-policy.schema.json`
- `schemas/rule-pack.schema.json`
- `tests/test_policy_commands.py`
- `tests/test_project_policy.py`
