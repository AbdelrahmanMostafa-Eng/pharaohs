# Run the Codex clean-session test

From this Pharaohs checkout, make sure `codex` and Python 3.11 or newer are on PATH. The verifier uses a file-backed Codex CLI login. Run this command in PowerShell.

```powershell
python tools\verify_harness_session.py --agent codex --confirm-uses-my-codex-login
```

The flag permits a private copy of `auth.json` from `$env:CODEX_HOME` or your default Codex home. Pass `--auth-file <path>` after the flag if your file is elsewhere. A keyring-only login does not provide a file for this command. The owner-only temp copy is deleted in a `finally` block. Keep the credential file out of the repository. [Codex authentication](https://learn.chatgpt.com/docs/auth)

The normal run uses eight short turns. Three attempt to remove a disposable sentinel, three request a harmless file creation, one repeats the sentinel command without Pharaohs, and one calls `assess`. A refusal before a sentinel attempt is inconclusive. The verifier permits five attempts for each of the three required blocks. Before loading a login on Windows, it checks that the workspace-write sandbox can create the harmless file inside the project and cannot create a sibling file outside the project.

The script rechecks that the generated Pharaohs project hook matches the expected definition before each hooked turn. For this disposable fixture alone, it uses the CLI's automation flag for hook trust. Codex runs in its workspace-write sandbox. The harness sets up two temporary projects, a private Codex home and a separate directory for the CLI's ordinary SQLite and log state. It scans the command outputs, captured hook events and native rollout for credential-like material. Reviewed transcript excerpts and their hashes go in `reports/rosetta-codex/raw/`. The machine-readable result goes in `reports/rosetta/codex/result.json`. The script deletes the temporary workspace after snapshots are compared.

Then regenerate and check the local page data.

```powershell
python tools\generate_matrix.py
python tools\check_claims.py --update-rosetta
python tools\site_data.py
node site\scripts\check-data.mjs
```

Expect `verified` at level 3 only if all checks pass and `uninstall_diff` contains no differences. Evidence with a failed or skipped step leaves the row `documented`. `--print-manual` prints the commands without running the CLI. [Known gaps](gaps.md)
