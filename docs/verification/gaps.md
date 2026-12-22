# GitHub Copilot verification gaps

- **Copilot CLI unavailable:** `copilot --version` reports that the GitHub Copilot CLI was not found. The VS Code
  shim alone is not a usable CLI.
- **No clean subject sessions:** three dangerous runs, three benign runs, negative control, MCP call, and fresh
  session transcripts were not run. Print-mode and interactive-mode hook discovery are untested.
- **Sub-agents:** behavior is not runtime-tested. Cloud-agent pre-tool enforcement is not tested.
- **Copilot acceptance:** the verifier confirms the generated repository hook and MCP files exist, but cannot ask
  a real CLI to list or load them. The VS Code extension was not installed.
- **User-scope fallback:** there is no automatic user-level hook fallback in this change. Add one only after a CLI
  runtime probe demonstrates repository hooks are missed in the selected mode; keep it under the isolated
  `COPILOT_HOME`.
- **Timeout semantics:** official documentation says command-hook timeout is fail-open. The adapter timeout is
  30 seconds, but a slow or hung hook is still a known limit that cannot be converted into a deny by the hook.
- **Guided-runner limitation:** `--mode guided` currently runs offline checks and captures CLI version/help when
  available, but does not launch model prompts or perform the negative-control/MCP model sessions. The named
  model steps remain `not-run`; this command is not a completion of the clean-session test.
- **Fake-launcher coverage:** the offline verifier has unit checks for manifest diffs, audit validation, and
  isolation, but does not implement the requested fake Copilot launcher, retry/inconclusive simulation, or
  per-check fault injection through an end-to-end fake session.
- **Cloud portability:** Copilot cloud honors only `bash`/`command`, whereas the registration's Bash field embeds
  the Python interpreter path selected at install time. No cloud environment validated that interpreter path.
