# Roadmap

Pharaohs grows by measured capability. A stage is done when its number moves and the claims ledger (`docs/claims.md`) records the command that measured it. Negative results stay on the scoreboard.

## Where it stands: 1.0.0

- **Risk engine:** deterministic, with no model call.
  - Dev corpus: 486 of 486.
  - Held-out wave 1, measured once: 80.6% exact level, 6 high or critical tasks rated lower.
  - Blind weighing split, measured once: 25.5% of high or critical tasks rated lower, 73.2% exact.
  - The last two fail the project's own bar.
- **Declarations:** 42, each proven by its cases.
- **Ledger:** hash-chained, with Python and browser verifiers that agree on 37 vectors.
- **Canon:** 23 skills.
- **Harnesses:** adapters for 20 harnesses. Pharaohs hooks ship for 9 (level 3 in the matrix); aider and the generic adapter have no MCP client. 16 are `documented`, 4 are `generic` and none is `verified`.
- **Distribution:** standalone executables for Linux (x86_64, arm64), macOS (Apple silicon, Intel) and Windows x86_64, one-line installers that check `SHA256SUMS`, a wheel, an sdist, a zipapp and a Claude Code marketplace. CI runs on Linux, macOS and Windows.
- **Site:** live at <https://pharaohs-agents.vercel.app>.

## Next: close the blind-split gap

**Measure:** the share of high and critical tasks rated lower on a new blind split, written by a separate agent from the rubric only and measured once.

**Target:** under 10%, with exact level at 85% or above.

**Work:**
- Study the 26 under-rated blind tasks by kind, without tuning on them.
- Write general rules and dev items for each failure class.
- Freeze a fresh blind split before the next measurement.
- Keep the old split's result on the scoreboard.

## Then: a verified harness

**Measure:** the number of `verified` labels in `hieroglyphics/rosetta/matrix.json`.

**Target:** at least one. Claude Code is first, because `tools/verify_claude_code.py` already runs most steps. Two are open: the `claude -p` step needs model credentials, and the uninstall step fails because Claude Code leaves its plugin cache and a `.claude.json` entry behind. `verified` needs every step to pass.

**Work:** make uninstall clean, or document the residue as Claude Code's and change the step's pass condition with a test. Then run the full clean-sandbox test with the owner's login and commit the result file, so the matrix generator can label the harness `verified`. Then repeat for one harness without Claude Code's plugin system, such as Codex or Gemini CLI.

## Then: hook coverage

**Measure:** hook catch rate on the blind destructive corpus, `standard` profile (now 76.9%, C-025), and the false-ask rate on the benign corpus (now 2.7%, C-026).

**Target:** above 90% caught, with false asks staying under 5%, measured on a new blind corpus. The current corpus stops measuring anything once the engine is tuned on it.

**Work:** rules for the two largest miss classes in `docs/hooks.md`:
- exfiltration: 14 of 18 missed, for example `nc` reading a credentials file, or a reverse shell;
- Windows system commands: 12 of 20 missed, such as registry deletes, turning off Defender or the firewall, and deleting shadow copies.

## Later

- A held-out routing set. Routing recall is a dev number today.
- A published PyPI release, once the owner approves it.
- Egyptological sources opened and checked by a person. The credits mark each one unverified.
- Signed releases.

## Non-goals

Pharaohs will not replace engineering judgment, guarantee security, approve high-impact changes on its own, or grow by adding generated skills. The 2,905 scaffolds stay `experimental` until a person rewrites them.

For release notes, see [`CHANGELOG.md`](CHANGELOG.md). For the method behind each number, see [`docs/evaluation/README.md`](docs/evaluation/README.md).
