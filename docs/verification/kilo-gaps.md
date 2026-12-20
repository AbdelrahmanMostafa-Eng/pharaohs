# Kilo Code gaps

- Real S4/S5 were attempted but are blocked by Kilo Gateway sign-in/quota: HTTP 429
  `PROMOTION_MODEL_LIMIT_REACHED` ("Sign up for free to continue..."; the CLI says run
  `kilo auth login`). The first real attempt passed S4/S5; later attempts hit the free-model limit. The
  builder cannot sign in or add quota; the owner must run `kilo auth login` and provide quota.
- The model calling `assess` is therefore not confirmed by a passing real session. `kilo mcp list` and
  S2-mcp-server-loaded prove the server connects; S7 proves the negative control; S8 proves the exact
  inverse on fresh projects. The model's tool choice in S4/S5 is unverified until the gateway is available.
- S7/S8 now pass on the latest real run: S7 uses a fresh negative project and a global config without the
  pharaohs block; S8 uses fresh plain/seeded projects because real sessions can leave Kilo-owned edits in
  the session project (the S8b cleanup step records that diff as informational).
- The Kilo IDE (Route B) is not tested. The adapter's `.kilo/kilo.jsonc` merge and the seeded-project merge
  are covered by unit/integration tests, not by an IDE session.
- The fake launcher proves verifier logic, not Kilo behavior. Its all-pass result is not matrix evidence.
- A user who manually writes `python3` in a Kilo config can still hit the Microsoft Store stub. Generated
  configs and the verifier use the running interpreter; the docs should be read that way.
- The bundled CLI path and the owner's sign-in state are machine-specific. The handoff command uses the
  temporary CLI path that was available for this test.