# Codex Rosetta verification

The generated Codex CLI row remains **level 3 documented**. The adapter ships a pre-tool hook, and the model-session proof is pending. Only the Codex row changed. The harness totals are 0 verified, 16 documented and 4 generic before and after. The 33-row reference floor is unchanged. [Matrix comparison](matrix-delta.json)

The source checkout tested was `41054798baba481203ce49c6c4c6d62177e92c05` on `codex/rosetta-codex-verified`. The [recorded base](base.txt) came from `main`. The run used Codex CLI `0.179.0-alpha.5.1`, Python 3.13.13 and Windows 11.

| Check | Observed result |
| --- | --- |
| CLI preflight | Disposable Codex home reached the login check without authentication. The launcher recorded no model turn. |
| Real CLI install and doctor | Codex listed the Pharaohs stdio server in both the plain and pre-seeded projects. Pharaohs doctor accepted both installs. |
| Hook contract | Standard policy denied the recursive sentinel command with D07, allowed a benign command, blocked a missing command, and processed quotes, a newline and Unicode without changing the sandbox project. The replay used the documented payload shape. |
| Windows command | Four shell replays exercised the generated `commandWindows` definition in PowerShell 7 and Windows PowerShell. Both shells produced the expected deny and allow results. |
| Direct MCP smoke | The configured interpreter started the server over stdio. The server listed four tools and returned `low` from `assess`. |
| Uninstall | The full before and after manifests matched byte for byte across both projects and the isolated Codex home. The manifests include Windows ownership and DACL descriptors. |
| Verifier controls | Five fake-launcher tests passed, covering retry, exhaustion, a sandbox-only denial, a broken negative control and unexpected filesystem residue. |
| Focused suite | Seven adapter regressions, 79 hook tests and eight matrix tests passed. Pinned Ruff and mypy checks passed, and Pharaohs validation reported zero errors and warnings. |
| Full coverage run | Collected 797 tests and measured 96% core coverage. The run recorded three policy timing failures and one scanner fixture failure, with six skips. The scanner fixture passed after isolating Git discovery. The timing failures recurred. |
| Site data | The generated matrix and data passed their freshness checks. The site checked all 29 claims and 44 contrast pairs. Astro's build was blocked by an unavailable offline dependency. |
| Evidence | All 23 run artifact checksums matched. The generator consumed the same result file as the archived copy. |

The install uses the documented Windows command override and drops the unsupported Codex `onFailure` setting. It appends the opt-in project MCP table without reserializing the owner's TOML. Repeating the same healthy Codex install or an already-completed uninstall is a no-op. The shared uninstall now keeps pre-existing empty install-record directories. Claude Code's marketplace-cache failure remains separate. [Claim corrections](../../docs/verification/claim-corrections.md)

[CLI help transcript](cli-help.txt) · [Windows command evidence](windows-hook-command.json) · [Direct MCP evidence](mcp-stdio.json) · [Partial result](../rosetta/codex/result.json) · [Run checksums](raw/20261219T172612Z-eb90030f/SHA256SUMS.txt) · [Generator before](generator-before.txt) · [Generator after](generator-after.txt)

[Coverage test log](coverage-tests.txt) · [Coverage report](coverage.txt) · [Focused retry](coverage-focused-retry.txt) · [Site claims check](site-claims.txt)

The owner's next step is the authenticated run. It covers native hook-event capture, live deny and allow decisions, the negative control, and the real model's MCP call. [PowerShell handoff](../../docs/verification/codex-handoff.md)
