// End-to-end gate for the built site (run after `npm run build`):
//   axe (WCAG 2.2 AA) on every page in both themes, keyboard use of the assessor, verifier, catalog search and the
//   header quick search (Enter straight after typing, aria-selected, a close button on phones, same-page results),
//   every ledger vector through the in-browser verifier, JavaScript off, a failing function, links and anchors,
//   security headers from vercel.json, nothing cut off on a 320px screen, and no console errors.
// It serves dist/ and the real Python function with tests/serve.py.
import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";
import { spawn } from "node:child_process";
import { readFileSync, readdirSync, statSync, existsSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { walk } from "../scripts/walk.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const site = join(here, "..");
const dist = join(site, "dist");
const repo = join(site, "..");
const port = 4400 + Math.floor(Math.random() * 400);
const base = `http://127.0.0.1:${port}`;
const failures = [];
const passes = [];
const check = (name, ok, detail = "") => (ok ? passes : failures).push(detail ? `${name}: ${detail}` : name);

const server = spawn(process.env.PYTHON ?? "python3", [join(here, "serve.py"), String(port)], { stdio: "ignore" });
const stop = () => server.kill();
process.on("exit", stop);
for (let i = 0; i < 50; i++) {
  // Each body is read to the end: an unread body left open when the server stops trips an assertion in Node's fetch.
  try { const r = await fetch(base + "/"); await r.arrayBuffer(); if (r.ok) break; } catch { /* not up yet */ }
  await new Promise((r) => setTimeout(r, 100));
}

const htmlFiles = walk(dist).filter((f) => f.endsWith(".html"));
const route = (f) => "/" + f.slice(dist.length + 1).replaceAll("\\", "/").replace(/index\.html$/, "").replace(/\.html$/, "");
// Every built page, plus a URL that does not exist (served the 404 page).
const ALL = [...new Set(htmlFiles.map(route)), "/no-such-page/"].sort();
const MAIN = ["/", "/declarations/", "/weighing/", "/ledger/", "/canon/", "/rosetta/", "/docs/", "/trust/"];

const browser = await chromium.launch();

// The published badge wording needs to follow the same generated matrix as the counts.
{
  const matrix = JSON.parse(readFileSync(join(site, "src", "data", "matrix.json"), "utf8"));
  const { verified, documented, generic } = matrix.counts.harnesses;
  const page = await browser.newPage();

  await page.goto(base + "/");
  const counts = page.locator(".figure").filter({ has: page.getByRole("link", { name: "C-029", exact: true }) });
  check("Home shows the current badge totals",
    await counts.locator("[data-count]").textContent() === `${verified} · ${documented} · ${generic}`
    && await counts.locator(".l").textContent() === "agents verified · documented · genericC-029");

  await page.goto(base + "/rosetta/");
  const legend = page.locator("#badges dl > div").filter({ has: page.locator(".badge-verified") });
  check("Rosetta defines verified for any adapter level",
    await legend.locator("dd").textContent() === "The adapter passed its clean-session checks for install, live model behavior, and uninstall.");
  for (const harness of matrix.harnesses) {
    const row = page.locator(`#agents li[id="${harness.id}"]`);
    const reason = await row.locator(".ag-why").textContent() ?? "";
    check(`Rosetta explains ${harness.name}'s badge`,
      await row.locator(".badge").textContent() === harness.label
      && reason.includes("The clean-session test passed.") === (harness.label === "verified")
      && reason.includes("Why not verified:") === (harness.label === "documented"));
  }

  await page.goto(base + "/trust/");
  check("Trust describes the current verified count",
    await page.locator("#limits p").getByText(`The verified badge applies to ${verified} of ${matrix.harnesses.length} agent adapters.`, { exact: false }).count() === 1);
  await page.close();
}

// Shows every block that waits for the scroll to fade in, then waits for the entrance animations to end, so axe
// measures what a reader is left with on every part of the page rather than a heading half-way through its fade.
// Endless animations (the marquee) keep running, and so do those the scroll drives (the stage fading as it leaves),
// which never end in time.
async function settle(page) {
  await page.evaluate(() => { for (const el of document.querySelectorAll(".rv")) el.classList.add("in"); });
  await page.waitForFunction(() => document.getAnimations().every((a) => a.playState !== "running" || a.effect?.getComputedTiming().iterations === Infinity || !(a.timeline instanceof DocumentTimeline)), null, { timeout: 10000 });
}

// 1. axe and console errors: every page at 1280 px and the main pages at 360 px, in both themes.
for (const [width, pages] of [[1280, ALL], [360, MAIN]]) {
  for (const scheme of ["light", "dark"]) {
    const ctx = await browser.newContext({ colorScheme: scheme, viewport: { width, height: 900 } });
    const page = await ctx.newPage();
    const errors = [];
    const violations = [];
    page.on("pageerror", (e) => errors.push(e.message));
    // The only errors expected are the 404 statuses of the two not-found navigations themselves: the 404 page
    // (served with status 404, as on Vercel) and /no-such-page/.
    const NOT_FOUND = new Set(["/404", "/no-such-page/"]);
    let current = "";
    page.on("console", (m) => {
      if (m.type() !== "error") return;
      if (NOT_FOUND.has(current) && /status of 404/.test(m.text()) && m.location().url === base + current) return;
      errors.push(`${current}: ${m.text()}`);
    });
    for (const p of pages) {
      current = p;
      await page.goto(base + p, { waitUntil: "networkidle" });
      await settle(page);
      const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
      for (const x of r.violations) violations.push(`${p} ${x.id} (${x.nodes.length}): ${x.nodes[0]?.target}`);
    }
    check(`axe ${scheme} ${width}px on ${pages.length} pages`, violations.length === 0, violations.slice(0, 10).join("; "));
    check(`console ${scheme} ${width}px`, errors.length === 0, errors.slice(0, 3).join(" | "));
    await ctx.close();
  }
}

// 2. The assessor from the keyboard, live.
{
  const page = await browser.newPage();
  const redirected = [];
  page.on("response", (r) => { if (r.url().includes("/api/assess") && r.status() >= 300 && r.status() < 400) redirected.push(r.url()); });
  await page.goto(base + "/weighing/", { waitUntil: "networkidle" });
  await page.focus("#weigh-task");
  await page.keyboard.type("git push --force origin main");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.querySelector("[data-live]")?.classList.contains("shown"), null, { timeout: 5000 }).catch(() => {});
  const level = await page.getAttribute("#weigh", "data-level");
  const said = await page.textContent("#weigh [data-announce]");
  check("assessor keyboard submit", level === "high" && /Assessed: high/.test(said ?? ""), `level=${level} said=${said}`);
  check("assessor calls the function without a redirect", redirected.length === 0, redirected.join(" "));
  // An example link from the keyboard.
  await page.focus('#weigh a[data-example="3"]');
  await page.keyboard.press("Enter");
  const shown = await page.$eval("#weigh-ex-3", (el) => getComputedStyle(el).display);
  check("example from keyboard", shown === "block", shown);
  // Over-long input is stopped by maxlength; the function refuses beyond 2,000 characters on its own.
  const r = await page.evaluate(async () => (await fetch("/api/assess/", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: "a".repeat(2001) }) })).status);
  check("function refuses 2,001 characters", r === 413, String(r));
  await page.close();
}

// 3. A failing function degrades to the examples with a visible note.
{
  const page = await browser.newPage();
  await page.route("**/api/assess**", (r) => r.abort());
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.fill("#home-task", "drop the users table");
  await page.click("#home button[type=submit]");
  await page.waitForSelector("#home [data-fallback]:not([hidden])", { timeout: 4000 }).catch(() => {});
  const note = await page.textContent("#home [data-fallback]");
  const example = await page.$eval("#home-ex-0", (el) => getComputedStyle(el).display);
  check("function failure shows a note and keeps the examples", /did not answer/.test(note ?? "") && example === "block", note ?? "");
  await page.close();
}

// 3b. The assessor holds up. A function that is starting up gets one more try; a fault offers Try again; an answer
// with missing fields is not drawn; an example chosen while waiting is not replaced by the late answer; Ctrl+Enter
// weighs from the box.
{
  const page = await browser.newPage();
  let mode = "pass";
  let calls = 0;
  let held = null;
  await page.route("**/api/assess/", async (r) => {
    calls++;
    if (mode === "cold" && calls === 1) return r.fulfill({ status: 503, contentType: "application/json", body: '{"error":"starting"}' });
    if (mode === "fault") return r.fulfill({ status: 500, contentType: "application/json", body: '{"error":"x"}' });
    if (mode === "half") return r.fulfill({ status: 200, contentType: "application/json", body: '{"risk_level":"high"}' });
    if (mode === "hold") { held = r; return; }
    return r.continue();
  });
  await page.goto(base + "/weighing/", { waitUntil: "networkidle" });
  const liveShown = () => page.waitForFunction(() => document.querySelector("#weigh [data-live]")?.classList.contains("shown"), null, { timeout: 5000 }).then(() => true, () => false);
  const reset = () => page.evaluate(() => { const l = document.querySelector("#weigh [data-live]"); l.classList.remove("shown"); l.hidden = true; });

  mode = "cold"; calls = 0;
  await page.fill("#weigh-task", "drop the users table");
  await page.click("#weigh button[type=submit]");
  check("assessor retries once when the function is starting up", (await liveShown()) && calls === 2, `calls=${calls}`);

  await reset();
  mode = "fault";
  await page.click("#weigh button[type=submit]");
  await page.waitForSelector("#weigh .a-retry", { timeout: 5000 }).catch(() => {});
  const fault = await page.textContent("#weigh [data-fallback]");
  mode = "pass";
  await page.click("#weigh .a-retry").catch(() => {});
  const kept = await page.evaluate(() => document.activeElement?.id ?? document.activeElement?.tagName);
  const retried = await liveShown();
  const noteGone = await page.$eval("#weigh [data-fallback]", (el) => el.hidden);
  check("a fault says why and Try again weighs again", /server had a fault, HTTP 500/.test(fault ?? "") && retried && noteGone, fault ?? "");
  check("Try again keeps keyboard focus in the form", kept === "weigh-task", String(kept));

  await reset();
  mode = "half";
  await page.click("#weigh button[type=submit]");
  await page.waitForSelector("#weigh [data-fallback]:not([hidden])", { timeout: 5000 }).catch(() => {});
  const half = await page.textContent("#weigh [data-fallback]");
  const drawn = await page.$eval("#weigh [data-live]", (el) => el.classList.contains("shown"));
  check("an answer with missing fields is not drawn", /could not be read/.test(half ?? "") && !drawn, half ?? "");

  mode = "hold"; held = null; calls = 0;
  await page.click("#weigh button[type=submit]");
  await page.waitForFunction(() => document.querySelector("#weigh button[type=submit]")?.getAttribute("aria-busy") === "true", null, { timeout: 2000 }).catch(() => {});
  // A second submit while the first is waiting (Ctrl+Enter, or Enter from a script) sends nothing more.
  await page.focus("#weigh-task");
  await page.keyboard.press("Control+Enter");
  await page.evaluate(() => document.querySelector("#weigh-task").form.requestSubmit());
  await page.waitForTimeout(300);
  check("a second submit while waiting sends no second request", calls === 1, `calls=${calls}`);
  await page.click('#weigh a[data-example="2"]');
  await held?.continue().catch(() => {});
  await page.waitForTimeout(400);
  const late = await page.evaluate(() => ({
    example: getComputedStyle(document.querySelector("#weigh-ex-2")).display,
    live: document.querySelector("#weigh [data-live]").classList.contains("shown"),
    busy: document.querySelector("#weigh button[type=submit]").disabled,
    note: document.querySelector("#weigh [data-fallback]").hidden,
  }));
  check("an example chosen while waiting is not replaced by the late answer", late.example === "block" && !late.live && !late.busy && late.note, JSON.stringify(late));

  mode = "pass";
  await reset();
  await page.fill("#weigh-task", "rotate the production signing key");
  await page.focus("#weigh-task");
  await page.keyboard.press("Control+Enter");
  check("Ctrl+Enter weighs from the box", await liveShown(), "");
  await page.close();
}

// 3b2. A function that never answers: on a fake clock, the reader gets the reason after 12 seconds, with no retry,
// and the form is free again.
{
  const page = await browser.newPage();
  let calls = 0;
  const hung = [];
  await page.route("**/api/assess/", (r) => { calls++; hung.push(r); });
  // Load on a running fake clock, then pause it: from the click on, only runFor moves time, however slow the runner.
  await page.clock.install({ time: new Date("2026-01-01T08:00:00Z") });
  await page.goto(base + "/weighing/", { waitUntil: "load" });
  await page.clock.pauseAt(new Date("2026-01-01T09:00:00Z"));
  await page.fill("#weigh-task", "drop the users table");
  await page.click("#weigh button[type=submit]");
  await page.waitForTimeout(200);
  await page.clock.runFor(11_000);
  const early = await page.$eval("#weigh [data-fallback]", (el) => el.hidden);
  await page.clock.runFor(1_500);
  await page.waitForSelector("#weigh [data-fallback]:not([hidden])", { timeout: 3000 }).catch(() => {});
  const after = await page.evaluate(() => ({
    note: document.querySelector("#weigh [data-fallback]").textContent ?? "",
    busy: document.querySelector("#weigh button[type=submit]").disabled,
  }));
  check("a function that never answers gives up after 12 seconds and says so", early && /no answer within 12 seconds/.test(after.note) && !after.busy && calls === 1, JSON.stringify({ early, calls, ...after }));
  for (const r of hung) await r.abort().catch(() => {});
  await page.close();
}

// 3c. Search without the catalog still finds pages, and says what is missing; a refused clipboard selects the command.
{
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await ctx.newPage();
  await page.route("**/catalog.json", (r) => r.abort());
  await page.goto(base + "/", { waitUntil: "load" });
  await page.keyboard.press("Control+k");
  await page.waitForSelector(".qs[open]", { timeout: 4000 });
  await page.fill("[data-qs-input]", "ledger");
  await page.waitForFunction(() => /catalog did not load/.test(document.querySelector("[data-qs-status]")?.textContent ?? ""), null, { timeout: 5000 }).catch(() => {});
  const qs = await page.evaluate(() => ({ status: document.querySelector("[data-qs-status]")?.textContent ?? "", options: document.querySelectorAll(".qs-o").length }));
  check("quick search without the catalog still lists results and says the catalog is missing", qs.options > 0 && /catalog did not load/.test(qs.status), JSON.stringify(qs));
  await page.keyboard.press("Escape");
  await page.evaluate(() => { Object.defineProperty(navigator, "clipboard", { value: { writeText: () => Promise.reject(new Error("denied")) }, configurable: true }); });
  const copy = await page.$("[data-copy]");
  await copy?.scrollIntoViewIfNeeded();
  await copy?.click();
  const fell = await page.evaluate(() => ({
    label: document.querySelector("[data-copy]")?.textContent ?? "",
    selected: getSelection()?.toString() ?? "",
    code: document.querySelector("[data-copy]")?.closest(".cmd")?.querySelector("code")?.textContent ?? "",
  }));
  check("a refused clipboard selects the command and says which keys copy it", /Press (Ctrl\+C|⌘C)/.test(fell.label) && fell.selected === fell.code && fell.code.length > 0, JSON.stringify(fell));
  await ctx.close();
}

// 3d. Agents carry their own marks; the Back to top seal comes and goes with the reading; the header keeps its glass
// through a page change.
{
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 760 } });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "load" });
  const marks = await page.evaluate(() => {
    const items = [...document.querySelectorAll(".mq-list:not([aria-hidden]) li")];
    return { items: items.length, seals: items.filter((li) => li.querySelector(".ag-logo")).length, drawn: items.filter((li) => li.querySelector(".ag-logo svg path, .ag-logo .ag-mask")).length, names: items.map((li) => li.textContent.trim()).filter((t) => !t).length };
  });
  check("each agent in the strip has a seal with its own mark", marks.items > 0 && marks.seals === marks.items && marks.drawn === marks.items && marks.names === 0, JSON.stringify(marks));
  const seal = () => page.evaluate(() => { const el = document.querySelector("[data-to-top]"); return el ? { vis: getComputedStyle(el).visibility, p: Number(el.style.getPropertyValue("--p") || 0) } : { vis: "missing", p: 0 }; });
  const atTop = await seal();
  await page.evaluate(() => scrollTo({ top: document.documentElement.scrollHeight * 0.4, behavior: "instant" }));
  await page.waitForTimeout(500);
  const mid = await seal();
  await page.evaluate(() => scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" }));
  await page.waitForTimeout(500);
  const end = await seal();
  check("Back to top is hidden at the top, shows with its ring part-filled mid-page, and steps aside at the footer", atTop.vis === "hidden" && mid.vis === "visible" && mid.p > 0.2 && mid.p < 0.7 && end.vis === "hidden", JSON.stringify({ atTop, mid, end }));
  await page.evaluate(() => scrollTo({ top: document.documentElement.scrollHeight * 0.4, behavior: "instant" }));
  await page.waitForTimeout(400);
  await page.click("[data-to-top]", { timeout: 3000 }).catch(() => {});
  await page.waitForFunction(() => scrollY < 2, null, { timeout: 4000 }).catch(() => {});
  check("Back to top takes the reader to the top", await page.evaluate(() => scrollY < 2), String(await page.evaluate(() => scrollY)));
  const vt = await page.evaluate(async () => {
    if (!document.startViewTransition) return null;
    const t = document.startViewTransition(() => {});
    await t.ready;
    const g = getComputedStyle(document.documentElement, "::view-transition-group(site-head)");
    const n = getComputedStyle(document.documentElement, "::view-transition-new(site-head)");
    const out = { blur: g.backdropFilter, fit: n.objectFit };
    await t.finished;
    return out;
  });
  check("the header keeps its glass through a page change, and its snapshot is not stretched", vt !== null && /blur/.test(vt.blur) && vt.fit === "none", JSON.stringify(vt));
  await ctx.close();
}

// 4. JavaScript off: precomputed examples via :target, no form.
{
  const ctx = await browser.newContext({ javaScriptEnabled: false });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "load" });
  const first = await page.$eval("#home-ex-0", (el) => getComputedStyle(el).display);
  const formHidden = await page.$eval("#home [data-form]", (el) => el.hidden);
  await page.click('#home a[href="#home-ex-4"]');
  const fourth = await page.$eval("#home-ex-4", (el) => getComputedStyle(el).display);
  const firstAfter = await page.$eval("#home-ex-0", (el) => getComputedStyle(el).display);
  // Example 4 is a high-risk task, and high tips the scales by 7 degrees (parts.css).
  const tilt = await page.$eval("#home", (el) => getComputedStyle(el).getPropertyValue("--tilt").trim());
  check("no-JS default example", first === "block" && formHidden, `first=${first} formHidden=${formHidden}`);
  check("no-JS example by :target", fourth === "block" && firstAfter === "none" && tilt === "7deg", `fourth=${fourth} first=${firstAfter} tilt=${tilt}`);
  await page.waitForTimeout(900); // without JavaScript the beam eases to the level
  const beam = await page.$eval("#home .bal-beam", (el) => { const m = new DOMMatrix(getComputedStyle(el).transform); return Math.atan2(m.b, m.a) * 180 / Math.PI; });
  check("no-JS: the scales tip toward the heart for a high-risk example", Math.abs(beam + 14) < 0.5, `beam=${beam.toFixed(2)}deg`);
  await ctx.close();
}

// 4b. The weighing can be seen working. The scales are the heart (the task) against the feather (the declarations):
// they swing while the engine weighs, then come to rest tipped toward the heart by the level. Home used to draw its
// answer below the whole hero, out of sight, so pressing Weigh it looked like nothing happened; the playground's
// answer began at the bottom edge of the screen. Now Home answers inside its card, and the playground's scales
// carry a caption with the level and the verdict.
{
  const beamOf = (page, sel) => page.$eval(`${sel} .bal-beam`, (el) => { const m = new DOMMatrix(getComputedStyle(el).transform); return Math.atan2(m.b, m.a) * 180 / Math.PI; });
  const inView = (page, sel) => page.$eval(sel, (el) => { const r = el.getBoundingClientRect(); return r.height > 0 && r.top >= 0 && r.top < innerHeight - 40; });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.fill("#home-task", "drop the production users table");
  await page.click("#home button[type=submit]");
  await page.waitForFunction(() => document.querySelector("#home [data-live]")?.classList.contains("shown"), null, { timeout: 5000 }).catch(() => {});
  const home = await page.evaluate(() => ({ level: document.querySelector("#home")?.dataset.level,
    inCard: !!document.querySelector("#home .a-panel [data-live].shown") }));
  check("Home answers inside its card", home.level === "critical" && home.inCard, JSON.stringify(home));
  check("Home's answer is on screen after Weigh it", await inView(page, "#home [data-live]"), "");
  await page.waitForTimeout(2500);
  const rest = await beamOf(page, "#home");
  check("the scales come to rest tipped toward the heart by the level", Math.abs(rest + 20) < 0.5, `beam=${rest.toFixed(2)}deg for critical`);

  // A slow answer: the beam keeps moving until it arrives.
  await page.route("**/api/assess/", async (r) => { await new Promise((ok) => setTimeout(ok, 1500)); await r.continue(); }, { times: 1 });
  await page.fill("#home-task", "fix a typo in the README");
  await page.click("#home button[type=submit]");
  const swing = [];
  for (let i = 0; i < 4; i++) { await page.waitForTimeout(180); swing.push(await beamOf(page, "#home")); }
  const spread = Math.max(...swing) - Math.min(...swing);
  check("the scales swing while the engine weighs", spread > 2, swing.map((a) => a.toFixed(1)).join(" "));
  await page.waitForFunction(() => document.querySelector("#home")?.dataset.level === "low", null, { timeout: 5000 }).catch(() => {});
  await page.waitForTimeout(2500);
  const light = await beamOf(page, "#home");
  check("a low-risk task leaves the scales nearly level", Math.abs(light + 4) < 0.5, `beam=${light.toFixed(2)}deg`);

  // A shared link to an example opens with the scales already at its level, not swinging over from the first one.
  await page.goto(base + "/weighing/#weigh-ex-2", { waitUntil: "load" });
  const opened = [await beamOf(page, "#weigh")];
  await page.waitForTimeout(300);
  opened.push(await beamOf(page, "#weigh"));
  const exLevel = await page.getAttribute("#weigh-ex-2", "data-level");
  const want = { low: -4, medium: -8, high: -14, critical: -20 }[exLevel];
  check("a link to an example opens with the scales at rest at its level", opened.every((a) => Math.abs(a - want) < 0.5), `${exLevel}: ${opened.map((a) => a.toFixed(2)).join(" ")}`);

  await page.goto(base + "/weighing/", { waitUntil: "networkidle" });
  await page.fill("#weigh-task", "drop the production users table");
  await page.click("#weigh button[type=submit]");
  await page.waitForFunction(() => document.querySelector("#weigh")?.dataset.level === "critical", null, { timeout: 5000 }).catch(() => {});
  const cap = await page.evaluate(() => [...document.querySelectorAll("#weigh [data-say] > *")].filter((e) => getComputedStyle(e).display !== "none").map((e) => e.textContent.trim()).join(" "));
  check("the playground's scales say the level and the verdict", /critical/.test(cap) && /outweighs the feather/.test(cap) && /Authorize before acting/.test(cap), cap);
  check("the playground's caption is on screen after Weigh it", await inView(page, "#weigh [data-say]"), "");
  await ctx.close();
}

// 4c. Home opens on a portrait of Anubis on his own stage, and the live weighing follows it. The portrait is served
// from this site, loads first, and is seen on the first screen at desktop and phone widths; its backdrop is the
// stage's own colour, so no edge of the photograph can be seen; the weighing card is the next section, whole.
{
  // How a colour reads against what lies behind a box (in page coordinates, so a box below the first screen is read
  // too): a screenshot of the box taken with the glyphs made transparent, then the
  // share of its pixels under 3:1 and 4.5:1 and the lowest ratio (WCAG relative luminance).
  const behind = async (page, rect, rgb) => {
    const buf = await page.screenshot({ clip: rect, fullPage: true });
    return page.evaluate(async ([b64, fg]) => {
      const img = new Image(); img.src = "data:image/png;base64," + b64; await img.decode();
      const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
      const g = c.getContext("2d"); g.drawImage(img, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height).data;
      const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
      const L = (r, gg, b) => 0.2126 * lin(r) + 0.7152 * lin(gg) + 0.0722 * lin(b);
      const lf = L(...fg);
      let min = 99, under3 = 0, under45 = 0;
      for (let i = 0; i < d.length; i += 4) { const lb = L(d[i], d[i + 1], d[i + 2]); const k = (Math.max(lf, lb) + 0.05) / (Math.min(lf, lb) + 0.05); min = Math.min(min, k); under3 += k < 3; under45 += k < 4.5; }
      const n = d.length / 4;
      return { min: +min.toFixed(2), under3: +(under3 / n * 100).toFixed(2), under45: +(under45 / n * 100).toFixed(2) };
    }, [buf.toString("base64"), rgb]);
  };
  for (const [width, height, scheme] of [[1280, 800, "light"], [1280, 800, "dark"], [1024, 768, "light"], [390, 844, "light"]]) {
    const at = `${width}px ${scheme}`;
    const ctx = await browser.newContext({ viewport: { width, height }, colorScheme: scheme });
    const page = await ctx.newPage();
    await page.goto(base + "/", { waitUntil: "networkidle" });
    await page.evaluate(() => Promise.all(document.getAnimations().filter((a) => a.timeline instanceof DocumentTimeline && a.effect?.getComputedTiming().endTime !== Infinity).map((a) => a.finished.catch(() => {}))));
    const hero = await page.evaluate(async () => {
      const img = document.querySelector(".hero picture img");
      if (!img) return { found: false };
      await img.decode().catch(() => {});
      const r = img.getBoundingClientRect();
      const nw = img.naturalWidth, nh = img.naturalHeight;
      const c = document.createElement("canvas");
      c.width = nw; c.height = nh;
      const g = c.getContext("2d");
      g.drawImage(img, 0, 0);
      // Backdrop points left of the headdress, right of the brow and beside the neck; and the whole top row, which
      // must be clear so that no ear is cut flat against an edge.
      const px = [[0.12, 0.1], [0.88, 0.18], [0.12, 0.32]].map(([x, y]) => [...g.getImageData(Math.round(nw * x), Math.round(nh * y), 1, 1).data]);
      const top = g.getImageData(0, 0, nw, 1).data;
      let topAlpha = 0;
      for (let i = 3; i < top.length; i += 4) topAlpha = Math.max(topAlpha, top[i]);
      const bg = getComputedStyle(img.closest(".hero")).backgroundColor.match(/\d+/g).map(Number);
      // The painted picture, not its box: it is contained in the box and stands on the box's bottom edge.
      const k = Math.min(r.width / nw, r.height / nh);
      const ph = nh * k, pw = nw * k, pl = r.left + (r.width - pw) / 2;
      return { found: true, loaded: img.complete && nw > 0, sameOrigin: new URL(img.currentSrc).origin === location.origin,
        alt: img.alt, sized: img.hasAttribute("width") && img.hasAttribute("height"), eager: img.loading !== "lazy" && img.getAttribute("fetchpriority") === "high",
        top: Math.round(r.bottom - ph), h: Math.round(ph), vh: innerHeight, px, topAlpha, bg,
        homeInHero: !!document.querySelector(".hero #home"), nextHasHome: !!img.closest(".hero").nextElementSibling?.querySelector("#home"),
        // The muzzle and whiskers end about 90% across the picture; the intro's text must begin to the right of them.
        muzzle: Math.round(pl + pw * 0.9), introLeft: (() => { const t = document.createRange(); t.selectNodeContents(document.querySelector(".stage-intro")); return Math.round(Math.min(...[...t.getClientRects()].map((x) => x.left))); })(),
        stageLeft: Math.round(img.closest(".hero").getBoundingClientRect().left), figLeft: Math.round(pl) };
    });
    check(`${at}: Home opens on the Anubis portrait, served from this site`, hero.found && hero.loaded && hero.sameOrigin && /Anubis/.test(hero.alt) && hero.sized && hero.eager, JSON.stringify(hero));
    check(`${at}: the portrait is seen on the first screen`, hero.found && hero.top < hero.vh * 0.6 && hero.h > (width > 600 ? 420 : 260), JSON.stringify({ top: hero.top, h: hero.h }));
    check(`${at}: the portrait's backdrop is the stage's colour and its top edge is clear, so no edge shows`,
      hero.found && hero.px.every((p) => p[3] === 255 && p.slice(0, 3).every((v, i) => Math.abs(v - hero.bg[i]) <= 6)) && hero.topAlpha <= 8, JSON.stringify({ px: hero.px, bg: hero.bg, topAlpha: hero.topAlpha }));
    if (width > 832) check(`${at}: the portrait stands clear of the intro and inside the stage`, hero.found && hero.introLeft - hero.muzzle >= 16 && hero.figLeft >= hero.stageLeft, JSON.stringify({ muzzle: hero.muzzle, introLeft: hero.introLeft, figLeft: hero.figLeft, stageLeft: hero.stageLeft }));
    check(`${at}: the live weighing is the next section, out of the hero`, hero.found && !hero.homeInHero && hero.nextHasHome, JSON.stringify(hero));

    // The headline (large text, 3:1) and the chamber links (small text, 4.5:1) must read against the picture behind
    // them, wherever it lies under them: the box of every line, measured with the glyphs made transparent.
    const boxes = await page.evaluate(() => {
      const rgb = (el) => getComputedStyle(el).color.match(/\d+/g).slice(0, 3).map(Number);
      const box = (el) => { const t = document.createRange(); t.selectNodeContents(el); const rs = [...t.getClientRects()]; const l = Math.min(...rs.map((x) => x.left)), tp = Math.min(...rs.map((x) => x.top));
        return { x: Math.floor(l + scrollX), y: Math.floor(tp + scrollY), width: Math.ceil(Math.max(...rs.map((x) => x.right)) - l), height: Math.ceil(Math.max(...rs.map((x) => x.bottom)) - tp) }; };
      const lines = [...document.querySelectorAll(".stage-name .ln > span")].map((s) => ({ rect: box(s), rgb: rgb(s.firstElementChild ?? s), large: true, name: s.textContent }));
      const links = [...document.querySelectorAll(".stage-labels a")].map((a) => ({ rect: box(a), rgb: rgb(a), large: false, name: a.textContent }));
      // The glyphs go transparent, not the elements hidden: the floor shadow hangs from the headline and is part of
      // what lies behind the words. The links ease their colour, so the easing is switched off first.
      for (const el of document.querySelectorAll(".stage-name .ln > span, .stage-name em, .stage-labels a")) { el.style.transition = "none"; el.style.color = "transparent"; }
      return [...lines, ...links];
    });
    const weak = [];
    for (const b of boxes) {
      const m = await behind(page, b.rect, b.rgb);
      if (b.large ? m.under3 > 0 : m.under45 > 0) weak.push(`${b.name.trim()}: ${JSON.stringify(m)}`);
    }
    await page.evaluate(() => { for (const el of document.querySelectorAll(".stage-name .ln > span, .stage-name em, .stage-labels a")) { el.style.color = ""; el.style.transition = ""; } });
    check(`${at}: the headline and the chamber links read against the picture behind them`, boxes.length >= 6 && weak.length === 0, weak.join("; "));

    // Every control on the stage shows a focus ring that stands out from the stage (3:1).
    await page.keyboard.press("Tab");
    const rings = await page.evaluate(() => {
      const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
      const L = ([r, g, b]) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
      const ratio = (a, b) => (Math.max(L(a), L(b)) + 0.05) / (Math.min(L(a), L(b)) + 0.05);
      const bg = getComputedStyle(document.querySelector(".hero")).backgroundColor.match(/\d+/g).slice(0, 3).map(Number);
      return [...document.querySelectorAll(".hero a[href], .hero button, .hero [tabindex]")].filter((el) => el.getClientRects().length).map((el) => {
        el.focus();
        const s = getComputedStyle(el);
        return { el: el.textContent.trim().slice(0, 20), visible: el.matches(":focus-visible"), style: s.outlineStyle, width: parseFloat(s.outlineWidth), ratio: +ratio(s.outlineColor.match(/[\d.]+/g).slice(0, 3).map(Number), bg).toFixed(2) };
      });
    });
    check(`${at}: every control on the stage shows a focus ring that stands out from it`, rings.length >= 6 && rings.every((r) => r.visible && r.style !== "none" && r.width >= 2 && r.ratio >= 3), JSON.stringify(rings.filter((r) => !(r.visible && r.style !== "none" && r.width >= 2 && r.ratio >= 3))));
    await ctx.close();
  }
  // With reduced motion the headline's lines do not rise in, and must still be two lines with a space between them.
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: "reduce" });
    const page = await ctx.newPage();
    await page.goto(base + "/", { waitUntil: "networkidle" });
    const name = await page.evaluate(() => { const h = document.querySelector(".stage-name"); return { text: h?.textContent.replace(/\s+/g, " ").trim(), tops: [...(h?.querySelectorAll(".ln") ?? [])].map((l) => Math.round(l.getBoundingClientRect().top)) }; });
    check("with reduced motion the headline keeps its two lines and the space between them", /task before/.test(name.text ?? "") && name.tops.length === 2 && name.tops[1] > name.tops[0], JSON.stringify(name));
    // The floating header bar overlaps the top of the stage; the strip of small type there must start below it.
    // The stage is not a box on the page: it runs edge to edge from the very top, under the header, with square corners.
    const under = [], boxed = [];
    for (let w = 320; w <= 1920; w += w < 1100 ? 20 : 120) {
      await page.setViewportSize({ width: w, height: 800 });
      const r = await page.evaluate(() => {
        const bar = document.querySelector(".head-bar").getBoundingClientRect().bottom;
        const t = document.createRange(); t.selectNodeContents(document.querySelector(".hero-strip"));
        const hero = document.querySelector(".hero"), h = hero.getBoundingClientRect();
        return { bar, text: Math.min(...[...t.getClientRects()].filter((x) => x.width).map((x) => x.top)),
          top: h.top + scrollY, left: h.left, right: h.right, vw: document.documentElement.clientWidth, radius: getComputedStyle(hero).borderTopLeftRadius };
      });
      if (r.text < r.bar + 2) under.push(`${w}px: text at ${r.text.toFixed(1)}, bar ends ${r.bar.toFixed(1)}`);
      if (Math.abs(r.top) > 0.5 || Math.abs(r.left) > 0.5 || Math.abs(r.right - r.vw) > 0.5 || r.radius !== "0px") boxed.push(`${w}px: ${JSON.stringify(r)}`);
    }
    check("the header bar never covers the strip at the top of the stage, 320px to 1920px", under.length === 0, under.slice(0, 6).join("; "));
    check("the stage runs edge to edge from the top of the page, with no corners, 320px to 1920px", boxed.length === 0, boxed.slice(0, 4).join("; "));
    // With reduced motion the portrait does not fade or drift as the page scrolls.
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.evaluate(() => scrollTo(0, innerHeight * 0.6));
    await page.waitForTimeout(300);
    const still = await page.evaluate(() => { let o = 1; for (let el = document.querySelector(".stage-figure"); el && el !== document.body; el = el.parentElement) o *= +getComputedStyle(el).opacity; return o; });
    check("with reduced motion the portrait stays whole as the page scrolls", still === 1, String(still));
    await ctx.close();
  }
  // Scrolling, the portrait fades out slowly and drifts, and the stage dissolves into the page below it: the colour at
  // the foot of the stage is the colour just under it, in both themes, so no bottom edge shows either.
  for (const scheme of ["light", "dark"]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, colorScheme: scheme });
    const page = await ctx.newPage();
    await page.goto(base + "/", { waitUntil: "networkidle" });
    const fade = async () => page.evaluate(() => { let o = 1; const f = document.querySelector(".stage-figure"); for (let el = f; el && el !== document.body; el = el.parentElement) o *= +getComputedStyle(el).opacity; return { o: +o.toFixed(3), t: getComputedStyle(f).transform }; });
    const at0 = await fade();
    const steps = [];
    for (const k of [0.2, 0.4, 0.6]) { await page.evaluate((y) => scrollTo(0, innerHeight * y), k); await page.waitForTimeout(250); steps.push(await fade()); }
    check(`${scheme}: scrolling, the portrait fades out slowly and drifts`, at0.o === 1 && steps[0].o > steps[1].o && steps[1].o > steps[2].o && steps[2].o < 0.75 && steps[2].o > 0 && steps[2].t !== at0.t, JSON.stringify({ at0, steps }));
    const foot = await page.evaluate(() => { const h = document.querySelector(".hero").getBoundingClientRect(); return h.bottom + scrollY; });
    await page.evaluate((y) => scrollTo(0, y - 400), foot);
    await page.waitForTimeout(250);
    const y = Math.round(foot - (await page.evaluate(() => scrollY)));
    // Four rows either side of the foot: a step there is an edge; a gentle slope across them is the fade itself.
    const buf = await page.screenshot({ clip: { x: 0, y: y - 4, width: 64, height: 8 } });
    const seam = await page.evaluate(async (b64) => {
      const img = new Image(); img.src = "data:image/png;base64," + b64; await img.decode();
      const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
      const g = c.getContext("2d"); g.drawImage(img, 0, 0);
      const mean = (y0, y1) => { const d = g.getImageData(0, y0, img.width, y1 - y0).data; const m = [0, 0, 0]; for (let i = 0; i < d.length; i += 4) for (let j = 0; j < 3; j++) m[j] += d[i + j]; return m.map((v) => +(v / (d.length / 4)).toFixed(1)); };
      return { above: mean(0, 4), below: mean(4, 8) };
    }, buf.toString("base64"));
    check(`${scheme}: the stage dissolves into the page, with no bottom edge`, seam.above.every((v, i) => Math.abs(v - seam.below[i]) <= 4), JSON.stringify(seam));
    await ctx.close();
  }
  // The fade lasts: a full screen down, the portrait is still there, fading, and still drifting.
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await ctx.newPage();
    await page.goto(base + "/", { waitUntil: "networkidle" });
    const at = async (k) => { await page.evaluate((y) => scrollTo(0, innerHeight * y), k); await page.waitForTimeout(250);
      return page.evaluate(() => { let o = 1; const f = document.querySelector(".stage-figure"); for (let el = f; el && el !== document.body; el = el.parentElement) o *= +getComputedStyle(el).opacity; return { o: +o.toFixed(3), t: getComputedStyle(f).transform }; }); };
    const [a, b, c] = [await at(0.1), await at(0.8), await at(1.0)];
    check("the portrait's fade lasts more than a screen of scrolling", a.o > 0.9 && b.o > 0.05 && c.o > 0 && c.o < b.o && c.t !== b.t, JSON.stringify({ a, b, c }));
    // The words leave first, one after another and lifting as they go, while the portrait stays; the entrance still plays.
    await page.evaluate(() => scrollTo(0, 0)); await page.waitForTimeout(300);
    const words = async () => page.evaluate(() => [".hero-strip", ".stage-intro", ".stage-name", ".stage-labels"].map((q) => { const cs = getComputedStyle(document.querySelector(q)); return [+(+cs.opacity).toFixed(2), cs.translate]; }));
    const top = await words();
    await page.evaluate(() => scrollTo(0, innerHeight * 0.35)); await page.waitForTimeout(300);
    const mid = await words();
    const fig = await page.evaluate(() => +getComputedStyle(document.querySelector(".stage-figure")).opacity);
    check("the words leave in turn, lifting, before the portrait", top.every(([o]) => o === 1) && mid[0][0] < mid[1][0] && mid[1][0] < mid[2][0] && mid[2][0] < mid[3][0] && mid[1][0] < 0.5 && mid[2][1] !== "none" && fig > 0.85, JSON.stringify({ top, mid, fig }));
    await ctx.close();
  }
  // Sand: a mouse crossing the stage lifts fine grains of sand that drift and fade; once the pointer rests, the grains
  // are gone and nothing is drawn. Touch screens and reduced motion get no sand at all.
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    await ctx.addInitScript(() => {
      const raf = window.requestAnimationFrame.bind(window);
      window.__frames = 0;
      window.requestAnimationFrame = (cb) => { window.__frames++; return raf(cb); };
    });
    const page = await ctx.newPage();
    await page.goto(base + "/", { waitUntil: "networkidle" });
    const lit = () => page.evaluate(() => {
      const c = document.querySelector(".hero .stage-sand");
      if (!c) return { canvas: false, lit: 0 };
      const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
      let lit = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 8) lit++;
      return { canvas: true, lit, under: getComputedStyle(c).pointerEvents === "none" && c.getAttribute("aria-hidden") === "true" };
    });
    await page.mouse.move(380, 300);
    await page.mouse.move(820, 520, { steps: 24 });
    await page.waitForTimeout(120);
    const moving = await lit();
    check("a mouse crossing the stage lifts grains of sand", moving.canvas && moving.under && moving.lit >= 12, JSON.stringify(moving));
    await page.waitForTimeout(2600);
    const before = await page.evaluate(() => window.__frames);
    await page.waitForTimeout(1000);
    const rested = { ...(await lit()), frames: (await page.evaluate(() => window.__frames)) - before };
    check("the sand settles and the stage asks for no frames once the pointer rests", rested.lit === 0 && rested.frames === 0, JSON.stringify(rested));
    await ctx.close();
    for (const [label, opts] of [["a touch screen", { hasTouch: true, isMobile: true, viewport: { width: 820, height: 1180 } }], ["reduced motion", { reducedMotion: "reduce", viewport: { width: 1280, height: 800 } }]]) {
      const c2 = await browser.newContext(opts);
      const p2 = await c2.newPage();
      await p2.goto(base + "/", { waitUntil: "networkidle" });
      check(`no sand on ${label}`, (await p2.locator(".stage-sand").count()) === 0);
      await c2.close();
    }
  }
}

// 4d. Scrolling Home stays light: the marquee's speed-up re-times its animations only when the speed has changed
// noticeably, not on every frame (each change sends the animation back to the main thread).
{
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  await ctx.addInitScript(() => {
    window.__rate = 0;
    const d = Object.getOwnPropertyDescriptor(Animation.prototype, "playbackRate");
    Object.defineProperty(Animation.prototype, "playbackRate", { get() { return d.get.call(this); }, set(v) { window.__rate++; d.set.call(this, v); }, configurable: true });
  });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.locator("[data-marquee]").scrollIntoViewIfNeeded();
  await page.waitForTimeout(2500);
  const n = await page.evaluate(() => document.querySelector("[data-marquee]").getAnimations().length || 1);
  await page.evaluate(() => { window.__rate = 0; });
  await page.mouse.move(640, 400);
  for (let i = 0; i < 12; i++) { await page.mouse.wheel(0, i % 2 ? -120 : 120); await page.waitForTimeout(30); }
  await page.waitForTimeout(2800);
  const sets = await page.evaluate(() => window.__rate) / n;
  check("the marquee's scroll speed-up re-times its animations sparingly", sets > 0 && sets <= 30, `${sets} changes per animation`);
  await ctx.close();
}

// 5. Every ledger vector through the browser verifier, against the manifest.
{
  const page = await browser.newPage();
  await page.goto(base + "/ledger/", { waitUntil: "networkidle" });
  const vdir = join(repo, "hieroglyphics", "ledger", "vectors");
  const manifest = JSON.parse(readFileSync(join(vdir, "manifest.json"), "utf8"));
  let agree = 0;
  const off = [];
  for (const v of manifest.vectors) {
    const text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(readFileSync(join(vdir, v.file)));
    const anchor = v.anchor ? `${v.anchor.seq}:${v.anchor.hash}` : "";
    await page.evaluate(([t, a]) => {
      document.querySelector("[data-text]").value = t;
      document.querySelector("[data-anchor]").value = a;
    }, [text, anchor]);
    // A textarea turns CRLF into LF, so CRLF bytes are covered by the Python and Node vector tests, not here.
    await page.click("[data-verifier] button[type=submit]");
    await page.waitForFunction(() => document.querySelector("[data-out]")?.textContent, null, { timeout: 3000 });
    const code = await page.getAttribute("[data-out]", "data-code");
    const got = code === "ok" ? null : code;
    if ((got === null) === v.expect.valid && got === v.expect.code) agree++;
    else off.push(`${v.name}: got ${got}, want ${v.expect.code}`);
    await page.evaluate(() => { const o = document.querySelector("[data-out]"); o.textContent = ""; o.dataset.code = ""; });
  }
  check(`browser verifier on ${manifest.vectors.length} vectors`, off.length === 0, `${agree} agree; ${off.join("; ")}`);
  // Keyboard: choose a tampered sample and verify.
  await page.focus("[data-sample]");
  await page.selectOption("[data-sample]", "reordered");
  await page.focus("[data-verifier] button[type=submit]");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.querySelector("[data-out]")?.textContent);
  const cls = await page.getAttribute("[data-out]", "class");
  check("verifier from keyboard detects tampering", /bad/.test(cls ?? ""), cls ?? "");
  await page.close();
}

// 6. Catalog search from the keyboard.
{
  const page = await browser.newPage();
  await page.goto(base + "/canon/", { waitUntil: "networkidle" });
  await page.focus("#q");
  await page.keyboard.type("migration");
  await page.waitForFunction(() => document.querySelectorAll("[data-results] li").length > 0, null, { timeout: 4000 }).catch(() => {});
  const n = await page.$$eval("[data-results] li", (l) => l.length);
  const count = await page.textContent("[data-count]");
  check("search finds results", n > 0, `${n}: ${count}`);
  await page.close();
}

// 6b. Quick search from the header, by keyboard only, in both themes: "/" opens it, results come from the site
// index and the catalog, the arrows move through them, Escape closes on the first press, Ctrl+K reopens it, Enter
// opens the chosen result, and axe passes with the dialog open. Without JavaScript the link goes to the catalog.
for (const scheme of ["light", "dark"]) {
  const ctx = await browser.newContext({ colorScheme: scheme });
  const page = await ctx.newPage();
  await page.goto(base + "/declarations/", { waitUntil: "networkidle" });
  await page.keyboard.press("/");
  await page.waitForSelector(".qs[open]", { timeout: 4000 });
  const focused = await page.evaluate(() => !!document.activeElement?.matches("[data-qs-input]"));
  await page.keyboard.type("release");
  await page.waitForFunction(() => /results?\./.test(document.querySelector("[data-qs-status]")?.textContent ?? ""), null, { timeout: 4000 }).catch(() => {});
  const groups = await page.$$eval(".qs-gh", (els) => els.map((e) => e.textContent ?? ""));
  await settle(page);
  const axe = await new AxeBuilder({ page }).include(".qs").withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  const before = await page.getAttribute("[data-qs-input]", "aria-activedescendant");
  await page.keyboard.press("ArrowDown");
  const after = await page.getAttribute("[data-qs-input]", "aria-activedescendant");
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector(".qs")?.open, null, { timeout: 2000 }).catch(() => {});
  const closed = await page.evaluate(() => !document.querySelector(".qs")?.open);
  await page.keyboard.press("Control+k");
  await page.waitForSelector(".qs[open]", { timeout: 2000 });
  await page.fill("[data-qs-input]", "D03");
  await page.waitForFunction(() => document.querySelector(".qs-o.on")?.getAttribute("href") === "/declarations/#d03", null, { timeout: 4000 }).catch(() => {});
  await page.keyboard.press("Enter");
  await page.waitForURL(/\/declarations\/#d03$/, { timeout: 4000 }).catch(() => {});
  const ok = focused && groups.some((g) => g.startsWith("Canon skills")) && groups.some((g) => g.startsWith("Declarations")) && groups.some((g) => g.startsWith("Catalog skills"))
    && axe.violations.length === 0 && before !== after && closed && page.url().endsWith("/declarations/#d03");
  check(`quick search ${scheme}`, ok, JSON.stringify({ focused, groups, axe: axe.violations.map((v) => v.id), moved: before !== after, closed, url: page.url().replace(base, "") }));
  await ctx.close();
}
{
  const ctx = await browser.newContext({ javaScriptEnabled: false });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "load" });
  const href = await page.getAttribute("[data-qs-open]", "href");
  check("quick search without JavaScript links to the catalog search", href === "/canon/#search", `href=${href}`);
  await ctx.close();
}

// 6c. Details of the quick search: Enter right after typing opens a result for what was typed, not for the previous
// query; the active option carries aria-selected; on a phone the dialog has a close button; and with reduced motion,
// choosing a result on the same page leaves the page at that result (focus does not jump back to the opener).
{
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  await page.goto(base + "/ledger/", { waitUntil: "networkidle" });
  await page.keyboard.press("/");
  await page.waitForSelector(".qs-o.on", { timeout: 4000 });
  const selected = await page.$$eval(".qs-o", (os) => os.filter((o) => o.getAttribute("aria-selected") === "true").map((o) => o.classList.contains("on")));
  await page.keyboard.type("D03");
  await page.keyboard.press("Enter");
  await page.waitForURL(/#d03$/, { timeout: 4000 }).catch(() => {});
  check("quick search Enter right after typing", page.url().endsWith("/declarations/#d03"), page.url().replace(base, ""));
  check("quick search marks the active option selected", selected.length === 1 && selected[0], JSON.stringify(selected));
  await ctx.close();
}
{
  const ctx = await browser.newContext({ viewport: { width: 360, height: 740 } });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.click("[data-qs-open]");
  await page.waitForSelector(".qs[open]", { timeout: 4000 });
  const btn = await page.$("[data-qs-close]");
  const visible = btn ? await btn.isVisible() : false;
  if (btn) await btn.click();
  await page.waitForFunction(() => !document.querySelector(".qs")?.open, null, { timeout: 2000 }).catch(() => {});
  const closed = await page.evaluate(() => !document.querySelector(".qs")?.open);
  check("quick search closes from a button on a phone", visible && closed, `visible=${visible} closed=${closed}`);
  await ctx.close();
}
{
  const ctx = await browser.newContext({ reducedMotion: "reduce" });
  const page = await ctx.newPage();
  await page.goto(base + "/declarations/", { waitUntil: "networkidle" });
  await page.focus("footer a[href='/llms.txt']");
  await page.keyboard.press("Control+k");
  await page.waitForSelector(".qs[open]", { timeout: 4000 });
  await page.keyboard.type("D03");
  await page.waitForFunction(() => document.querySelector(".qs-o.on")?.getAttribute("href") === "/declarations/#d03", null, { timeout: 4000 }).catch(() => {});
  await page.keyboard.press("Enter");
  await page.waitForTimeout(500);
  const top = await page.$eval("#d03", (el) => el.getBoundingClientRect().top);
  const vh = await page.evaluate(() => innerHeight);
  check("quick search stays on a same-page result with reduced motion", top >= -5 && top < vh, `#d03 top=${Math.round(top)} viewport=${vh}`);
  await ctx.close();
}

// 6c. A page at rest costs nothing: once the pointer has stopped and the page has settled, no script keeps asking
// for animation frames, and any animation that loops forever changes only transform or opacity, which the browser
// composites without repainting. The marquee's speed-up loop and the cursor ring's trail used to run every frame for
// as long as the page was open, and a box-shadow pulse repainted Home on every frame.
{
  for (const path of ["/", "/rosetta/", "/canon/", "/install/"]) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    await ctx.addInitScript(() => {
      const raf = window.requestAnimationFrame.bind(window);
      window.__frames = 0;
      window.requestAnimationFrame = (cb) => { window.__frames++; return raf(cb); };
    });
    const page = await ctx.newPage();
    await page.goto(base + path, { waitUntil: "networkidle" });
    await page.mouse.move(640, 400);
    await page.mouse.wheel(0, 900);
    await page.mouse.move(700, 420, { steps: 5 });
    await page.waitForTimeout(3500);
    const before = await page.evaluate(() => window.__frames);
    await page.waitForTimeout(1500);
    const frames = (await page.evaluate(() => window.__frames)) - before;
    const painting = await page.evaluate(() => document.getAnimations()
      .filter((a) => a.playState === "running" && a.effect?.getComputedTiming().iterations === Infinity)
      .flatMap((a) => a.effect.getKeyframes().flatMap((k) => Object.keys(k)))
      .filter((k) => !["offset", "computedOffset", "easing", "composite", "transform", "opacity", "translate", "scale", "rotate"].includes(k)));
    check(`${path} asks for no animation frames at rest`, frames === 0, `${frames} frames in 1.5 s`);
    check(`${path} loops only composited animations`, painting.length === 0, [...new Set(painting)].join(", "));
    await ctx.close();
  }
}

// 6c. The cursor can always be seen. The site hides the system pointer and draws its own dot and ring, so any place
// where those are covered, faint or out of date leaves the reader with no pointer at all: the search dialog sits in
// the top layer above them, the link ring was a 9% tint that vanished on a dark button, a card scrolled under a still
// pointer kept the plain ring, and a newly opened page drew nothing until the mouse moved.
{
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.mouse.move(600, 420, { steps: 4 });
  const under = (x, y) => page.evaluate(([x, y]) => {
    const el = document.elementFromPoint(x, y);
    const ring = document.querySelector(".cursor-ring");
    return { on: document.documentElement.classList.contains("cursor-on"), native: el ? getComputedStyle(el).cursor : "",
      ring: ring?.className ?? "", edge: ring ? getComputedStyle(ring).boxShadow : "none" };
  }, [x, y]);

  await page.keyboard.press("/");
  await page.waitForSelector(".qs[open]");
  const box = await page.locator(".qs[open]").boundingBox();
  const qx = box.x + box.width / 2, qy = box.y + Math.min(box.height - 20, 140);
  await page.mouse.move(qx, qy, { steps: 4 });
  await page.waitForTimeout(150);
  const inDialog = await under(qx, qy);
  check("the pointer shows inside the search dialog", inDialog.native !== "none" && !inDialog.on, JSON.stringify(inDialog));
  await page.keyboard.press("Escape");
  await page.mouse.move(620, 430, { steps: 3 });
  await page.waitForTimeout(150);
  check("the drawn cursor comes back once the dialog closes", (await under(620, 430)).on, "");

  const cta = await page.locator(".head-cta").boundingBox();
  const cx = cta.x + 30, cy = cta.y + cta.height / 2;
  await page.mouse.move(cx, cy, { steps: 4 });
  await page.waitForTimeout(400);
  const onDark = await under(cx, cy);
  check("the link ring has an edge that shows on a dark button", /link/.test(onDark.ring) && onDark.edge !== "none", JSON.stringify(onDark));

  const card = page.locator("a.card[data-cursor]").first();
  await card.scrollIntoViewIfNeeded();
  await page.evaluate(() => scrollBy(0, -window.innerHeight));
  await page.waitForTimeout(200);
  const cb = await card.boundingBox();
  const sx = cb.x + 40;
  await page.mouse.move(sx, 300, { steps: 3 });
  await page.waitForTimeout(200);
  await page.evaluate((dy) => scrollBy(0, dy), cb.y - 300 + 20);
  await page.waitForTimeout(400);
  const scrolled = await under(sx, 300);
  check("a card scrolled under a still pointer shows its label", /label/.test(scrolled.ring), JSON.stringify(scrolled));

  await page.evaluate(() => document.dispatchEvent(new PointerEvent("pointermove", { pointerType: "touch", clientX: 10, clientY: 10, bubbles: true })));
  check("a touch or pen hands the system pointer back", !(await under(10, 10)).on, "");
  await page.mouse.move(600, 420, { steps: 2 });

  await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
  await page.waitForTimeout(300);
  const link = page.locator(".site-head a[href^='/']:not([href='/']):not([data-qs-open]):visible").first();
  const lb = await link.boundingBox();
  const lx = Math.round(lb.x + 10), ly = Math.round(lb.y + lb.height / 2);
  await page.mouse.move(lx, ly, { steps: 3 });
  await Promise.all([page.waitForURL((u) => u.pathname !== "/"), page.mouse.click(lx, ly)]);
  await page.waitForLoadState("networkidle");
  const opened = await page.evaluate(() => ({ on: document.documentElement.classList.contains("cursor-on"),
    at: document.querySelector(".cursor-dot")?.style.transform ?? "" }));
  check("a newly opened page draws the cursor where the pointer was, before it moves", opened.on && opened.at === `translate(${lx}px, ${ly}px)`, JSON.stringify({ ...opened, lx, ly }));
  await ctx.close();
}

// 6d. Nothing is cut off on a 320px screen: every visible block of text (and every table and code block) ends inside
// the screen or inside a box that scrolls sideways. A section clips what overflows it, so a wide element there would
// otherwise lose the end of its lines without any scroll bar (the docs pages did, before their grid could shrink).
{
  const FIT = ALL.filter((p) => p !== "/no-such-page/");
  const ctx = await browser.newContext({ viewport: { width: 320, height: 700 }, reducedMotion: "reduce" });
  const page = await ctx.newPage();
  const cut = [];
  for (const f of FIT) {
    await page.goto(base + f, { waitUntil: "load" });
    const bad = await page.evaluate(() => {
      const vw = document.documentElement.clientWidth, out = [];
      for (const el of document.querySelectorAll("main p, main h1, main h2, main h3, main li, main pre, main table, main nav, main dl, main blockquote, footer p, footer li")) {
        const r = el.getBoundingClientRect();
        if (!r.width || getComputedStyle(el).visibility === "hidden" || el.closest(".marquee")) continue;
        let a = el.parentElement, scrolls = false;
        for (; a && a !== document.body; a = a.parentElement) if (/auto|scroll/.test(getComputedStyle(a).overflowX)) { scrolls = true; break; }
        // Text that does not wrap can spill out of its own box (and a clipping slab may hide the spill), so a box whose
        // content is wider than the box fails too, unless the box itself scrolls or clips on purpose.
        const own = /auto|scroll|hidden|clip/.test(getComputedStyle(el).overflowX), right = own ? r.right : Math.max(r.right, r.left + el.scrollWidth);
        if (!scrolls && (right > vw + 1 || r.left < -1 || (!own && el.clientWidth && el.scrollWidth > el.clientWidth + 1))) out.push(`${el.tagName.toLowerCase()}${el.className ? "." + String(el.className).split(" ")[0] : ""} ends at ${Math.round(right)}`);
      }
      // The header row too (it once pushed its buttons 40px past a 320px screen), and the page as a whole.
      const bar = document.querySelector(".head-bar")?.getBoundingClientRect();
      for (const el of document.querySelectorAll(".head-bar > *, .head-end > *")) {
        const r = el.getBoundingClientRect();
        if (bar && r.width && (r.right > bar.right + 1 || r.right > vw + 1)) out.push(`header ${el.tagName.toLowerCase()}.${String(el.className).split(" ")[0]} ends at ${Math.round(r.right)}px, bar at ${Math.round(bar.right)}px`);
      }
      if (document.documentElement.scrollWidth > vw + 1) out.push(`the page scrolls sideways to ${document.documentElement.scrollWidth}px`);
      return out.slice(0, 2);
    });
    if (bad.length) cut.push(`${f}: ${bad.join(", ")}`);
  }
  check(`content fits a 320px screen on ${FIT.length} pages`, cut.length === 0, cut.slice(0, 8).join("; "));
  await ctx.close();
}
// 6e. The header row fits inside its bar from a small phone to the desktop menu, not only at 320px: the menu word and
// the version tag come back at their own widths, and each once pushed the buttons out of the bar (at 375px and 420px).
// Reduced motion, so the intro and the bar's width transition do not hide an overflow while they run; and the exact
// breakpoint edges (25rem, 30rem, 64rem) besides the steps.
{
  const ctx = await browser.newContext({ viewport: { width: 320, height: 700 }, reducedMotion: "reduce" });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "load" });
  const widths = [];
  for (let w = 320; w <= 1100; w += w < 520 ? 10 : 30) widths.push(w);
  widths.push(400, 401, 480, 481, 1024, 1025);
  const over = [];
  for (const w of widths.sort((a, b) => a - b)) {
    await page.setViewportSize({ width: w, height: 700 });
    const r = await page.evaluate(() => {
      const bar = document.querySelector(".head-bar").getBoundingClientRect();
      let right = 0;
      for (const el of document.querySelectorAll(".head-bar > *, .head-end > *")) { const b = el.getBoundingClientRect(); if (b.width) right = Math.max(right, b.right); }
      return { iw: innerWidth, bar: bar.right, right, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
    });
    if (r.iw !== w) over.push(`${w}px: the window was ${r.iw}px`);
    else if (r.right > r.bar + 1 || r.sw > r.cw + 1) over.push(`${w}px: header ends at ${Math.round(r.right)}px, bar at ${Math.round(r.bar)}px, page ${r.sw}px`);
  }
  check(`the header row fits its bar at ${widths.length} widths from 320px to 1100px, breakpoint edges included`, over.length === 0, over.slice(0, 6).join("; "));
  await ctx.close();
}

// 7. Reduced motion shows the final state with no transition.
{
  const ctx = await browser.newContext({ reducedMotion: "reduce" });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "networkidle" });
  const home = await page.evaluate(() => ({
    motion: document.documentElement.classList.contains("motion"),
    hidden: document.querySelectorAll(".rv").length,
    running: document.getAnimations().filter((a) => a.playState === "running").length,
    rise: getComputedStyle(document.querySelector(".rise .ln > span")).animationName,
  }));
  check("reduced motion", !home.motion && home.hidden === 0 && home.running === 0 && home.rise === "none", JSON.stringify(home));
  // The scales do not swing: while the engine weighs they hold still, and the answer moves them in one step.
  await page.goto(base + "/weighing/", { waitUntil: "networkidle" });
  const beamOf = () => page.$eval("#weigh .bal-beam", (el) => { const m = new DOMMatrix(getComputedStyle(el).transform); return Math.atan2(m.b, m.a) * 180 / Math.PI; });
  await page.route("**/api/assess/", async (r) => { await new Promise((ok) => setTimeout(ok, 900)); await r.continue(); }, { times: 1 });
  await page.fill("#weigh-task", "drop the production users table");
  await page.click("#weigh button[type=submit]");
  const held = [];
  for (let i = 0; i < 3; i++) { await page.waitForTimeout(150); held.push(await beamOf()); }
  await page.waitForFunction(() => document.querySelector("#weigh")?.dataset.level === "critical", null, { timeout: 5000 }).catch(() => {});
  const landed = await beamOf();
  const still = Math.max(...held) - Math.min(...held) < 0.01 && Math.abs(landed + 20) < 0.01;
  check("reduced motion: the scales hold still while weighing and land in one step", still, `${held.map((a) => a.toFixed(2)).join(" ")} -> ${landed.toFixed(2)}`);
  await page.hover(".wordmark");
  await page.waitForTimeout(150);
  const wm = await page.$eval(".mark-tile", (el) => ({ transform: getComputedStyle(el).transform, turn: getComputedStyle(el).transitionDuration, sweep: getComputedStyle(el, "::after").transitionDuration }));
  check("reduced motion: the header mark does not turn or shine on hover", wm.transform === "none" && wm.turn === "0s" && wm.sweep === "0s", JSON.stringify(wm));
  await ctx.close();
}

// 7b. The glass and the paper. The minifier once kept only -webkit-backdrop-filter, which Chromium ignores, and a
// view-transition-name on the header made it a backdrop root, so the header had no blur at all; and a page printed
// before it was scrolled had blank sections where blocks waited to be revealed.
{
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await ctx.newPage();
  await page.goto(base + "/", { waitUntil: "load" });
  const glass = await page.evaluate(() => {
    const bar = document.querySelector(".head-bar");
    const roots = [];
    for (let a = bar.parentElement; a && a !== document.documentElement; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.viewTransitionName !== "none" || s.filter !== "none" || Number(s.opacity) < 1) roots.push(a.tagName.toLowerCase() + "." + a.className);
    }
    return { blur: getComputedStyle(bar).backdropFilter, roots };
  });
  check("the header bar blurs what passes beneath it", /blur/.test(glass.blur) && glass.roots.length === 0, JSON.stringify(glass));
  await page.keyboard.press("Control+k");
  await page.waitForSelector("dialog.qs[open]");
  const qs = await page.evaluate(() => [getComputedStyle(document.querySelector("dialog.qs")).backdropFilter, getComputedStyle(document.querySelector("dialog.qs"), "::backdrop").backdropFilter]);
  check("the search dialog and its backdrop blur the page", qs.every((v) => /blur/.test(v)), JSON.stringify(qs));
  await page.keyboard.press("Escape");
  await page.emulateMedia({ media: "print" });
  const waiting = await page.evaluate(() => document.querySelectorAll(".rv, main .glyph use").length);
  const hidden = await page.evaluate(() => [...document.querySelectorAll(".rv, main .glyph use")].filter((e) => getComputedStyle(e).opacity === "0" || getComputedStyle(e).fillOpacity === "0").length);
  check("a printed page shows every block that waits to be revealed or carved", waiting > 20 && hidden === 0, `${hidden} of ${waiting} hidden`);
  await ctx.close();
  // Printed from the dark theme, every text still reads against what is behind it on paper: the page keeps its
  // fills (print-color-adjust: exact), and the tokens turn light.
  const dark = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const dp = await dark.newPage();
  await dp.addInitScript(() => localStorage.setItem("theme", "dark"));
  await dp.goto(base + "/weighing/", { waitUntil: "load" });
  await dp.emulateMedia({ media: "print" });
  const pale = await dp.evaluate(() => {
    // rgb()/rgba() give 0-255; color-mix() results come back as color(srgb r g b / a) with 0-1 values.
    const rgba = (c) => { const k = c.startsWith("color(") ? 255 : 1; const m = c.replace(/^color\(srgb/, "").match(/[\d.]+/g).map(Number); return { r: m[0] * k, g: m[1] * k, b: m[2] * k, a: m.length > 3 ? m[3] : 1 }; };
    const lum = ({ r, g, b }) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
    const bgOf = (el) => { for (let a = el; a; a = a.parentElement) { const c = rgba(getComputedStyle(a).backgroundColor); if (c.a > 0.5) return c; } return { r: 255, g: 255, b: 255 }; };
    const out = [];
    if (getComputedStyle(document.documentElement).printColorAdjust !== "exact") out.push("fills are not kept");
    for (const el of document.querySelectorAll("main *")) {
      if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
      const s = getComputedStyle(el);
      if (s.display === "none" || s.visibility === "hidden" || el.closest(".visually-hidden")) continue;
      const a = lum(rgba(s.color)), b = lum(bgOf(el));
      const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      if (ratio < 3) out.push(`${el.tagName.toLowerCase()}.${el.className} ${s.color} ${ratio.toFixed(2)}`);
    }
    return out;
  });
  check("a page printed from the dark theme has readable text throughout", pale.length === 0, pale.slice(0, 4).join("; "));
  await dark.close();
}

// 7c. Two minifier traps, read from the built CSS. A selector list that holds a :has() selector is dropped whole
// by a browser without :has(), fallback and all; and `@supports not (a or -webkit-a)` comes out as `not (a)`,
// which matches Safari before 18 although it blurs.
{
  const dir = join(here, "..", "dist", "_astro");
  const css = readdirSync(dir).filter((f) => f.endsWith(".css")).map((f) => readFileSync(join(dir, f), "utf8")).join("\n");
  const top = (sel) => { const parts = []; let depth = 0, cur = ""; for (const ch of sel) { if (ch === "(") depth++; if (ch === ")") depth--; if (ch === "," && depth === 0) { parts.push(cur); cur = ""; } else cur += ch; } parts.push(cur); return parts; };
  const mixed = [...css.matchAll(/([^{};@]+)\{/g)].map((m) => m[1].trim()).filter((sel) => sel.includes(":has(") && top(sel).length > 1 && top(sel).some((p) => !p.includes(":has(")));
  check("no selector list puts a :has() selector beside its fallback", mixed.length === 0, mixed.slice(0, 3).join(" | "));
  check("no @supports not (backdrop-filter …) in the built CSS", !/@supports not \(backdrop-filter/.test(css), "");
}

await browser.close();

// 8. Links and anchors across dist/.
{
  const ids = new Map();
  const idsOf = (file) => {
    if (!ids.has(file)) ids.set(file, new Set([...readFileSync(file, "utf8").matchAll(/\sid="([^"]+)"/g)].map((m) => m[1])));
    return ids.get(file);
  };
  const target = (path) => {
    const clean = decodeURIComponent(path);
    for (const c of [join(dist, clean, "index.html"), join(dist, clean)]) if (existsSync(c) && statSync(c).isFile()) return c;
    return null;
  };
  const broken = [];
  let internal = 0;
  let external = 0;
  for (const f of htmlFiles) {
    const html = readFileSync(f, "utf8");
    for (const m of html.matchAll(/\s(?:href|src)="([^"]+)"/g)) {
      const href = m[1].replace(/&amp;/g, "&");
      if (/^(https?:|mailto:|data:)/.test(href)) { external++; continue; }
      internal++;
      const [path, hash] = href.split("#");
      const file = path ? target(path.startsWith("/") ? path : join(route(f), path)) : f;
      if (!file) { broken.push(`${route(f)} -> ${href}`); continue; }
      if (hash && file.endsWith(".html") && !idsOf(file).has(hash)) broken.push(`${route(f)} -> ${href} (no anchor)`);
    }
  }
  check(`links: ${internal} internal across ${htmlFiles.length} pages (${external} external, not fetched)`, broken.length === 0, broken.slice(0, 15).join("; "));
}

// 9. Headers the local server copies from vercel.json (re-checked on the preview deployment in Phase 5).
{
  const r = await fetch(base + "/");
  await r.arrayBuffer();
  const csp = r.headers.get("content-security-policy") ?? "";
  check("CSP has no unsafe-inline and forbids framing", /script-src 'self'/.test(csp) && !/unsafe-inline/.test(csp) && /frame-ancestors 'none'/.test(csp), csp);
  for (const h of ["strict-transport-security", "x-content-type-options", "referrer-policy", "permissions-policy"]) check(`header ${h}`, !!r.headers.get(h));
}

stop();
console.log(passes.map((p) => `ok   ${p}`).join("\n"));
if (failures.length) {
  console.error(failures.map((f) => `FAIL ${f}`).join("\n"));
  console.error(`e2e: ${failures.length} failed, ${passes.length} passed`);
  process.exit(1);
}
console.log(`e2e: ${passes.length} checks passed`);
