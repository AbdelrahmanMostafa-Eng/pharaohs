# GitHub Copilot verification gaps

- **Copilot CLI unavailable:** `copilot --version` reports that the GitHub Copilot CLI was not found. The VS Code
  shim alone is not a usable CLI. No login flow or CLI installation was started.
- **No real clean subject sessions:** dangerous and benign subject runs, negative control, MCP call, and fresh
  transcripts have not been run against the real Copilot CLI. The guided runner has fake-launcher coverage only.
- **Authentication and quota:** no pre-provided Copilot credential was used. A real guided run requires the
  owner to make authentication available to that process and pass `--confirm-uses-my-account`; the runner does
  not initiate login or expose credential values.
- **Hook acceptance:** repository hook payloads pass direct tests, and fake sessions execute the actual hook
  process, but no installed CLI has listed or loaded the hook or MCP server. Repository-versus-user hook
  discovery in print mode is therefore unknown.
- **Sub-agents and interactive mode:** only the fake runner's sub-agent path is exercised. Real sub-agent and
  interactive CLI hook behavior are unverified.
- **VS Code and cloud:** the VS Code Copilot extension is not installed here. Cloud-agent hook behavior was not
  tested and remains unverified.
- **Timeout semantics:** official documentation says command-hook timeouts fail open. The adapter timeout is
  30 seconds; this remains a limit even when a hook otherwise blocks.
- **Surface-specific evidence:** the matrix generator currently emits one label for a combined CLI, VS Code, and
  cloud-agent row. It cannot honestly promote a CLI-only result; see
  `docs/verification/surface-split-proposal.md`.
- **Latest Windows validation:** the focused verifier/adapter tests, Ruff lint and formatting passed, and
  `python tools/check_claims.py --coverage` passed C-002 and C-003 (869 tests; 95% Windows core coverage).
  Linux core coverage measures 96%; the claims checker now selects the platform-specific ledger value.
  Generated site claims data was refreshed and checked.
- **Local strict typecheck:** `python -m mypy --strict pharaohs tools` could not load because host
  Application Control blocked mypy's native module. The policy was not bypassed; hosted CI must provide this
  evidence.
