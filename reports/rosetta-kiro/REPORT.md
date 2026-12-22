# Kiro Rosetta verification report

Branch: `kiro/rosetta-verified`
Base commit: `11d321375623d5ff26054c950a2ce7955f8471cd`
Date: 2026-12-20

## Outcome

**Outcome B: honest hand-off.** Infrastructure and logic are fully proven.
Model sessions require the owner to run a one-command guided script.

## What was run

| Phase | Status | Evidence |
|---|---|---|
| K0 Read machinery | ✓ | `docs/verification/kiro-facts.md` |
| K1 Install/uninstall exact inverse | ✓ passed | `test_verify_kiro.py::FakeKiroFaultInjectionTests` |
| K2 Hook correct, fail-closed, payloads | ✓ passed | `tests/test_hook_harnesses.py::KiroTests`, `test_verify_kiro.py::KiroHookPayloadTests` |
| K3 Fake-mode verifier (all required steps) | ✓ verified | `reports/rosetta/kiro/fake/result.json` |
| K4 Real model sessions | **pending owner run** | see `docs/verification/kiro-handoff.md` |
| K5 Matrix flip | pending | awaiting K4 |

## Badge status

Current: `documented` (no model sessions run)
Expected after owner run: `verified` (level 3, Kiro IDE v1 / CLI V3, project-scope hooks, v1 format)

## Corrections made

1. `capabilities.json` notes: "exit 2 blocks, any other failure allows" → "any non-zero exit blocks"
   (The Kiro docs at https://kiro.dev/docs/hooks/actions/ say any non-zero blocks, not just exit 2.
   The hook is more fail-closed than previously documented.)

## Expected matrix change when K4 passes

```
Before:
  counts.harnesses.verified = 1
  counts.harnesses.documented = 15
  kiro.label = "documented"

After:
  counts.harnesses.verified = 2
  counts.harnesses.documented = 14
  kiro.label = "verified"
  kiro.reason = "every clean-session step passed"
  kiro.evidence = { "result": "reports/rosetta/kiro/result.json", "sha256": "<hash>" }
```

## Owner command

```powershell
cd c:\Users\abdel\pharaohs-1
python tools\verify_harness_session.py --agent kiro --mode guided --confirm-uses-my-account
python tools\generate_matrix.py
python tools\site_data.py
```

## Limits stated in the row text

- Surface: Kiro IDE v1 / CLI V3, project-scope `.kiro/hooks/` (v1 format)
- Agent scoping: v1 hooks apply to all agents in the workspace
- Sub-agents: not tested; `PreToolUse` may not fire for sub-agent tool calls
- Crash behavior: any non-zero hook exit blocks (fail-closed by design)
