# CLI exit codes

The Phase 1 entry point returns 0 for a successful operation. Argument parsing errors use 2. A closed output pipe returns 1. Existing JSON flags preserve their Phase 1 shapes, including arrays returned by skills and search.

| Phase 1 commands | Other outcomes |
| --- | --- |
| assess, skills, search, route, export, create-skill | 1 for an execution error. A route without a confident match succeeds. |
| validate, index, doctor | 1 for a failed validation or readiness check |
| inspect | 1 for an unknown skill |
| evaluate | 1 when the selected evaluation thresholds fail |
| evidence | 1 for ledger findings, 2 for unreadable or malformed input |
| scan | 1 for findings, 2 for a scan error or missing input |
| quality, relationships, packs | 1 for a failed gate, broken relationship or invalid pack |
| duplicates, coverage | 1 for invalid catalog input |

Pack and policy subcommands and ID lookup return 1 for an invalid input and 2 for a usage error. Skill auditing returns 1 for findings and 2 for invalid input. Init returns 1 on a filesystem error. Selftest returns 1 when a check fails. Completion generation returns 2 for an unsupported shell.

New commands expose a versioned JSON object. Existing assess, search, route and skill listing scripts can continue using the original flags. Output is plain text or JSON and contains no terminal color instructions.
