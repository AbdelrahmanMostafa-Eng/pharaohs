# Claude Code claim corrections

| Where | Was | Now | Evidence |
|---|---|---|---|
| Rosetta page uninstall command (`tools/generate_matrix.py`, `site/src/data/matrix.json`, `docs/harnesses.md`) | `claude plugin uninstall pharaohs@pharaohs-local`, then `claude plugin marketplace remove pharaohs-local` | `pharaohs uninstall --agent claude-code --output ../pharaohs-market`, after closing Claude Code | S11 in `reports/rosetta-claude-code/raw/20261224T094444Z-partial/`; the old commands fail S11 in `tests/test_verify_claude_code_session.py` |
| Rosetta row reason (`hieroglyphics/rosetta/matrix.json`) | "model-session not run, uninstall failed" | install, doctor, hook replay and uninstall passed without a model session; the model steps not passed yet | `reports/rosetta/claude-code/result.json` |
| `docs/hooks.md`, The plugin | the hook needs only `python3` (3.11 or newer) on the `PATH` | it runs the absolute interpreter that built the plugin, in exec form with `onFailure: block` | `tests/test_claude_code_rosetta.py` (registration and launcher tests) |
| `docs/hooks.md`, `docs/cli.md` | remove with the two `claude plugin` commands; delete the cache yourself | `pharaohs uninstall --agent claude-code --output ../pharaohs-market` removes the plugin, the marketplace, the cache, the `declinedPlugins` entry and the folder | as above |
| `docs/hooks.md` | describes `tools/verify_claude_code.py` | describes `tools/verify_harness_session.py --agent claude-code` | the old script is removed |
| `ROADMAP.md`, Rosetta target | "the uninstall step fails because Claude Code leaves its plugin cache and a `.claude.json` entry behind", and `tools/verify_claude_code.py` | the uninstall step passes; the model step is open | separate commit |
| `docs/claims.md` C-002, README | 861 tests | the count from the final full coverage run | `python tools/check_claims.py --unittest-log` |

Before these fixes, no claim said the hook fails closed or covers PowerShell, so none had to be withdrawn. The defects that made earlier evidence weaker than it looked are listed in [facts](claude-code-facts.md).
