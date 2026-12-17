# Local project policy

Run `pharaohs policy check` in a project to validate its UTF-8 `pharaohs.toml`. The CLI reads policy from the current directory for assessments and from the routing root for routes. The Python assessment API continues to return the built-in result. An absent configuration starts with the built-in policy.

A rule sets an ID, pattern and minimum level. Literal patterns match complete words or phrases, case-insensitively. Patterns with `*` or `?` match an entire whitespace-delimited token. Protected paths and branches set a high floor. Matches can add controls or require confirmation. Allowed commands and the default hook profile are metadata for callers. They grant no execution or risk exemption.

Use `pharaohs pack list` to see the five distributed packs. Validate an ID or local JSON file with `pack validate`. Enable it with `pack enable` to install its verified data under `.pharaohs/packs/`. Remove that installation with `pack disable ID`. A project can also pin pack IDs or local paths with the TOML `packs` array. Edit the array to remove a pinned pack. Each pack defines its own declarations and supplies a positive case for every rule and a benign case. An ID such as D01 in a pack is scoped to that pack. The Phase 2 declarations registry is outside this release.

Use `pharaohs policy explain "Read migrations/ledger.sql"` for the signal spans and sources. Compare two existing TOML files with `pharaohs policy diff OLD NEW --tasks FILE`. Each policy resolves pack paths relative to its own directory. The versioned task list format and a sample policy are in `examples/policy/`. The diff reports every task, the two risk levels, control changes and confirmation requirements.

All policy and pack commands accept `--json`. Exit 0 denotes success, 1 a configuration or filesystem error, and 2 an argument error.
