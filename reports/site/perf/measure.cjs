// Measures main-thread work on a page: idle (pointer resting, no scroll) and while scrolling, with the CPU slowed
// 4x to stand in for an ordinary laptop or phone. Prints CDP Performance metrics deltas and frame timing.
const { chromium } = require("playwright");
const pages = process.argv.slice(2).length ? process.argv.slice(2) : ["/", "/rosetta/", "/canon/", "/install/"];
(async () => {
  const b = await chromium.launch();
  const rows = [];
  for (const path of pages) {
    const ctx = await b.newContext({ viewport: { width: 1366, height: 800 } });
    const p = await ctx.newPage();
    const cdp = await ctx.newCDPSession(p);
    await cdp.send("Performance.enable");
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    const t0 = Date.now();
    await p.goto((process.env.BASE || "http://127.0.0.1:4391") + path, { waitUntil: "load" });
    const loadMs = Date.now() - t0;
    await p.mouse.move(600, 400);
    await p.waitForTimeout(4000);
    const metrics = async () => Object.fromEntries((await cdp.send("Performance.getMetrics")).metrics.map((m) => [m.name, m.value]));
    const a = await metrics();
    await p.waitForTimeout(3000); // idle
    const b2 = await metrics();
    // scroll down the page in steps, recording frame gaps
    await p.evaluate(() => { window.__gaps = []; let last = performance.now(); const tick = (t) => { window.__gaps.push(t - last); last = t; if (window.__gaps.length < 100000) requestAnimationFrame(tick); }; requestAnimationFrame(tick); });
    for (let i = 0; i < 30; i++) { await p.mouse.wheel(0, 300); await p.waitForTimeout(60); }
    const c = await metrics();
    const gaps = await p.evaluate(() => window.__gaps.slice(1));
    const sorted = [...gaps].sort((x, y) => x - y);
    const pct = (q) => sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))] ?? 0;
    const ms = (k, from, to) => ((to[k] - from[k]) * 1000).toFixed(0);
    const dom = await p.evaluate(() => document.getElementsByTagName("*").length);
    rows.push({
      page: path, loadMs, dom,
      idleTaskMs: ms("TaskDuration", a, b2), idleScriptMs: ms("ScriptDuration", a, b2), idleStyleMs: ms("RecalcStyleDuration", a, b2),
      scrollTaskMs: ms("TaskDuration", b2, c), scrollStyleMs: ms("RecalcStyleDuration", b2, c), scrollLayoutMs: ms("LayoutDuration", b2, c),
      frames: gaps.length, p50: pct(0.5).toFixed(1), p95: pct(0.95).toFixed(1), over50: gaps.filter((g) => g > 50).length,
    });
    await ctx.close();
  }
  console.table(rows);
  await b.close();
})();
