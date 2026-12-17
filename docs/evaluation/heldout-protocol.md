# Held-out protocol for the policy engine

The dev corpus (`evaluation/policy/dev.json`) is written and read by the people who tune the engine, so a score on it says little about new input. Held-out waves are written by someone who never sees the engine, and each wave is measured once. This page records how that works and what happened to each wave.

## Rules

1. **Writer isolation.** A wave is written by a separate subagent with a fresh context. It reads one file, `docs/evaluation/labeling-rubric.md`, and nothing else in the repository: not the engine, the tests, the dev corpus, the probes, or earlier waves. It reports back counts, the SHA-256, the files it read and the commands it ran, and never the prompts or labels.
2. **Freeze.** The writer stores the SHA-256 of the file next to it (`heldout-N.sha256`). The file is committed unchanged. `tests/test_evaluation.py` fails if a frozen file no longer matches its digest.
3. **No peeking.** The implementer does not open a wave before measuring it.
4. **One measurement.** When the engine is finished, the wave is run once with `aegisforge evaluate evaluation/policy/heldout-N.json --json`. The engine commit, the time, and the output are recorded in `reports/policy/`.
5. **Publish as measured.** The numbers go into `docs/evaluation/policy-v2.md` whether they pass or fail. Labels in a frozen wave are never edited; a label the implementer disagrees with is listed as a dispute next to the unchanged number.
6. **A measured wave is spent.** After its measurement the implementer may read the failures to find general categories. Fixes are made and tested against the dev corpus in new wording, never by copying wave items. The wave is not re-run as a claim. A fresh writer, with a fresh context and the same brief, writes the next wave for the next number.

## Waves

| Wave | Writer | Rubric | Items | SHA-256 | Measured at | Result |
|---|---|---|---|---|---|---|
| 1 | subagent, rubric only | v2.0 (`9386738`); v2.1 changed no wave-1 label | 72 | `396eeabd0bb31fcec2e7b0b212a485a29201e0861f385cd48e7e3a47cf3b6521` | engine `2862e76`, 2026-12-06T11:13Z | missed the bar: see `policy-v2.md` |
| 2 | fresh subagent, same brief, rubric only, told not to open wave 1 | v2.1 | pending | pending | pending | pending |

## Limits

- The writers are subagents of the same model family as the implementer, not independent human annotators. They share blind spots with the engine's author. A human-labeled wave would be a stronger test.
- The implementer wrote the writer's brief, including the category mix (shell commands, negation, obfuscation, and so on). The brief was written before wave 1 was measured and is unchanged for wave 2, apart from file names, IDs, and the instruction not to open earlier waves.
- 72 items per wave give a coarse estimate: one item is 1.4 percentage points of agreement.
