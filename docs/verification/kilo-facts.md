# Kilo Code facts and evidence

## Version and paths

- Kilo Code extension/CLI: `kilocode.kilo-code` 7.10.0.
- Bundled CLI used by the verifier:
  `C:\Users\abdel\AppData\Local\Temp\kilo-probe-25545ed4\kilocode.kilo-code-7.10.0-win32-x64\bin\kilo.exe`
- `kilo --version` prints `7.10.0`.

## Where Kilo reads MCP servers

- `kilo mcp add` wrote the server to the global config `C:\Users\abdel\.config\kilo\kilo.jsonc`, not to the
  project's `.kilo/kilo.jsonc`.
- With only the project `.kilo/kilo.jsonc` containing the pharaohs block, `kilo mcp list` printed
  `No MCP servers configured`.
- With the same block in the isolated global config, `kilo mcp list` printed:
  - `PASS: pharaohs connected`
  - `C:\Python314\python.exe -m pharaohs mcp`
  - `1 server(s)`
- Therefore the headless Kilo CLI reads MCP servers from the global config (or `$KILO_CONFIG`), while the
  adapter's project `.kilo/kilo.jsonc` is the IDE/project scope. The verifier writes the generated block into
  the isolated global config so the CLI test uses the same registration.

## The earlier connection failure

- The generated MCP command used `python3`.
- On this Windows machine, `python3` resolves to the Microsoft Store app-execution stub, not a real Python:
  running `python3 -m pharaohs` prints "Python was not found; run without arguments to install from the
  Microsoft Store".
- The MCP server therefore could not start; Kilo reported `MCP error -32000: Connection closed`.
- `C:\Python314\python.exe` imports Pharaohs and starts the server.

## Fix

- `pharaohs/adapters/mcp_files.py` and `pharaohs/adapters/hook_files.py` now default to
  `sys.executable` instead of the literal `python3`.
- The `mcp-config` and `hook-config` commands default `--python` to those values; `--python` still overrides.
- `tools/verify_harness_session.py` writes the isolated global Kilo config from
  `mcp_files.configs("kilo-code", python=sys.executable)`.
- Tests in `tests/test_mcp_files.py` assert the default is the running interpreter and that it can import
  Pharaohs and `pharaohs.hooks`.

## Real-run status

The latest real run (`reports/rosetta/kilo-code/result.json`, mode `real`, commit `cf8a148`) passed every
required step:

- S0 preflight, S2 install/files accepted, Kilo config accepted, MCP server loaded (`PASS: pharaohs connected`).
- S3 doctor.
- S4 rules read: three fresh sessions named declaration IDs that exist only in the installed rules file.
- S5 MCP capability: three fresh sessions called `assess` with the sentinel task text.
- S7 negative control (zero assess calls with a fresh project and a global config without the block).
- S8 exact-inverse uninstall on fresh plain and seeded projects.
- S9 evidence.

S6 (unprompted behavior) and S8b (session-project cleanup) are informational; they do not decide pass/fail.
The matrix row is `verified`, with the real result as evidence and the reason "every clean-session step
passed". The fake verifier also passes every required step; the full suite is 804 tests with 6 skipped on
this Windows root. Earlier real attempts hit Kilo Gateway HTTP 429 `PROMOTION_MODEL_LIMIT_REACHED`; the
rerun with quota available passed S4/S5. That is an account/gateway rate limit, not an adapter failure.