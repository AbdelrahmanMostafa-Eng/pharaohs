# Premium work plan

2026-12-17. Use the owner-approved inputs in [the decision record](codex-premium-inputs.md). Work locally from the recorded Phase 1 commit. Record changes and verification in the premium change notes and reports directory.

| Track | Expected additions and changes | Verification |
| --- | --- | --- |
| A | Project policy, local rule packs, policy and pack commands, schemas and examples | Self-tests for packs, randomized risk floors, impact preview |
| B | CLI decision explanations, reference and golden outputs | Spans, ambiguity, negation, injection, routing choices |
| C | Static skill audit, justified exceptions and corpus | Independent examples, benign finding budget, Unicode and CRLF |
| D | CLI reference, init, selftest and completions | Exit contracts, pipes, shell syntax and idempotence |
| E | Router cache and offline benchmark | Hash invalidation, identical results, timing and memory budgets |
| F | Skill scaffolding and promotion checks, catalog deduplication | Incomplete and completed samples, known duplicate clusters |
| G | SARIF, local action and sample PR workflow | Compare scanner output, test action commands locally |
| H | Threat model, reproducibility, dependency and network guarantees, distribution | Wheel hashes, SBOM, installed CLI and zipapp smoke checks |
| I | Fuzzing, mutation testing, coverage and documentation checks | Fixed seeds, temporary mutants, examples and coverage |
| J | Four examples, CLI help reference and community files | Execute examples, compare expected output and check owner metadata |

For each track start with an observable failing test. Run the five Makefile check recipes and compare the policy scorer to the baseline before committing. Preserve the Phase 1 public contracts. If the same check fails twice for the same reason, withdraw the uncommitted track, document the reason, and proceed. Review staged paths before committing.
