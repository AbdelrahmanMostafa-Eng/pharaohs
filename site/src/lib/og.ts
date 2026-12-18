// Build-time social cards (1200x630, and 1280x640 for the repository's social preview) drawn with the site's own
// fonts and hieroglyph outlines, rendered to PNG by resvg. No network, no browser.
import { Resvg } from "@resvg/resvg-js";
import { join } from "node:path";
import glyphs from "../data/glyphs.json";

type GlyphName = keyof typeof glyphs;

// Resolved from the project root: the build bundles this module elsewhere, so import.meta.url would not point here.
const font = (name: string) => join(process.cwd(), "src", "og", `${name}.ttf`);
const FONTS = [font("newsreader-wght500-opsz48"), font("geist-mono-wght400"), font("geist-wght400")];
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

// Version 3: black stone, a sign drawn as a gold engraving, the title in the serif, and the mark (O1 over O29).
const MARK = (x: number, y: number, r: number) => {
  const house = glyphs.house;
  const column = glyphs.column;
  const gap = 110;
  const w = Math.max(house.width, column.width);
  const h = house.height + gap + column.height;
  const k = (r * 1.16) / w;
  return `<circle cx="${x}" cy="${y}" r="${r}" fill="#f4f4f4"/>
  <circle cx="${x}" cy="${y}" r="${r - 4}" fill="none" stroke="#c9a75c" stroke-opacity="0.7" stroke-width="1.5"/>
  <g transform="translate(${x - (w * k) / 2} ${y - (h * k) / 2}) scale(${k.toFixed(4)})" fill="#0e0e0e" stroke="#0e0e0e" stroke-width="40" stroke-linejoin="round">
    <path transform="translate(${(w - house.width) / 2} 0)" d="${house.d}"/>
    <path transform="translate(${(w - column.width) / 2} ${house.height + gap})" d="${column.d}"/>
  </g>`;
};

export function card(title: string, kicker: string, sign: GlyphName = "scales", width = 1200, height = 630): Buffer {
  const words = title.split(" ");
  const lines: string[] = [];
  for (const w of words) {
    const last = lines.at(-1);
    if (last && (last + " " + w).length <= 19) lines[lines.length - 1] = `${last} ${w}`;
    else lines.push(w);
  }
  const size = lines.length > 3 ? 76 : 92;
  const x = 72;
  const g = glyphs[sign];
  const gh = height * 0.86;
  const gk = gh / g.height;
  const gx = width - g.width * gk - 40;
  const gy = (height - gh) / 2 - 10;
  const top = height - 108 - (lines.length - 1) * size * 1.02 - 24;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
  <defs>
    <radialGradient id="glow" cx="0.82" cy="1" r="0.75"><stop offset="0" stop-color="#d9bd78" stop-opacity="0.22"/><stop offset="1" stop-color="#d9bd78" stop-opacity="0"/></radialGradient>
    <linearGradient id="gilt" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#8a6a22" stop-opacity="0"/><stop offset="0.3" stop-color="#c9a75c"/><stop offset="0.5" stop-color="#f2dfa8"/><stop offset="0.7" stop-color="#c9a75c"/><stop offset="1" stop-color="#8a6a22" stop-opacity="0"/></linearGradient>
  </defs>
  <rect width="100%" height="100%" fill="#0b0b0b"/>
  <rect width="100%" height="100%" fill="url(#glow)"/>
  <g transform="translate(${gx.toFixed(1)} ${gy.toFixed(1)}) scale(${gk.toFixed(4)})" fill="none" stroke="#c9a75c" stroke-opacity="0.55" stroke-width="${(2.2 / gk).toFixed(1)}" stroke-linejoin="round"><path d="${g.d}"/></g>
  <rect x="${x}" y="88" width="10" height="10" transform="rotate(45 ${x + 5} 93)" fill="#c9a75c"/>
  <text x="${x + 26}" y="101" font-family="Geist Mono" font-size="22" letter-spacing="2" fill="#a1a1a1">${esc(kicker.toUpperCase())}</text>
  ${lines.map((l, i) => `<text x="${x}" y="${(top + i * size * 1.02).toFixed(0)}" font-family="Newsreader" font-size="${size}" letter-spacing="-2.5" fill="#f4f4f4">${esc(l)}</text>`).join("")}
  <rect x="0" y="${height - 84}" width="${width}" height="1" fill="url(#gilt)"/>
  ${MARK(x + 22, height - 42, 22)}
  <text x="${x + 58}" y="${height - 33}" font-family="Geist" font-size="26" fill="#f4f4f4">Pharaohs</text>
  <text x="${width - 72}" y="${height - 35}" text-anchor="end" font-family="Geist Mono" font-size="19" letter-spacing="1.5" fill="#a1a1a1">ASSESS · DECLARE · RECORD · VERIFY</text>
</svg>`;
  return new Resvg(svg, { font: { fontFiles: FONTS, loadSystemFonts: false, defaultFontFamily: "Geist" } }).render().asPng();
}
