# Install

Pharaohs runs on macOS, Linux and Windows. Pick one of the ways below; each gives you the `pharaohs` command.

## One command, no Python needed

The installer downloads a single executable from the newest [GitHub release](https://github.com/AbdelrahmanMostafa-Eng/pharaohs/releases), refuses it unless it matches the release's `SHA256SUMS`, and puts it in a folder you own. It needs no administrator rights and sends no telemetry. Read the scripts first if you like: [`install.sh`](../../site/public/install.sh) and [`install.ps1`](../../site/public/install.ps1).

On macOS or Linux:

```bash
curl -LsSf https://pharaohs-agents.vercel.app/install.sh | sh
```

It installs to `~/.local/bin` and does not edit your shell profile; it prints the line to add if that folder is not on your `PATH`.

On Windows, in PowerShell 5.1 or 7:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://pharaohs-agents.vercel.app/install.ps1 | iex"
```

It installs to `%LOCALAPPDATA%\Programs\pharaohs` and adds that folder to your user `PATH`.

Both read these environment variables:

| Variable | Meaning |
|---|---|
| `PHARAOHS_VERSION` | A release tag such as `v1.0.0`. The default is the newest release. |
| `PHARAOHS_INSTALL_DIR` | Where the executable goes. |
| `PHARAOHS_DOWNLOAD_URL` | A folder holding the release files, for a mirror or an offline copy. |
| `PHARAOHS_NO_MODIFY_PATH` | Windows only: `1` leaves your `PATH` alone. |

The executables are built for Linux x86_64 and arm64 (glibc 2.35 or newer: Ubuntu 22.04, Debian 12 and later), macOS on Apple silicon and Intel, and Windows x86_64. On any other system, use Python.

## With Python 3.11 or newer

Pharaohs has no runtime dependencies. Install it from the repository into its own environment:

```bash
pipx install git+https://github.com/AbdelrahmanMostafa-Eng/pharaohs
```

`python -m pip install git+https://github.com/AbdelrahmanMostafa-Eng/pharaohs` works as well, inside a virtual environment. Each release also carries `pharaohs.pyz`, a single file that runs anywhere Python 3.11 runs: `python pharaohs.pyz --version`.

## As a Claude Code plugin

The repository is a Claude Code marketplace. Inside Claude Code:

```text
/plugin marketplace add AbdelrahmanMostafa-Eng/pharaohs
/plugin install pharaohs@pharaohs
```

The plugin registers the risk hook, the read-only MCP tools, a slash command and the canon skills. It carries its own copy of the package, so its hook needs only `python3` (3.11 or newer) on the `PATH`. The hook blocks the tool calls it judges when it cannot run, so where Python is named `python` or `py` instead, as it often is on Windows, build a local copy pinned to your interpreter: install Pharaohs, then `pharaohs plugin --agent claude-code --output ../pharaohs-market`.

## Add it to a project

From the project's folder, write the rules and the canon skills for your agent. `--hooks` also writes the agent's own hook file, where it has one:

```bash
pharaohs install --agent codex --hooks
```

On Claude Code, the plugin above registers the hook; `pharaohs install --agent claude-code` adds the rules and skills to a project. The single-file `pharaohs.pyz` refuses `--hooks` and `--mcp`, because no agent's interpreter can import Pharaohs from inside the archive: use the executable or pipx for those.

[Harnesses](../harnesses.md) lists the command for each agent, such as `pharaohs install --agent NAME --hooks`. `pharaohs uninstall --agent NAME --project DIR` removes exactly what was written. Run `pharaohs selftest --json` to check an installation.

## Check a download

Every release carries `SHA256SUMS` and a signed build provenance for each file. To check a file by hand on macOS or Linux (use `shasum -a 256 -c` on macOS):

```bash
curl -LO https://github.com/AbdelrahmanMostafa-Eng/pharaohs/releases/latest/download/SHA256SUMS
curl -LO https://github.com/AbdelrahmanMostafa-Eng/pharaohs/releases/latest/download/pharaohs-linux-x86_64
grep ' pharaohs-linux-x86_64$' SHA256SUMS | sha256sum -c
gh attestation verify pharaohs-linux-x86_64 --repo AbdelrahmanMostafa-Eng/pharaohs
```

The last command, from the [GitHub CLI](https://cli.github.com/), checks that the release workflow in this repository built the file. On Windows, `Get-FileHash pharaohs-windows-x86_64.exe` prints the hash to compare with `SHA256SUMS`.

## Build it yourself

From a trusted checkout with Python 3.11 or later, install the pinned build backend with `python -m pip install --require-hashes -r requirements/dev.txt`. Run `python tools/build_distribution.py --output dist` to build a wheel twice in clean directories and produce a single-file zipapp.

Pass the resulting wheel filename to `python -m pip install --no-deps WHEEL` or `pipx install WHEEL`. For the archive use `python dist/pharaohs.pyz selftest --json`. Both carry the canon skills and the built-in rules, so `install` and `search` work away from a checkout.

For a standalone executable, install the pinned PyInstaller with `python -m pip install --require-hashes -r requirements/binary.txt` and run `python tools/build_binary.py --output dist`. It builds for the machine it runs on, then runs the result from an empty project: version, assess, the hook, install and selftest.

Run `python tools/distribution_smoke.py dist` from a Python environment with uv and pipx 1.21 or later to test each distribution in temporary directories with package indexes disabled.
