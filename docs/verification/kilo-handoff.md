# Kilo Code handoff

## What is ready

- The Kilo CLI MCP connection is fixed and confirmed: with the isolated global config containing the
  generated block, `kilo mcp list` shows `PASS: pharaohs connected` and
  `C:\Python314\python.exe -m pharaohs mcp`.
- The real clean-session verifier passes every required step; the matrix row is `verified` with
  `reports/rosetta/kilo-code/result.json` as evidence. The fake verifier also passes; the full suite is
  804 tests with 6 skipped on this Windows root.

## Rerun the real check

The current evidence is a verified real run. To reproduce it after a clean checkout, sign in to Kilo
Gateway and ensure quota, then rerun from the repository root:

```powershell
python tools/verify_harness_session.py --agent kilo-code --mode real `
  --confirm-uses-my-account `
  --kilo "$env:TEMP\kilo-probe-25545ed4\kilocode.kilo-code-7.10.0-win32-x64\bin\kilo.exe" `
  --out reports/rosetta/kilo-code
```

- The verifier refuses real mode without `--confirm-uses-my-account`.
- It writes `reports/rosetta/kilo-code/result.json`, the audit log, the manifest, and `REPORT.md`.
- If all required steps pass, regenerate the matrix: `python tools/generate_matrix.py` then
  `python tools/generate_matrix.py --check`. The row stays `verified`; a gateway 429 would make it
  `documented` with the open steps listed.
- Never replace `reports/rosetta/kilo-code/result.json` with fake-mode output.