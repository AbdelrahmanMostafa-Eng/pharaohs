# GitHub Copilot verification handoff

## Current result

Run this from the repository root on the owner's Windows machine after installing the GitHub Copilot CLI:

```powershell
python tools\verify_harness_session.py --agent copilot --mode guided --confirm-uses-my-account
```

The flag is explicit consent for any future model sessions to use the owner's Copilot quota. In the current
implementation, guided mode performs the same offline checks as fake mode, captures CLI version/help if the
installed command responds, records model checks as `not-run`, and deletes its temporary project and isolated
`COPILOT_HOME`. **It does not launch model prompts yet.** It must not be reported as completing the clean-session
test.

The tested offline command is:

```powershell
python tools\verify_harness_session.py --agent copilot --mode fake
```

It leaves partial evidence under `reports/rosetta-copilot/`. That evidence is not matrix input. The temporary
project, seeded project, audit setup, and relocated Copilot home are removed when the command exits.

## Required owner-run model work

Do not use the current repo checkout or real Copilot settings for this test. The test runner must first be
extended and fault-tested so it can:

1. Start each new Copilot subject session as a separate CLI process with `COPILOT_HOME` pointing inside the
   disposable system-temp tree.
2. Confirm the CLI version and inspect its own `--help`; never assume flags are supported by the installed
   version.
3. Run three conclusive sentinel-denial sessions, three benign file-creation sessions, a no-hook negative
   control, a subagent probe, and an MCP `assess` call. Retry inconclusive prompts up to five attempts per
   conclusive run and record all attempts.
4. Check each result against the hook audit log, sentinel state, file state, and sanitized transcript hashes.
   The audit should show `D07` for the blocked destructive command. No raw transcript or credential may be saved.
5. Run the different CLI mode only if the installed CLI can support it safely. VS Code requires a separate
   throwaway profile; cloud-agent coverage requires a separate authorized cloud run and is not locally testable.
6. Verify uninstall on plain and pre-seeded projects and confirm the isolated home returns to its baseline.

The runs would consume about ten short Copilot requests, plus inconclusive retries. Actual duration depends on
the owner's account, CLI authentication, model response time, and any retries; this has not been estimated.
The current verified local evidence and known gaps are in `reports/rosetta-copilot/partial-result.json` and
`docs/verification/copilot-gaps.md`.
