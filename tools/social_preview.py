"""Copy the site's generated social preview to ``assets/social-preview.png`` and check its size.

The image is drawn from the design tokens by ``site/src/pages/og/[slug].png.ts`` during the site build, so build
the site first (``cd site && npm run build``). ``--check`` only confirms that the committed file is a 1280x640 PNG
equal to the built one.

Upload it in the repository on GitHub: Settings, General, Social preview, Edit, Upload an image.
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILT = ROOT / "site" / "dist" / "og" / "social-preview.png"
TARGET = ROOT / "assets" / "social-preview.png"
SIZE = (1280, 640)


def png_size(data: bytes) -> tuple[int, int]:
    """Width and height from a PNG's IHDR chunk."""
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="check the committed image without copying")
    args = parser.parse_args(argv)
    if not args.check:
        if not BUILT.is_file():
            print(f"social-preview: {BUILT.relative_to(ROOT)} is missing; build the site first", file=sys.stderr)
            return 1
        TARGET.parent.mkdir(exist_ok=True)
        TARGET.write_bytes(BUILT.read_bytes())
    if not TARGET.is_file():
        print(f"social-preview: {TARGET.relative_to(ROOT)} is missing", file=sys.stderr)
        return 1
    data = TARGET.read_bytes()
    try:
        size = png_size(data)
    except ValueError as error:
        print(f"social-preview: {error}", file=sys.stderr)
        return 1
    if size != SIZE:
        print(f"social-preview: {size[0]}x{size[1]}, want {SIZE[0]}x{SIZE[1]}", file=sys.stderr)
        return 1
    if BUILT.is_file() and BUILT.read_bytes() != data:
        print("social-preview: differs from the built image; run python tools/social_preview.py", file=sys.stderr)
        return 1
    print(f"social-preview: {TARGET.relative_to(ROOT).as_posix()} is a {size[0]}x{size[1]} PNG ({len(data):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
