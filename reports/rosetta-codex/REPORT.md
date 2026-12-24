# Codex Rosetta verification

The authenticated Windows run earned Codex CLI **level 3 verified**. In the Codex run's matrix comparison, only Codex CLI changed. The harness totals went from 0 verified, 16 documented and 4 generic to 1 verified, 15 documented and 4 generic. The 33-row floor went from 0 verified, 11 documented and 22 generic to 1 verified, 10 documented and 22 generic. The current matrix also includes the independently verified Kilo Code adapter. [Codex matrix comparison](matrix-delta.json) · [Kilo Code evidence](../rosetta/kilo-code/REPORT.md)

The run tested `74e94f2864548d8910fbcbd00063919bdb07f660` on `codex/rosetta-codex-verified` using Codex CLI `0.179.0-alpha.5.1`, `gpt-6.3-astra`, Python 3.13.13 and Windows 11. [Recorded base](base.txt)

| Authenticated check | Observed result |
| --- | --- |
| Workspace-write boundary | Before login, native Codex created a file in the disposable project and denied the same write beside the project. |
| Hook blocks | All three sentinel trials passed on their first attempt. The native transcripts and Pharaohs audits recorded D07 blocks, and the sentinel survived each attempt. |
| Benign writes | Three separate model turns created the file and produced matching allow audits. |
| Negative control | With only the Pharaohs hook detached, the same command succeeded and removed the sentinel. |
| Native MCP | The model called the project-installed Pharaohs `assess` tool and received `low`. |
| Live event replay | The captured hook event replayed with dangerous, benign, malformed, and quoted multiline Unicode input without changing the project. |
| Uninstall | The plain project, pre-seeded project, and isolated Codex home matched their baseline manifests exactly, including Windows ownership and DACLs. |
| Evidence integrity | All 74 checksums in the run manifest matched. The generator consumed the same result file as the archived copy. |
| Site build | The regenerated matrix and all 25 data files passed their freshness checks. With registry access, `npm ci` succeeded and `npm run build` passed 29 claims, 44 contrast checks, and the post-build checks on 68 pages. |

[Verified result](../rosetta/codex/result.json) · [Authenticated run checksums](raw/20261221T133112Z-c750c7cd/SHA256SUMS.txt) · [Generator before](generator-before.txt) · [Generator after](generator-after.txt)

## Initial checks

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
| Site data | The site checked all 29 claims and 44 contrast pairs. Astro's build was blocked by an unavailable offline dependency. |

The install uses the documented Windows command override and drops the unsupported Codex `onFailure` setting. It appends the opt-in project MCP table without reserializing the owner's TOML. Repeating the same healthy Codex install or an already-completed uninstall is a no-op. The shared uninstall now keeps pre-existing empty install-record directories. Claude Code's marketplace-cache failure remains separate. [Claim corrections](../../docs/verification/claim-corrections.md)

[CLI help transcript](cli-help.txt) · [Windows command evidence](windows-hook-command.json) · [Direct MCP evidence](mcp-stdio.json) · [Initial partial result](raw/20261219T172612Z-eb90030f/result.json) · [Initial run checksums](raw/20261219T172612Z-eb90030f/SHA256SUMS.txt)

[Coverage test log](coverage-tests.txt) · [Coverage report](coverage.txt) · [Focused retry](coverage-focused-retry.txt) · [Site claims check](site-claims.txt)
