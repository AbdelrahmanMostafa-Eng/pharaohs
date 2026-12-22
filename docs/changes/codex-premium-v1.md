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

## B. Decision explanations

Run pharaohs assess with --explain or --trace-json, route with --explain, or explain with a signal, qualified pack declaration or skill ID. Golden checks cover negation, injection, ambiguity and scored route decisions. The full suite ran 483 tests with four skips. The scorer matched its baseline.

- `docs/changes/codex-premium-v1.md`
- `docs/reference/explanations.md`
- `pharaohs/cli.py`
- `pharaohs/explanations.py`
- `pharaohs/resources/schemas/assessment-trace.schema.json`
- `pharaohs/resources/schemas/explanation.schema.json`
- `pharaohs/resources/schemas/route-trace.schema.json`
- `reports/codex-premium/track-b.json`
- `schemas/assessment-trace.schema.json`
- `schemas/explanation.schema.json`
- `schemas/route-trace.schema.json`
- `tests/golden/assessment-explanations.json`
- `tests/golden/route-explanation.json`
- `tests/test_explain_commands.py`

## C. Static skill auditing

Run pharaohs audit-skill PATH with an optional justified allowlist. The scanner detected the expected rule in all 12 positive samples and flagged zero of 20 benign samples. The five baseline recipes and policy ratchet passed.

- `docs/changes/codex-premium-v1.md`
- `docs/reference/skill-audit.md`
- `examples/audit/allowlist.json`
- `pharaohs/cli.py`
- `pharaohs/resources/schemas/audit-allowlist.schema.json`
- `pharaohs/resources/schemas/skill-audit.schema.json`
- `pharaohs/skill_audit.py`
- `reports/codex-premium/skill-audit.json`
- `reports/codex-premium/track-c.json`
- `schemas/audit-allowlist.schema.json`
- `schemas/skill-audit.schema.json`
- `tests/fixtures/skill-audit/corpus.json`
- `tests/test_skill_audit.py`

## D. CLI contracts and setup

Init, selftest and completions are available offline. The cold-start tests exercise three platform settings. PowerShell, Bash and zsh accepted their generated syntax on Windows. Real macOS and Linux runs remain unverified. The full suite and scorer passed.

- `docs/changes/codex-premium-v1.md`
- `docs/decisions/codex-cli-contract.md`
- `docs/reference/exit-codes.md`
- `pharaohs/cli.py`
- `pharaohs/cli_tools.py`
- `pharaohs/project_policy.py`
- `pharaohs/resources/schemas/completions.schema.json`
- `pharaohs/resources/schemas/create-skill-output.schema.json`
- `pharaohs/resources/schemas/export-output.schema.json`
- `pharaohs/resources/schemas/index-output.schema.json`
- `pharaohs/resources/schemas/init.schema.json`
- `pharaohs/resources/schemas/selftest.schema.json`
- `reports/codex-premium/track-d.json`
- `schemas/completions.schema.json`
- `schemas/create-skill-output.schema.json`
- `schemas/export-output.schema.json`
- `schemas/index-output.schema.json`
- `schemas/init.schema.json`
- `schemas/selftest.schema.json`
- `tests/test_premium_cli.py`

## E. Routing performance and resilience

On a fixed catalog and 15 fresh processes, routing p50 changed from 1099.437 to 741.455 ms and p95 from 1191.798 to 946.447 ms. All three measured commands met the 10 percent latency budget. Tests compare cold and cached rankings and recover from a corrupt cache. See docs/reference/router-cache.md.

- `docs/changes/codex-premium-v1.md`
- `docs/reference/router-cache.md`
- `examples/policy/router-index.json`
- `pharaohs/cli.py`
- `pharaohs/resources/schemas/router-index.schema.json`
- `pharaohs/skilllib/disk_index.py`
- `pharaohs/skilllib/router.py`
- `reports/codex-premium/bench-after.json`
- `reports/codex-premium/bench-before.json`
- `reports/codex-premium/track-e.json`
- `schemas/router-index.schema.json`
- `tests/test_router_disk_cache.py`
- `tools/bench.py`

## F. Skill authoring and catalog review

Use skill new, skill check and skill promote --dry-run to create and review skills against the Phase 1 gates. Catalog dedupe reports four-word shingle clusters. Tests checked an incomplete scaffold, the existing stable systematic-debugging skill and a hand-constructed duplicate cluster. Scorer and suite passed.

- `docs/changes/codex-premium-v1.md`
- `docs/how-to/author-a-skill.md`
- `pharaohs/authoring.py`
- `pharaohs/cli.py`
- `pharaohs/resources/schemas/catalog-clusters.schema.json`
- `pharaohs/resources/schemas/skill-new.schema.json`
- `pharaohs/resources/schemas/skill-review.schema.json`
- `reports/codex-premium/track-f.json`
- `schemas/catalog-clusters.schema.json`
- `schemas/skill-new.schema.json`
- `schemas/skill-review.schema.json`
- `tests/test_authoring.py`

## G. Pull request checks

The local action mirror produced two SARIF reports that validated against the official schema. A sample skill finding produced exit 1. The GitHub upload was prepared only. The full suite ran 492 tests with four skips and the scorer matched all 477 baseline results.

- `.github/actions/pharaohs-check/action.yml`
- `docs/changes/codex-premium-v1.md`
- `docs/how-to/pr-check.example.yml`
- `docs/how-to/pr-check.md`
- `pharaohs/cli.py`
- `pharaohs/sarif.py`
- `reports/codex-premium/sarif-validation.json`
- `reports/codex-premium/track-g.json`
- `tests/test_sarif.py`
- `tools/pr_check.py`

## H. Distribution and trust

Both clean builds produced the same wheel hash. Windows pip, pipx and zipapp installs passed selftest. The CycloneDX inventory lists no runtime dependencies. The existing SECURITY.md supplies the private reporting route. See docs/security/threat-model.md for residual risks. Release is prepared and disabled.

- `.github/workflows/release.disabled.yml`
- `docs/changes/codex-premium-v1.md`
- `docs/how-to/install.md`
- `docs/security/threat-model.md`
- `pharaohs/governance.py`
- `pharaohs/project_policy.py`
- `reports/codex-premium/distribution-smoke.json`
- `reports/codex-premium/reproducibility.json`
- `reports/codex-premium/sbom.cdx.json`
- `reports/codex-premium/track-h.json`
- `tests/test_distribution.py`
- `tools/build_distribution.py`
- `tools/distribution_smoke.py`
- `tools/sbom.py`

## I. Test depth and contracts

Four thousand seeded fuzz cases passed. All four temporary mutations were detected after adding two behavioral guards. Core statement and branch coverage measured 97.33 percent. Twenty distinct documented shell CLI examples run against an isolated catalog. Owner-only publication commands and historical environment setup are excluded. The Phase 1 output contract tests preserve the existing JSON shapes.

- `docs/changes/codex-premium-v1.md`
- `docs/decisions/codex-doc-tests.md`
- `pharaohs/skill_audit.py`
- `reports/codex-premium/coverage.json`
- `reports/codex-premium/fuzz.json`
- `reports/codex-premium/mutate.json`
- `reports/codex-premium/track-i.json`
- `schemas/cli/phase-1-outputs.schema.json`
- `tests/golden/documented-cli.json`
- `tests/test_documented_cli.py`
- `tests/test_evaluation_input_contracts.py`
- `tests/test_existing_output_contracts.py`
- `tests/test_policy_mutation_guards.py`
- `tests/test_premium_boundaries.py`
- `tests/test_premium_contracts.py`
- `tests/test_premium_invariants.py`
- `tools/fuzz.py`
- `tools/mutate.py`

## J. Documentation, examples and community files

Run `python examples/premium/run.py --check` for the force-push confirmation gate, database rule pack, malicious-skill finding and policy impact preview. The [tutorial](../tutorials/premium-first-run.md) describes each expected outcome. The [concept guide](../explanation/policy-and-routing.md) explains how risk affects routing. The [CLI reference](../reference/cli-generated.md) comes from the live argument parser. Use `python tools/cli_reference.py --check` with Python 3.13 to reproduce it. The community templates request version information and assessment evidence.

The documentation suite compares the outputs of 44 distinct CLI examples, covering 20 fenced commands and 28 inline examples with four commands in both groups. The project fixture supplies concrete values for placeholder arguments. The four end-to-end scenarios have separately checked expected results.

- `.github/ISSUE_TEMPLATE/bug_report.yml`
- `.github/PULL_REQUEST_TEMPLATE/pull_request_template.md`
- `CITATION.cff`
- `CODE_OF_CONDUCT.md`
- `CONTRIBUTING.md`
- `docs/changes/codex-premium-v1.md`
- `docs/decisions/codex-community.md`
- `docs/decisions/codex-doc-tests.md`
- `docs/explanation/policy-and-routing.md`
- `docs/reference/cli-generated.md`
- `docs/tutorials/premium-first-run.md`
- `examples/premium/expected.json`
- `examples/premium/run.py`
- `reports/codex-premium/bench-final.json`
- `reports/codex-premium/coverage.json`
- `reports/codex-premium/final.json`
- `reports/codex-premium/reproducibility.json`
- `reports/codex-premium/routing-final.json`
- `reports/codex-premium/track-j.json`
- `tests/golden/documented-inline.json`
- `tests/test_documented_cli.py`
- `tests/test_premium_examples.py`
- `tools/cli_reference.py`

## Final measurements and verification limits

Windows with Python 3.13.15 ran 521 tests, including four platform skips, compared with 476 at baseline. Core line-and-branch coverage was 97.35%. All 477 policy results matched the baseline after each track. Routing retained recall@3 of 91.1% and no-match precision of 91.7%. See the [final measurements](../../reports/codex-premium/final.json) and [per-command check output](../../reports/codex-premium/track-j.json).

The final cached-route median was 826 ms, down from 1,099 ms. Its p95 was 1,075 ms, down from 1,192 ms. Cold start, assessment and routing all met the latency budget. Peak traced Python allocations rose 22% for cold start and assessment and fell 10% for routing. Other commands have no timing measurement.

At the end of the Windows run, Linux and macOS verification were pending. The four Windows skips cover filesystem permissions, symlink permissions, control characters and raw-byte filenames. GNU Make was unavailable, so verification ran its five check recipes directly. The offline socket guard exercised selftest, pack validation, skill auditing and routing. The held-out scanner budget applies to its named fixtures.

The local PR check produced schema-valid SARIF, and both wheel builds had the same SHA-256. The clean pip install, pipx install and standalone zipapp passed on Windows. GitHub uploads, attestations and package publication were left for the owner. Historical setup examples, roadmap-only commands and owner-held evaluation data remain outside the documentation test.

## Linux verification of `bb29d2e`

Ubuntu 24.04.5 under WSL 2 ran the repository CI checks on Python 3.11.18, 3.12.3 and 3.13.18. Each interpreter passed all 521 tests with zero skips and measured 97.45% core coverage. The four scanner filesystem cases also passed individually on ext4 as user 1000. All 477 policy results matched the baseline on each version.

The Linux run additionally verified the seeded fuzz cases, mutation guards, four end-to-end examples, generated CLI reference, SBOM, shell syntax, reproducible wheel and isolated pip, pipx and zipapp installations. See the [Linux verification report](../../reports/codex-premium/linux-verification.json). macOS verification awaits a connected Mac.

- `docs/changes/codex-premium-v1.md`
- `reports/codex-premium/final.json`
- `reports/codex-premium/linux-verification.json`
