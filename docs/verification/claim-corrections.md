# Codex Rosetta claim corrections

| Before | Corrected | Evidence |
| --- | --- | --- |
| Codex `onFailure: "block"` was said to block calls if the hook could not start. | The registration uses documented Codex fields. Explicit deny can block supported calls. Launch errors and timeouts can let calls through. | [Codex hooks](https://learn.chatgpt.com/docs/hooks) |
| Codex MCP setup required a manual edit and manual removal. | The opt-in install appends its project TOML table. Uninstall restores the original bytes and preserves the file's permissions in the exercised lifecycle. | [Partial result](../../reports/rosetta/codex/result.json) |
| Level 3 `documented` with no clean-session test. | Level 3 `documented` after the real CLI accepted the MCP config, doctor passed, the documented hook payloads replayed, and both uninstalls matched baseline. The blocking and MCP round trip still need an authenticated model. | [Generated Rosetta row](../../hieroglyphics/rosetta/matrix.json) |

C-025 measures Pharaohs' blind hook corpus, independently of any Codex model run. The measured catch rates remain 26.9%, 76.9%, and 97.7% for the minimal, standard, and strict profiles. C-029 retains 0 verified, 16 documented and 4 generic harnesses for the partial result.

C-002 now records the 797-test collection and the observed Windows coverage-run outcome. The page describes the collection size. The local run recorded four failures and six skips. The coverage gate still requires a passing suite. [Coverage test log](../../reports/rosetta-codex/coverage-tests.txt)
