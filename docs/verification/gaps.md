# Codex verification gaps

- The CLI reached its authentication check with an isolated home and no login. Live hook event capture, three blocked attempts, three benign allows, the unhooked negative control, and the model-to-MCP round trip remain pending. Until those run, the replay evidence describes the documented event contract.
- The first-party run used Windows PowerShell and Codex CLI `0.179.0-alpha.5.1`. The verifier's Python code is portable, but runtime behavior on macOS and Linux was not exercised here. The Windows CLI also warned that it skips helper aliases for temp-based Codex homes.
- Codex's native rollout format is version-sensitive. The verifier requires a correlated tool result containing Pharaohs' blocking reason. A missing or differently formatted record fails the gate.
- The Astro dependency install was unavailable offline. The local npm cache lacks at least the pinned `yocto-queue@1.2.2` tarball. The source data and claims can be checked with Node without installing the Astro dependencies.
