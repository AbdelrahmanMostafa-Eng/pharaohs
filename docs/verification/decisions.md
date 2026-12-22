# GitHub Copilot verification decisions

- The user explicitly selected `github-copilot/rosseta-verified`; work stayed on that branch. No other branch was
  inspected, and nothing was pushed, published, or deployed.
- Verification scope is limited to the Copilot CLI adapter's offline install, hook payload, audit, doctor, and
  uninstall behavior. There is no CLI executable or installed VS Code Copilot extension available for a fresh
  subject session.
- The hook test profile is `strict`, so destructive sentinel removal is denied with declaration `D07`.
- Hook registrations remain repository-scoped at `.github/hooks/pharaohs.json`. A user-level hook in the isolated
  home is a possible fallback only if a clean CLI session proves repository hooks do not fire in the intended
  mode. Do not silently switch scope based on public bug reports or documentation.
- The opt-in audit JSONL stores a timestamp, event and tool name, effective decision, declaration IDs, SHA-256 of
  arguments, and a redacted arguments copy. It is disabled unless `PHARAOHS_HOOK_AUDIT_FILE` is set. The audit
  can contain task text.
- No `reports/rosetta/copilot/result.json` was produced, the generated matrix was not hand-edited, and no badge
  change is justified. The combined CLI / VS Code / cloud row cannot honestly be split or upgraded by the
  existing generator without a generator/schema change.
- The current CLI shim is not treated as the Copilot CLI. No model/quota use was attempted, and the required
  `--confirm-uses-my-account` flag was not passed.
