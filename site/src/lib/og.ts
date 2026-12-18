// Build-time social cards (1200x630, and 1280x640 for the repository's social preview) drawn from the design
// tokens with the site's own fonts, rendered to PNG by resvg. No network, no browser.
import { Resvg } from "@resvg/resvg-js";
import { join } from "node:path";

// Resolved from the project root: the build bundles this module elsewhere, so import.meta.url would not point here.
const font = (name: string) => join(process.cwd(), "src", "og", `${name}.ttf`);
const FONTS = [font("Cormorant-600"), font("PlexMono-400"), font("SourceSans3")];
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

export function card(title: string, kicker: string, width = 1200, height = 630): Buffer {
  const words = title.split(" ");
  const lines: string[] = [];
  for (const w of words) {
    const last = lines.at(-1);
    if (last && (last + " " + w).length <= 20) lines[lines.length - 1] = `${last} ${w}`;
    else lines.push(w);
  }
  const size = lines.length > 3 ? 78 : 96;
  const x = 72;
  const bx = width - 430;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
  <rect width="100%" height="100%" fill="#f3ede2"/>
  <rect x="0" y="${height - 96}" width="${width}" height="96" fill="#ebe3d4"/>
  <line x1="0" y1="${height - 96}" x2="${width}" y2="${height - 96}" stroke="#c2b49c"/>
  <text x="${x}" y="98" font-family="IBM Plex Mono" font-size="24" fill="#51483b">${esc(kicker)}</text>
  ${lines.map((l, i) => `<text x="${x}" y="${200 + i * size * 1.02}" font-family="Cormorant Light SemiBold, Cormorant Light, Cormorant" font-size="${size}" letter-spacing="-1.5" fill="#1f1b16">${esc(l)}</text>`).join("")}
  <g transform="translate(${bx} 120) scale(0.62)" fill="none" stroke="#1f1b16" stroke-linecap="round" stroke-linejoin="round">
    <line x1="300" y1="288" x2="300" y2="84" stroke-width="4"/><path d="M252 314v-18h96v18" stroke-width="3"/>
    <g transform="rotate(-7 300 80)"><line x1="112" y1="80" x2="488" y2="80" stroke-width="4"/></g>
    <g transform="translate(0 22)"><line x1="120" y1="80" x2="74" y2="180" stroke-width="2"/><line x1="120" y1="80" x2="166" y2="180" stroke-width="2"/><path d="M62 180h116c-6 18-30 26-58 26s-52-8-58-26Z" stroke-width="3"/><rect x="94" y="150" width="52" height="30" rx="2" stroke="#9b3220" stroke-width="3"/></g>
    <g transform="translate(0 -22)"><line x1="480" y1="80" x2="434" y2="180" stroke-width="2"/><line x1="480" y1="80" x2="526" y2="180" stroke-width="2"/><path d="M422 180h116c-6 18-30 26-58 26s-52-8-58-26Z" stroke-width="3"/><path d="M478 180c-9-22-10-46 0-66 5-10 14-16 22-14-8 4-10 12-8 21 4 20 1 41-8 59Z" stroke-width="2.5" stroke="#51483b"/></g>
    <circle cx="300" cy="80" r="8" stroke-width="3" fill="#f3ede2"/>
  </g>
  <text x="${x}" y="${height - 40}" font-family="Cormorant Light SemiBold, Cormorant Light, Cormorant" font-size="40" fill="#1f1b16">Pharaohs</text>
  <text x="${width - 72}" y="${height - 42}" text-anchor="end" font-family="IBM Plex Mono" font-size="22" fill="#9b3220">assess · plan · verify · release</text>
</svg>`;
  return new Resvg(svg, { font: { fontFiles: FONTS, loadSystemFonts: false, defaultFontFamily: "Source Sans 3" } }).render().asPng();
}
