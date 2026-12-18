"""Extract the hieroglyph signs the site uses as SVG paths (development tool; needs fontTools).

    python site/scripts/make_glyphs.py PATH/TO/NotoSansEgyptianHieroglyphs-Regular.ttf

The font is Noto Sans Egyptian Hieroglyphs (SIL Open Font License 1.1), from google/fonts at commit
f8656d9819bfc7754f09a597410c58825a5efcfc, file ofl/notosansegyptianhieroglyphs/NotoSansEgyptianHieroglyphs-Regular.ttf.
Each sign is looked up by its Unicode name ("EGYPTIAN HIEROGLYPH H006"), so the Gardiner number and the
code point cannot drift apart. The output, src/data/glyphs.json, holds one outline per sign, flipped to SVG's
y-down axis and cropped to the sign's own bounds. It also writes public/favicon.svg: the mark (O1 over O29) in
white on a black rounded square.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parent.parent / "src" / "data" / "glyphs.json"
FAVICON = Path(__file__).resolve().parent.parent / "public" / "favicon.svg"

# key: (Gardiner number, what the sign depicts). The names describe the drawing, not a reading or a meaning.
SIGNS = {
    "house": ("O001", "house plan"),
    "column": ("O029", "wooden column"),
    "scales": ("U038", "scales"),
    "heart": ("F034", "heart"),
    "feather": ("H006", "feather"),
    "palette": ("Y003", "scribe's palette"),
    "djed": ("R011", "djed pillar"),
    "cartouche": ("V010", "cartouche"),
    "papyrus": ("Y001", "papyrus roll"),
    "eye": ("D010", "wedjat eye"),
    "ankh": ("S034", "ankh"),
    "star": ("N014", "star"),
    "boat": ("P001", "boat"),
}


def main(font_path: str) -> int:
    font = TTFont(font_path)
    cmap = font.getBestCmap()
    glyphs = font.getGlyphSet()
    out = {}
    for key, (gardiner, depicts) in SIGNS.items():
        char = unicodedata.lookup(f"EGYPTIAN HIEROGLYPH {gardiner}")
        name = cmap[ord(char)]
        bounds = BoundsPen(glyphs)
        glyphs[name].draw(bounds)
        assert bounds.bounds is not None, gardiner
        x0, y0, x1, y1 = bounds.bounds
        svg = SVGPathPen(glyphs, ntos=lambda v: str(round(v)))
        # Flip to y-down and move the sign's top-left corner to the origin.
        glyphs[name].draw(TransformPen(svg, (1, 0, 0, -1, -x0, y1)))
        out[key] = {
            "gardiner": gardiner[0] + str(int(gardiner[1:])),  # O001 -> O1, as Gardiner's list writes it
            "codepoint": f"U+{ord(char):X}",
            "char": char,
            "depicts": depicts,
            "width": round(x1 - x0),
            "height": round(y1 - y0),
            "d": svg.getCommands(),
        }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"glyphs: {len(out)} signs, {OUT.stat().st_size:,} bytes -> {OUT}")
    write_favicon(out["house"], out["column"])
    return 0


def write_favicon(house: dict[str, object], column: dict[str, object]) -> None:
    """The mark as in src/components/Mark.astro (with its stroke), centred on a 1600-unit rounded square."""
    gap = 110
    hw, hh, cw, ch = (int(str(v)) for v in (house["width"], house["height"], column["width"], column["height"]))
    width, height = max(hw, cw), hh + gap + ch
    side = 1600
    scale = 1000 / width
    ox, oy = (side - width * scale) / 2, (side - height * scale) / 2
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}">'
        f'<rect width="{side}" height="{side}" rx="360" fill="#0e0e0e"/>'
        '<g fill="#fafafa" stroke="#fafafa" stroke-width="44" stroke-linejoin="round"'
        f' transform="translate({ox:.0f} {oy:.0f}) scale({scale:.4f})">'
        f'<path transform="translate({(width - hw) / 2:.0f} 0)" d="{house["d"]}"/>'
        f'<path transform="translate({(width - cw) / 2:.0f} {hh + gap})" d="{column["d"]}"/>'
        "</g></svg>\n"
    )
    FAVICON.write_text(svg, encoding="utf-8", newline="\n")
    print(f"favicon: {FAVICON.stat().st_size:,} bytes -> {FAVICON}")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
