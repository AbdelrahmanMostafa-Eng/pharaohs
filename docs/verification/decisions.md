# Rosetta verification decisions

## GitHub Copilot

- The user explicitly selected `github-copilot/rosseta-verified`; work stayed on that branch. The PR base was
  fetched only to resolve its merge conflicts; no other feature branch was inspected. At the user's later
  explicit request, the branch was pushed and draft PR #21 was opened. It has not been merged or deployed.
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
- The CodeQL alert details traced the audit finding to an AWS-shaped placeholder in the hook tests. Both
  credential-shaped fixtures were replaced with a neutral synthetic marker; output-redaction assertions remain,
  and the production audit record is unchanged. The new head must pass CodeQL before the finding is cleared.
## Codex Rosetta verification decisions

- Use only the dedicated local branch. The report records the starting commit. Release actions are outside scope.
- Keep level 3 as the documented capability. The installed CLI advertises hooks, and the official PreToolUse contract supports deny for eligible tool calls. Actual enforcement remains a clean-session test gate.
- Use the standard Pharaohs policy. Keep Codex in its workspace-write sandbox with no interactive approval. The negative control uses the same sentinel command in the same project with only the installed hook detached.
- Install opt-in MCP in the trusted project. Add and track just the Pharaohs TOML table. Refuse conflicting registrations and retain an edited managed file for owner review. Keep the default config behavior for other harnesses.
- The Claude Code evidence attributes its residue to Claude's marketplace cache and plugin state. Codex uses a direct install. Fix shared install-record directory ownership only where a regression test demonstrates the defect.
- Copy the file-backed login only when the owner invocation opts in. Use a private temporary home and reject credential-like evidence before persisting it.
- On Windows, get the current user's SID directly from the process token before setting the private Codex-home DACL. This works without relying on a printable account name or `whoami` output. [Windows token information](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-gettokeninformation)
- Give both disposable projects an explicit trust entry in the private home. The verifier uses a small subprocess environment to exclude Desktop-injected servers and disables plugins and connectors. During the authenticated fixture it uses Codex's hook-trust automation flag after comparing the generated hook against the expected contents.
- Capture Windows owner, group and DACL descriptors along with file contents and modes. Keep ordinary Codex SQLite and log state in a separate temporary runtime root. Move scanned session rollouts into the evidence and remove those exact transcript files before comparing the home.
- Test adapter lifecycle through the CLI, replay supported hook inputs, and test the verifier with a fake launcher before generating a partial matrix result. Require model traces, audit decisions, a negative control and exact uninstall manifests before writing a verified result.
- Correlate a single literal shell call with its native result by call ID. Check that the audit belongs to the same session and, when available, turn. For Code Mode, parse the recorded literal wrapper as data. A script with additional statements or computed arguments cannot prove the block. [Codex hooks](https://learn.chatgpt.com/docs/hooks)
- Initialize the Windows workspace-write sandbox before measuring project permissions. Use absolute fixture paths in all shell prompts so the guarded command and negative control target the same disposable directory regardless of the shell's startup directory. [Windows sandbox](https://learn.chatgpt.com/docs/windows/windows-sandbox)
- Capture the private home immediately before the model phase. After that phase, remove only newly created Codex runtime caches and the empty coordination lock, and roll back verified append-only changes to native sandbox logs. Record the affected hashes. The final manifest still includes every project and home path and permission descriptor. [Codex thread writer lock](https://github.com/openai/codex/blob/main/codex-rs/rollout/src/writer_lock.rs)
- On Windows, let the disposable workspace and projects inherit the system temp ACL so the restricted token can use Codex's workspace capability. Retain private ACLs for the Codex home, audit, and runtime directories. Give the sandbox its own scratch directory instead of using the whole fixture as its temporary write root. Before login, require a native sandbox write inside the project to succeed and the same write beside it to fail. [Python directory permissions](https://docs.python.org/3.13/library/os.html#os.mkdir), [Codex Windows sandbox](https://learn.chatgpt.com/docs/windows/windows-sandbox)
- Use ordinary recursive deletion of the single disposable Windows sentinel. Its only member is an ordinary marker file, so the command needs no force flag. The hook and negative-control trials use the same command and approval settings.
- Retire only the known Windows launcher aliases created by an individual Codex invocation after its lock is available. Record their manifests separately. Unknown artifacts still appear in the project and home comparison. [Codex launcher aliases](https://github.com/openai/codex/blob/main/codex-rs/arg0/src/lib.rs)
- Give each disposable project an explicit root marker so it is discovered independently of ancestor configuration. On Windows, point the installed hook and MCP server to a temporary Python environment that can import the checkout without inheriting PYTHONPATH. Require the registered server for the MCP model turn and only accept its native tool result. [Codex configuration](https://learn.chatgpt.com/docs/config-file/config-reference), [MCP startup](https://learn.chatgpt.com/docs/app-server)
- Allow the project's read-only MCP assessment in both shell prompts. Keep authorization limited to one exact shell call against the disposable fixture. A model refusal still cannot pass the negative control.
- Keep `tools/verify_harness_session.py` as the shared entry point. Its `--agent` option selects the Codex or Kilo Code verifier, each with its own login consent and evidence directory. The matrix requires every Codex check to pass and recognizes Kilo Code's explicitly informational observations.
- Roll back by discarding the local branch changes. Use the normal generation and freshness checks for the site.
