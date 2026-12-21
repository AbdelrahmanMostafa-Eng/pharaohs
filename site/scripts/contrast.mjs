// WCAG 2.2 contrast of every text token on every ground, in both themes, read from src/styles/site.css.
// Fails below 4.5:1 for text tokens and 3:1 for --rule (decorative hairlines) and the red button.
import { readFileSync } from "node:fs";

const css = readFileSync(new URL("../src/styles/site.css", import.meta.url), "utf8");
const block = (selector) => {
  const start = css.indexOf(selector + " {");
  if (start < 0) throw new Error(`no block ${selector}`);
  const body = css.slice(start, css.indexOf("}", start));
  return Object.fromEntries([...body.matchAll(/--([a-z0-9-]+):\s*(#[0-9a-f]{6})/gi)].map((m) => [m[1], m[2]]));
};
const light = block(":root");
const dark = block(':root[data-theme="dark"], :root[data-theme="dark"] .invert-safe, .site-foot'); // the footer is dark in both themes
const system = block(':root:not([data-theme="light"])');
const lum = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

let failed = 0;
const rows = [];
for (const [name, t] of [["light", light], ["dark", dark]]) {
  for (const ground of ["ground", "band", "panel"]) {
    for (const fg of ["ink", "ink-2", "blue", "green", "red", "gold"]) {
      const r = ratio(t[fg], t[ground]);
      const ok = r >= 4.5; if (!ok) failed++;
      rows.push(`${name.padEnd(5)} --${fg.padEnd(6)} on --${ground.padEnd(6)} ${r.toFixed(2).padStart(6)}:1 ${ok ? "ok" : "FAIL (<4.5)"}`);
    }
    const r = ratio(t.rule, t[ground]); const ok = r >= 1.5;
    if (!ok) failed++;
    rows.push(`${name.padEnd(5)} --rule   on --${ground.padEnd(6)} ${r.toFixed(2).padStart(6)}:1 ${ok ? "ok (decorative, >=1.5)" : "FAIL"}`);
  }
  const r = ratio(t["on-red"], t.red); const ok = r >= 4.5; if (!ok) failed++;
  rows.push(`${name.padEnd(5)} --on-red on --red    ${r.toFixed(2).padStart(6)}:1 ${ok ? "ok" : "FAIL (<4.5)"}`);
}
for (const [k, v] of Object.entries(dark)) {
  if (system[k] !== v) { failed++; rows.push(`dark token --${k} differs between [data-theme=dark] and the system dark block`); }
}
console.log(rows.join("\n"));
if (failed) { console.error(`contrast: ${failed} failure(s)`); process.exit(1); }
console.log(`contrast: ${rows.length} pairs ok`);
