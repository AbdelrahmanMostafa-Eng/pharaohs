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
- **Latest full-suite revision:** 868 tests passed with 6 platform skips on the runner before the separate
  evidence-commit provenance fix; all 10 focused Copilot verifier tests passed after that fix. The full suite
  was not rerun after the provenance-only change. The measured C-002 count and generated site data were refreshed.
