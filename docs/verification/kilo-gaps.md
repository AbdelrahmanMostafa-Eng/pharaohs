# Kilo Code gaps

- The latest real clean-session run passed S4/S5: three fresh sessions named the installed rule declarations
  and three called `assess` over MCP. Earlier attempts hit Kilo Gateway HTTP 429
  `PROMOTION_MODEL_LIMIT_REACHED`; the rerun with quota available succeeded. The row is `verified`.
- The model calling `assess` is confirmed by the passing real S5. `kilo mcp list` and S2-mcp-server-loaded
  prove the server connects; S7 proves the negative control; S8 proves the exact inverse on fresh projects.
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