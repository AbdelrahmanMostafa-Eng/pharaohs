# Rosetta per-surface verification proposal

The current matrix generator reads one `reports/rosetta/<harness>/result.json` and emits one label for the
whole harness row. GitHub Copilot combines CLI, VS Code agent mode, and the cloud agent, although hook discovery,
permissions, and operating systems differ between them. A single result cannot accurately say that only one
surface and mode passed.

Smallest additive design:

- Add an optional `surface` and `mode` pair to clean-session result evidence. Keep both required for Copilot and
  optional for existing harness evidence.
- Store one result per surface/mode under
  `reports/rosetta/copilot/<surface>/<mode>/result.json`.
- Add a `verification` map to the generated Copilot matrix entry, keyed by surface and mode, with each label,
  level, and evidence hash generated from those result files.
- Keep the top-level row `documented` until every surface named by the row has passing evidence, or split the
  row into generated per-surface entries. Do not let one CLI result upgrade the VS Code or cloud claims.
- Add generator tests for missing, partial, failed, and passing per-surface evidence, including a CLI print-mode
  pass that does not upgrade interactive CLI, VS Code, or cloud.

This is a proposal only. The generator was not changed because no Copilot model session could be run.
