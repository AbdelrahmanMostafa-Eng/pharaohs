// Screenshots for the slop audit: pages x widths x themes. Usage: node tests/shots.mjs <outdir> [pages] [widths]
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const base = process.env.SITE_URL ?? "http://127.0.0.1:4321";
const out = process.argv[2] ?? "shots";
const pages = (process.argv[3] ?? "/,/weighing/,/rosetta/").split(",");
const widths = (process.argv[4] ?? "360,768,1280,1728").split(",").map(Number);
const full = process.env.FULL !== "0";
const jpeg = process.env.FORMAT === "jpeg"; // smaller files for committed full-page evidence
const themes = (process.env.THEMES ?? "light,dark").split(",");
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
for (const theme of themes) {
  for (const w of widths) {
    const ctx = await browser.newContext({ viewport: { width: w, height: 900 }, colorScheme: theme, deviceScaleFactor: 1, reducedMotion: "reduce" });
    const page = await ctx.newPage();
    for (const p of pages) {
      await page.goto(base + p, { waitUntil: "networkidle" });
      await page.evaluate(() => document.fonts.ready);
      const name = (p === "/" ? "home" : p.replace(/\//g, "")) + `-${w}-${theme}.${jpeg ? "jpg" : "png"}`;
      await page.screenshot({ path: `${out}/${name}`, fullPage: full, ...(jpeg ? { type: "jpeg", quality: 60 } : {}) });
    }
    await ctx.close();
  }
}
await browser.close();
console.log("shots written to", out);
