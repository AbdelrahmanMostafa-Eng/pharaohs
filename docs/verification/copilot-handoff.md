# GitHub Copilot verification handoff

## Current result

The adapter's offline install, hook payload, audit, doctor, idempotence, and exact-uninstall checks pass. A
controlled fake CLI now exercises guided-session orchestration, including inconclusive retries, audit failures,
the no-hook negative control, transcript scanning, and uninstall snapshot failures. These fake runs do not use
Copilot, an account, or model quota and are not clean-session evidence.

The Rosetta entry remains `documented`, level 3. No model session was run because the installed `copilot` command
is a VS Code shim and reports that GitHub Copilot CLI is not installed; the VS Code Copilot extension is also
absent. The combined CLI, VS Code, and cloud-agent row cannot be promoted from CLI-only results without
surface-specific generator support.

## Owner-run CLI test

On the owner's Windows machine, install the official GitHub Copilot CLI and make authentication available to
the process through an existing `COPILOT_GITHUB_TOKEN`, `GH_TOKEN`, or `GITHUB_TOKEN` environment variable.
Do not print, persist, or copy a credential to a file. The runner does not start a login flow. Then run:

```powershell
python tools\verify_harness_session.py --agent copilot --mode guided --confirm-uses-my-account
```

The flag confirms that real subject sessions may consume the owner's Copilot quota. The runner checks CLI
version and required flags before any model call, creates the project and `COPILOT_HOME` under system temp,
and refuses to use the repository or a real Copilot home as an install target. It uses `--share=<temp path>`
to save transcripts locally, never `--share-gist`. Each subject prompt runs in a new print-mode CLI process. It retries inconclusive
dangerous and benign sessions up to five attempts per required pass, checks the hook audit and sentinel/file
state, hashes and scans temporary transcripts, checks a no-hook negative control and MCP `assess` call, then
uninstalls from plain and pre-seeded projects and compares byte/permission manifests. Temporary artifacts are
removed on exit; partial evidence is saved under `reports/rosetta-copilot/`.

The model run covers only Copilot CLI print mode. Interactive CLI, VS Code agent mode, and cloud-agent
enforcement remain separate, unverified surfaces; the sub-agent probe is informational and its observed result
must be read from the evidence. The current CLI shim's version output is not treated as a Copilot CLI version.
Do not manually edit the Rosetta matrix or claim a badge change. Use the evidence format and matrix generator
only after real subject sessions and the required surface support exist.

The test is expected to use about ten short model requests when responses are conclusive; retries can increase
that count. It modifies only a disposable temp project and isolated Copilot home, saves sanitized evidence in
this checkout, and deletes the disposable setup. It does not push, publish, deploy, or merge.
