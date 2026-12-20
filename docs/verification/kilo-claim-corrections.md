# Kilo Code claim corrections

- C-029 counts after the verified Kilo run: `verified 1, documented 15, generic 4`; floor `documented 11, generic 22`; levels `3: 9, 2: 8, 1: 3`. `python3 tools/generate_matrix.py --check` reports the matrix fresh.
- The kilo-code row is `verified`. The generator uses the real result evidence and the reason is "every clean-session step passed". The real run passed S0-S9 (S6 and S8b are informational and never decide pass/fail). Earlier attempts hit Kilo Gateway HTTP 429 `PROMOTION_MODEL_LIMIT_REACHED`; the rerun with quota available passed S4/S5, so the gateway is not an adapter blocker.
- Do not point the matrix at fake-mode output. `reports/rosetta/kilo-code/result.json` is a real verified run; fake output is for verifier logic only.
- The interpreter-default change is a bug fix in generated MCP/hook commands, not a change to the harness matrix label or the C-029 counts. The verifier's fresh negative/inverse projects and clean negative audit are fixes to the test harness, not claims about Kilo beyond the real all-steps pass.
- The row flipped through the generator after the real run; no matrix entry was hand-edited.