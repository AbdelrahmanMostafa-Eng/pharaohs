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

# Everything runs inside main, called on the last line: a download cut off half way runs nothing.
main() {
  REPO="AbdelrahmanMostafa-Eng/pharaohs"
  VERSION="${PHARAOHS_VERSION:-latest}"
  INSTALL_DIR="${PHARAOHS_INSTALL_DIR:-$HOME/.local/bin}"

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

  proto="=https"
  if [ -n "${PHARAOHS_DOWNLOAD_URL:-}" ]; then
    base="${PHARAOHS_DOWNLOAD_URL%/}"
    proto="=https,http" # a mirror or a local copy you named yourself
  elif [ "$VERSION" = "latest" ]; then
    base="https://github.com/$REPO/releases/latest/download"
  else
    base="https://github.com/$REPO/releases/download/$VERSION"
  fi

  tmp="$(mktemp -d 2>/dev/null || mktemp -d -t pharaohs)"
  staged=""
  trap 'rm -rf "$tmp"; [ -z "$staged" ] || rm -f "$staged"' EXIT
  trap 'exit 130' INT TERM

  say "downloading $asset ($VERSION)"
  download "$base/$asset" "$tmp/$asset" ||
    fail "could not download $base/$asset. Check the releases at https://github.com/$REPO/releases, or install with Python 3.11+: pipx install git+https://github.com/$REPO"
  download "$base/SHA256SUMS" "$tmp/SHA256SUMS" || fail "could not download $base/SHA256SUMS"

  expected="$(awk -v name="$asset" '$2 == name || $2 == "*" name { print $1; exit }' "$tmp/SHA256SUMS")"
  [ -n "$expected" ] || fail "SHA256SUMS has no entry for $asset"
  actual="$(sha256 "$tmp/$asset")"
  [ "$actual" = "$expected" ] || fail "checksum mismatch for $asset (expected $expected, got $actual); nothing was installed"
  say "checksum ok ($actual)"

  # Stage the checked file beside its final place, prove it runs, then rename it over any old copy in one step.
  mkdir -p "$INSTALL_DIR"
  staged="$(mktemp "$INSTALL_DIR/.pharaohs.XXXXXX")" || fail "cannot write to $INSTALL_DIR"
  cat "$tmp/$asset" >"$staged"
  chmod 755 "$staged"
  installed="$("$staged" --version)" || fail "the downloaded executable did not run on this system; nothing was installed"
  if [ -L "$INSTALL_DIR/pharaohs" ]; then
    say "replacing the link at $INSTALL_DIR/pharaohs (a pipx install, perhaps) with the executable"
  fi
  mv -f "$staged" "$INSTALL_DIR/pharaohs"
  staged=""
  say "installed $installed to $INSTALL_DIR/pharaohs"

  case ":$PATH:" in
    *":$INSTALL_DIR:"*) ;;
    *)
      say "$INSTALL_DIR is not on your PATH. Add this line to your shell profile (~/.zshrc or ~/.bashrc):"
      printf '\n  export PATH="%s:$PATH"\n\n' "$INSTALL_DIR"
      ;;
  esac
  say "next: in a project, run: pharaohs install --agent NAME   (codex, cursor, gemini-cli ...; on Claude Code, add the plugin)"
}

say() { printf '%s\n' "pharaohs-install: $*"; }
fail() { printf '%s\n' "pharaohs-install: error: $*" >&2; exit 1; }

download() { # url destination
  if command -v curl >/dev/null 2>&1; then
    curl --proto "$proto" --tlsv1.2 -fsSL "$1" -o "$2" || return 1
  elif command -v wget >/dev/null 2>&1; then
    if [ "$proto" = "=https" ] && wget --help 2>&1 | grep -q -- '--https-only'; then
      wget -q --https-only "$1" -O "$2" || return 1
    else # BusyBox and old wget lack --https-only; the start URL is still HTTPS
      wget -q "$1" -O "$2" || return 1
    fi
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

main "$@"
