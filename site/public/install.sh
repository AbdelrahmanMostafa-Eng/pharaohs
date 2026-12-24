#!/bin/sh
# Pharaohs installer for macOS and Linux.
#
#   curl -LsSf https://pharaohs-agents.vercel.app/install.sh | sh
#
# Read it first if you like (it is short): it downloads one executable from the project's GitHub Releases,
# checks it against the release's SHA256SUMS, and copies it into a folder you own. No sudo, no telemetry,
# and it does not edit your shell profile.
#
# Settings (environment variables):
#   PHARAOHS_VERSION       a release tag such as v1.0.0 (default: the latest release)
#   PHARAOHS_INSTALL_DIR   where to put the executable (default: ~/.local/bin)
#   PHARAOHS_DOWNLOAD_URL  a folder holding the release files, for mirrors and tests
set -eu

REPO="AbdelrahmanMostafa-Eng/pharaohs"
VERSION="${PHARAOHS_VERSION:-latest}"
INSTALL_DIR="${PHARAOHS_INSTALL_DIR:-$HOME/.local/bin}"

say() { printf '%s\n' "pharaohs-install: $*"; }
fail() { printf '%s\n' "pharaohs-install: error: $*" >&2; exit 1; }

case "$(uname -s)" in
  Darwin) os=macos ;;
  Linux) os=linux ;;
  *) fail "this installer is for macOS and Linux; on Windows run install.ps1 in PowerShell" ;;
esac
case "$(uname -m)" in
  x86_64 | amd64) arch=x86_64 ;;
  arm64 | aarch64) arch=arm64 ;;
  *) fail "no prebuilt executable for $(uname -m); install with Python 3.11+ instead: pipx install git+https://github.com/$REPO" ;;
esac
asset="pharaohs-$os-$arch"

if [ -n "${PHARAOHS_DOWNLOAD_URL:-}" ]; then
  base="${PHARAOHS_DOWNLOAD_URL%/}"
elif [ "$VERSION" = "latest" ]; then
  base="https://github.com/$REPO/releases/latest/download"
else
  base="https://github.com/$REPO/releases/download/$VERSION"
fi

download() { # url destination
  if command -v curl >/dev/null 2>&1; then
    curl --proto '=https,http' --tlsv1.2 -fsSL "$1" -o "$2" || return 1
  elif command -v wget >/dev/null 2>&1; then
    wget -q "$1" -O "$2" || return 1
  else
    fail "neither curl nor wget is installed"
  fi
}

sha256() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | cut -d ' ' -f 1
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | cut -d ' ' -f 1
  else
    fail "neither sha256sum nor shasum is installed, so the download cannot be checked"
  fi
}

tmp="$(mktemp -d 2>/dev/null || mktemp -d -t pharaohs)"
trap 'rm -rf "$tmp"' EXIT INT TERM

say "downloading $asset ($VERSION)"
download "$base/$asset" "$tmp/$asset" || fail "could not download $base/$asset. Check the releases at https://github.com/$REPO/releases, or install with Python 3.11+: pipx install git+https://github.com/$REPO"
download "$base/SHA256SUMS" "$tmp/SHA256SUMS" || fail "could not download $base/SHA256SUMS"

expected="$(awk -v name="$asset" '$2 == name || $2 == "*" name { print $1; exit }' "$tmp/SHA256SUMS")"
[ -n "$expected" ] || fail "SHA256SUMS has no entry for $asset"
actual="$(sha256 "$tmp/$asset")"
[ "$actual" = "$expected" ] || fail "checksum mismatch for $asset (expected $expected, got $actual); nothing was installed"
say "checksum ok ($actual)"

mkdir -p "$INSTALL_DIR"
chmod 755 "$tmp/$asset"
mv -f "$tmp/$asset" "$INSTALL_DIR/pharaohs"
installed="$("$INSTALL_DIR/pharaohs" --version)" || fail "the installed executable did not run"
say "installed $installed to $INSTALL_DIR/pharaohs"

case ":$PATH:" in
  *":$INSTALL_DIR:"*) ;;
  *)
    say "$INSTALL_DIR is not on your PATH. Add this line to your shell profile (~/.zshrc or ~/.bashrc):"
    printf '\n  export PATH="%s:$PATH"\n\n' "$INSTALL_DIR"
    ;;
esac
say "next: cd into a project and run: pharaohs install --agent claude-code   (or codex, cursor, gemini-cli ...)"
