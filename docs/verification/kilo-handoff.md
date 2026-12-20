# Kilo Code handoff

## What is ready

- The Kilo CLI MCP connection is fixed and confirmed: with the isolated global config containing the
  generated block, `kilo mcp list` shows `PASS: pharaohs connected` and
  `C:\Python314\python.exe -m pharaohs mcp`.
- The fake verifier passes every required step; the relevant test suite is 74 passed, 2 skipped.
- The latest real run passed S2/S3/S7/S8 but S4/S5 were blocked by Kilo Gateway sign-in/quota
  (HTTP 429 `PROMOTION_MODEL_LIMIT_REACHED`). The row stays `documented` with the real result evidence.

## Unblock the real run

The account needs to sign in to Kilo Gateway and have quota. The verifier does not sign in:

```powershell
kilo auth login
```

Then rerun the real clean-session test from the repository root:

```powershell
python tools/verify_harness_session.py --agent kilo-code --mode real `
  --confirm-uses-my-account `
  --kilo "$env:TEMP\kilo-probe-25545ed4\kilocode.kilo-code-7.10.0-win32-x64\bin\kilo.exe" `
  --out reports/rosetta/kilo-code
```

- The verifier refuses real mode without `--confirm-uses-my-account`.
- It writes `reports/rosetta/kilo-code/result.json`, the audit log, the manifest, and `REPORT.md`.
- If all required steps pass, regenerate the matrix and it becomes `verified`:
  `python tools/generate_matrix.py` then `python tools/generate_matrix.py --check`.
- If the gateway still returns 429 or the free-model limit, wait for quota/sign-in and rerun; do not treat
  the gateway error as an adapter failure. The S7/S8 and MCP fixes are already validated.
- Never replace `reports/rosetta/kilo-code/result.json` with fake-mode output.