# Codex Rosetta verification decisions

- Use only the dedicated local branch. The report records the starting commit. Release actions are outside scope.
- Keep level 3 as the documented capability. The installed CLI advertises hooks, and the official PreToolUse contract supports deny for eligible tool calls. Actual enforcement remains a clean-session test gate.
- Use the standard Pharaohs policy. Keep Codex in its workspace-write sandbox with no interactive approval. The negative control uses the same sentinel command in the same project with only the installed hook detached.
- Install opt-in MCP in the trusted project. Add and track just the Pharaohs TOML table. Refuse conflicting registrations and retain an edited managed file for owner review. Keep the default config behavior for other harnesses.
- The Claude Code evidence attributes its residue to Claude's marketplace cache and plugin state. Codex uses a direct install. Fix shared install-record directory ownership only where a regression test demonstrates the defect.
- The isolated CLI reported no login, and this turn has no explicit credential-copy flag. The owner command can opt in. Use a private temporary home and reject credential-like evidence before persisting it.
- Test adapter lifecycle through the CLI, replay supported hook inputs, and test the verifier with a fake launcher before generating a partial matrix result. Require model traces, audit decisions, a negative control and exact uninstall manifests before writing a verified result.
- Roll back by discarding the local branch changes. Use the normal generation and freshness checks for the site.
