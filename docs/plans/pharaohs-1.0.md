# Pharaohs 1.0: works for anyone with a computer

Owner request (2026-12-24): make a release now, then a release that a far wider range of people can install and use easily, on macOS, Windows or Linux. Upgrades only.

Assessment: `pharaohs assess` puts this at high assurance. It needs explicit authorization (the owner asked), independent verification (a reviewer subagent that did not write the change), a threat review of the installers and the release workflow, and a rollback plan.

## What tests found first

On 2026-12-24 the 1.0.0rc1 artifacts were run from an empty directory, away from the checkout:

| Artifact | `assess` | `install --agent claude-code` | `search` |
|---|---|---|---|
| Wheel | works | fails: needs `docs/architecture/sprint.md` from a checkout | returns nothing |
| `pharaohs.pyz` | fails: reads a file path inside the archive | fails: no agents known | returns nothing |

The package was a risk classifier outside the repository, not the product. Fixing that comes first.

## Scope

1. **Self-contained package.**
   - The wheel, the zipapp and the binaries carry a bundle: the canon skills and the inputs of the generated rules.
   - Commands that need the canon use the bundle when they are not run in a checkout.
   - Package data is read through `importlib.resources`, so the zipapp works.
   - `tools/build_bundle.py --check` keeps the bundle fresh in CI.
2. **macOS in CI**, beside Linux and Windows, on Python 3.11 to 3.13.
3. **Standalone binaries** that need no Python, built with PyInstaller on Linux (x64, arm64), macOS (arm64) and Windows (x64). Every pull request builds them and runs them.
4. **One-line installers:** `install.sh` for macOS and Linux, and `install.ps1` for Windows.
   - They download a binary from GitHub Releases, check it against `SHA256SUMS`, and install it for the current user.
   - They do not use sudo, do not edit shell profiles unless asked, and send no telemetry.
   - CI tests both against a local server.
5. **Release workflow** (`github-release.yml`).
   - It is run by the owner, by hand or with a pushed tag.
   - It builds the sdist, the wheel, the zipapp and the binaries, and writes `SHA256SUMS`.
   - It records build provenance and creates the GitHub release from `.github/release-notes/<tag>.md`.
   - PyPI stays a separate, disabled workflow (`release.disabled.yml`).
6. **Claude Code marketplace at the repository root**, so that `/plugin marketplace add AbdelrahmanMostafa-Eng/pharaohs` works. It is generated, with a freshness check.
7. **The website.**
   - An Install page that picks the visitor's system, with copy buttons and checksum steps.
   - The installers are served from the site.
   - Smoother motion and a design pass after the repository work.

## Not in scope (listed for later)

- Package managers that need an account or an outside repository: PyPI, Homebrew tap, Scoop bucket, winget, conda-forge and a container registry.
- Signing and notarizing the binaries. That needs an Apple Developer ID and a Windows code-signing certificate, which the owner would hold.

## Limits of this session

- This session may not create releases or merge pull requests: the API answered 403 for releases, and the merge was refused. The owner merges and runs the release workflow.
- `.github/release-notes/` holds the notes for each release.

## Rollback

- **A bad release:** delete the release and its tag on GitHub. Nothing is published anywhere else.
- **A bad installer:** the site serves the previous file after a revert of `site/public/install.*`. The installers only write to a per-user folder that the user chooses.
