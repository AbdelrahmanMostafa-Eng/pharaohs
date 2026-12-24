# Rosetta claim corrections

## GitHub Copilot claim corrections

No Rosetta capability or level claim was changed. The available evidence verifies Pharaohs' local adapter
behavior, not a Copilot model session. The matrix row therefore remains `documented`, level 3, and its existing
generated reason remains accurate: no clean-session test has passed.

The generated matrix and harness checklist were not edited by hand. No passing evidence was placed at
`reports/rosetta/copilot/result.json`, so the generator has no basis to flip the badge.

One implementation limit is documented separately: Copilot's official reference says command-hook timeouts fail
open. The existing level-3 wording describes the shipped pre-tool hook's ability to block when it executes; it
must not be read as a guarantee against timeouts or as proof that every listed Copilot surface loads the hook.
## Codex Rosetta claim corrections

| Before | Corrected | Evidence |
| --- | --- | --- |
| Codex `onFailure: "block"` was said to block calls if the hook could not start. | The registration uses documented Codex fields. Explicit deny can block supported calls. Launch errors and timeouts can let calls through. | [Codex hooks](https://learn.chatgpt.com/docs/hooks) |
| Codex MCP setup required a manual edit and manual removal. | The opt-in install appends its project TOML table. Uninstall restores the original bytes and preserves the file's permissions in the exercised lifecycle. | [Verified result](../../reports/rosetta/codex/result.json) |
| Level 3 `documented` with partial clean-session evidence. | Level 3 `verified` after the authenticated Windows session passed the hook, native MCP, negative-control, and exact uninstall checks. | [Generated Rosetta row](../../hieroglyphics/rosetta/matrix.json) |

C-025 measures Pharaohs' blind hook corpus, independently of any Codex model run. The measured catch rates remain 26.9%, 76.9%, and 97.7% for the minimal, standard, and strict profiles. After integrating the Codex and Kilo Code results, the generated C-029 claim records 2 verified, 14 documented and 4 generic harnesses.

The original Codex verification branch collected 797 tests. Its Windows coverage run recorded four failures and six skips. C-002 tracks the current test collection. [Original coverage test log](../../reports/rosetta-codex/coverage-tests.txt)
