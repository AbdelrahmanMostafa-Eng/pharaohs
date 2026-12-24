# GitHub Copilot verification decisions

- The user explicitly selected `github-copilot/rosseta-verified`; work stayed on that branch and no other branch
  was inspected. At the user's later explicit request, the branch was pushed and draft PR #21 was opened. It has
  not been merged or deployed.
- Verification scope is limited to the Copilot CLI adapter's offline checks and fake-launcher orchestration.
  There is no usable CLI executable or installed VS Code Copilot extension available for a fresh real subject
  session.
- The hook test profile is `strict`, so destructive sentinel removal is denied with declaration `D07`.
- Hook registrations remain repository-scoped at `.github/hooks/pharaohs.json`. The guided runner can retry
  with the same hook in `$COPILOT_HOME/hooks` only after a fresh print-mode session creates the benign file but
  produces no repository-hook audit event. That user-level registration is confined to the isolated home and
  is removed before the negative control.
- The opt-in audit JSONL stores a timestamp, event and tool name, effective decision, declaration IDs, a fixed
  redaction marker, and its SHA-256. It does not serialize argument keys, values, shape, task text, or an
  argument fingerprint. The digest is constant and is retained only for the existing audit record format; it
  does not identify or verify arguments. The audit is disabled unless `PHARAOHS_HOOK_AUDIT_FILE` is set.
- No `reports/rosetta/copilot/result.json` was produced, the generated matrix was not hand-edited, and no badge
  change is justified. The combined CLI / VS Code / cloud row cannot honestly be split or upgraded by the
  existing generator without a generator/schema change.
- The current CLI shim is not treated as the Copilot CLI. No model/quota use was attempted. The guided runner
  requires explicit `--confirm-uses-my-account` and pre-provided process authentication, and does not start a
  login flow.
- The runner uses the documented `--share=PATH` option to write the transcript only under the temporary
  verification tree. It never uses `--share-gist`, which would publish externally. Transcripts are scanned
  before only their hashes are retained.
- A fake launcher is test-only evidence: it verifies retries, audit failures, the negative control, and
  uninstall snapshots, but is never treated as a Copilot model session or Rosetta evidence.
- Evidence records the current checked-out commit from `git log -1 --format=%H`; `base.txt` remains the
  immutable pre-change branch revision and is not reused as the tested revision. A regression assertion
  covers both commit fields in the partial result.
