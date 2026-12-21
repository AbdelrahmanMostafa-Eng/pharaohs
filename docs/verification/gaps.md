# Codex verification gaps

- The authenticated run used Windows and Codex CLI `0.179.0-alpha.5.1`. The comparable authenticated lifecycle on macOS and Linux remains unverified. [Verification report](../../reports/rosetta-codex/REPORT.md)
- Codex's native rollout format is version-sensitive. The verifier correlates both direct shell calls and literal Code Mode calls with their native result and the matching Pharaohs audit event. A missing or differently formatted record fails the gate.
- The full Windows coverage run collected 797 tests, recorded four failures and six skips, and measured 96% core coverage. The scanner fixture passed on retry with Git discovery bounded to the disposable test root. The three policy timing assertions still exceeded their 3-second thresholds under coverage on retry. The thresholds remain in force. [Full test log](../../reports/rosetta-codex/coverage-tests.txt), [Focused retry](../../reports/rosetta-codex/coverage-focused-retry.txt)
