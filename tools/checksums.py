"""Write SHA256SUMS for the files in a folder, in the format ``sha256sum --check`` reads.

Usage: python tools/checksums.py dist        # writes dist/SHA256SUMS and prints it

The installers read this file to check a download before they install it. Works on Windows, macOS and Linux.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        raise SystemExit("usage: python tools/checksums.py <folder>")
    folder = Path(argv[0])
    lines = [
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}"
        for path in sorted(folder.iterdir(), key=lambda item: item.name)
        if path.is_file() and path.name != "SHA256SUMS"
    ]
    text = "\n".join(lines) + "\n"
    (folder / "SHA256SUMS").write_text(text, encoding="utf-8", newline="\n")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
