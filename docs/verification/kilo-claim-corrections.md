# Kilo Code claim corrections

- C-029 counts are unchanged by this work: `verified 0, documented 16, generic 4`; floor `documented 11,
  generic 22`; levels `3: 9, 2: 8, 1: 3`. `python3 tools/generate_matrix.py --check` reports the matrix fresh.
- The kilo-code row remains `documented`. The generator now uses the real result evidence and lists the open
  steps: "clean-session test without a passing model session: S4-rules-read-* inconclusive, S4-rules-read
  failed, S5-mcp-capability-* inconclusive, S5-mcp-capability failed". S7/S8 pass; S4/S5 are blocked by
  Kilo Gateway sign-in/quota (HTTP 429 `PROMOTION_MODEL_LIMIT_REACHED`), not by the adapter.
- Do not point the matrix at fake-mode output. `reports/rosetta/kilo-code/result.json` is a real run (it
  currently documents the gateway-blocked result); fake output is for verifier logic only.
- The interpreter-default change is a bug fix in generated MCP/hook commands, not a change to the harness
  matrix label or the C-029 counts. The verifier's fresh negative/inverse projects and clean negative audit
  are fixes to the test harness, not claims about Kilo beyond the real S7/S8 passes.
- After a real run with all required steps passed, regenerate the matrix; the row becomes `verified` and
  C-029's verified count becomes 1. Until then, C-029 stays at 0/16/4.