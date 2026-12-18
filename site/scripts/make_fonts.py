"""Build the site's font files from the official google/fonts sources (dev-only; needs fontTools and brotli).

Usage: python -I site/scripts/make_fonts.py <dir with the google/fonts TTFs> <repo root>

Inputs: google/fonts at commit f8656d9819bfc7754f09a597410c58825a5efcfc, from ofl/newsreader, ofl/geist and
ofl/geistmono: Newsreader[opsz,wght].ttf, Newsreader-Italic[opsz,wght].ttf, Geist[wght].ttf, Geist-Italic[wght].ttf,
GeistMono[wght].ttf. Outputs: WOFF2 subsets in site/public/fonts/ and static TTF instances for the OG renderer
in site/src/og/. It prints the metric overrides for the local fallback faces in src/styles/fonts.css.
"""

from __future__ import annotations

import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

# Latin-1, the Fontsource "latin" extras, and the symbols the copy uses. Glyphs a source font lacks (the boxes and
# checks in all three, the arrows in Newsreader, box drawing in Geist Mono) fall through to the local fallback face.
UNICODES = [
    *range(0x20, 0x7F),
    *range(0xA0, 0x100),
    0x131,
    0x142,
    0x152,
    0x153,
    0x161,
    0x2C6,
    0x2DA,
    0x2DC,
    *range(0x2000, 0x2070),
    0x20AC,
    0x2122,
    *range(0x2190, 0x2194),
    0x2212,
    0x2264,
    0x2265,
    0x25A0,
    0x25A1,
    0x25B6,
    0x2713,
    0x2714,
]
SAMPLE = "Weigh the task before the agent acts. 0123456789 risk level, ledger, verified; (critical)"
FALLBACK = Path("/usr/share/fonts/truetype/liberation")

# (source, output stem, axis limits for the web file, static instance for the OG renderer or None)
FACES = [
    ("Newsreader[opsz,wght].ttf", "newsreader", {"wght": (400, 600), "opsz": 48}, {"wght": 500, "opsz": 48}),
    ("Newsreader-Italic[opsz,wght].ttf", "newsreader-italic", {"wght": (400, 600), "opsz": 48}, None),
    ("Geist[wght].ttf", "geist", {"wght": (400, 700)}, {"wght": 400}),
    ("Geist-Italic[wght].ttf", "geist-italic", {"wght": (400, 700)}, None),
    ("GeistMono[wght].ttf", "geist-mono", {"wght": (400, 600)}, {"wght": 400}),
]
TWINS = {
    "newsreader": "LiberationSerif-Regular.ttf",
    "newsreader-italic": "LiberationSerif-Italic.ttf",
    "geist": "LiberationSans-Regular.ttf",
    "geist-italic": "LiberationSans-Italic.ttf",
    "geist-mono": "LiberationMono-Regular.ttf",
}


def cut(font: TTFont, flavor: str | None) -> TTFont:
    opts = subset.Options()
    opts.layout_features = ["kern", "liga", "calt", "tnum", "lnum", "pnum", "case", "ss01"]
    opts.flavor = flavor
    opts.name_IDs = ["*"]
    opts.notdef_outline = True
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=UNICODES)
    sub.subset(font)
    return font


def width(font: TTFont, text: str) -> float:
    cmap, hmtx, upm = font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm
    return sum(hmtx[cmap[ord(c)]][0] for c in text if ord(c) in cmap) / upm


def pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def overrides(font: TTFont, twin: TTFont) -> str:
    upm = font["head"].unitsPerEm
    os2, hhea = font["OS/2"], font["hhea"]
    typo = bool(os2.fsSelection & (1 << 7))
    asc, desc = (os2.sTypoAscender, -os2.sTypoDescender) if typo else (hhea.ascent, -hhea.descent)
    gap = os2.sTypoLineGap if typo else hhea.lineGap
    adj = width(font, SAMPLE) / width(twin, SAMPLE)
    return (
        f"size-adjust: {pct(adj)}; ascent-override: {pct(asc / upm / adj)}; "
        f"descent-override: {pct(desc / upm / adj)}; line-gap-override: {pct(gap / upm / adj)};"
    )


def plain_family(font: TTFont) -> None:
    """Name a static instance by its typographic family ("Newsreader", not the default "Newsreader 16pt")."""
    table = font["name"]
    family = table.getDebugName(16) or table.getDebugName(1)
    for rec in list(table.names):
        if rec.nameID in (16, 17):
            table.removeNames(nameID=rec.nameID)
        elif rec.nameID == 1:
            rec.string = family


def main(src: Path, root: Path) -> None:
    web, og = root / "site" / "public" / "fonts", root / "site" / "src" / "og"
    for name, stem, limits, static in FACES:
        # Subset first, then limit the axes: instancing first trips fontTools on some gvar tables.
        limited = instancer.instantiateVariableFont(cut(TTFont(src / name), None), limits)
        limited.flavor = "woff2"
        out = web / f"{stem}.woff2"
        limited.save(out)
        twin = TTFont(FALLBACK / TWINS[stem])
        # Measured on the shipped instance (pinned optical size), not the full source font.
        print(f"{out.name}: {out.stat().st_size:,} B; fallback {TWINS[stem]}: {overrides(limited, twin)}")
        if static:
            inst = instancer.instantiateVariableFont(cut(TTFont(src / name), None), static)
            plain_family(inst)
            tag = "-".join(f"{k}{v}" for k, v in static.items())
            path = og / f"{stem}-{tag}.ttf"
            inst.save(path)
            print(f"  og {path.name}: {path.stat().st_size:,} B")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
