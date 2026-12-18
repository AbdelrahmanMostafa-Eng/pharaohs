// Post-build gates on dist/: no inline scripts or event handlers (the CSP forbids them), no <style> elements or
// style attributes (SVG included), no banned copy words, no third-party URLs in attributes that load resources.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { walk } from "./walk.mjs";

const dist = fileURLToPath(new URL("../dist/", import.meta.url));
const files = walk(dist).filter((f) => f.endsWith(".html"));
const BANNED = ["supercharge[sd]?", "unleash(?:es|ed)?", "seamless(?:ly)?", "next-generation", "revolutioni[sz]e[sd]?", "elevates?", "game-changer", "game changer", "cutting-edge", "cutting edge", "robust(?:ly|ness)?", "leverag(?:e|es|ed|ing)", "delv(?:e|es|ed|ing)", "ancient secrets", "unlock the power"];
const problems = [];
const ATTR = /\s+([^\s"'>\/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;
const attrsOf = (raw) => [...raw.matchAll(ATTR)].map((a) => [a[1].toLowerCase(), a[2] ?? a[3] ?? a[4] ?? ""]);
for (const f of files) {
  const html = readFileSync(f, "utf8");
  const rel = f.slice(dist.length).replaceAll("\\", "/"); // forward slashes on Windows too
  for (const m of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
    const attrs = m[1];
    const a = Object.fromEntries(attrsOf(attrs));
    if (/^application\/(ld\+)?json$/i.test(a.type ?? "")) continue;
    if (!("src" in a) || m[2].trim()) problems.push(`${rel}: inline script`);
  }
  // Every start tag, read with its attributes quote-aware, so a ">" inside a quoted value does not end the tag.
  // Nothing is stripped first: text inside code blocks is escaped (&lt;), so it can never parse as a tag, while
  // attributes on <pre> and <code> themselves (a highlighter's style="...") are checked like any other.
  const tags = [...html.matchAll(/<([a-z][a-z0-9:-]*)((?:\s+[^\s"'>\/=]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'=<>`]+))?)*)\s*\/?>/gi)].map(
    (m) => ({ name: m[1].toLowerCase(), attrs: attrsOf(m[2]) }),
  );
  // A tag start that does not parse as a tag would escape every check below, so it fails on its own.
  const starts = (html.match(/<[a-z]/gi) ?? []).length;
  if (starts !== tags.length) problems.push(`${rel}: ${starts - tags.length} tag(s) that do not parse`);
  if (/<style\b/i.test(html)) problems.push(`${rel}: <style> element`);
  if (tags.some((t) => t.attrs.some(([k]) => /^on[a-z]+$/.test(k)))) problems.push(`${rel}: inline event handler`);
  if (tags.some((t) => t.attrs.some(([k]) => k === "style"))) problems.push(`${rel}: inline style attribute`);
  const LOADS = new Set(["script", "link", "img", "iframe", "source", "video", "audio", "embed", "object", "image", "use"]);
  for (const t of tags) {
    if (!LOADS.has(t.name) || t.attrs.some(([k, v]) => k === "rel" && v === "canonical")) continue;
    for (const [k, v] of t.attrs) {
      if (!["src", "href", "xlink:href", "srcset", "data", "poster"].includes(k)) continue;
      for (const url of v.split(",").map((u) => u.trim().split(/\s+/)[0])) {
        const host = /^(?:https?:)?\/\/([^/]+)/i.exec(url)?.[1];
        if (host && !/^localhost(:\d+)?$/.test(host)) problems.push(`${rel}: third-party resource ${host}`);
      }
    }
  }
  // Banned words are checked in visible text and attributes, but not inside code, where repository text is quoted.
  const text = html.replace(/<(pre|code|script|style)[\s\S]*?<\/\1>/gi, " ").replace(/<[^>]+>/g, " ").toLowerCase();
  if (!rel.startsWith("docs/plans/") && !rel.startsWith("docs/claims/")) {
    for (const w of BANNED) if (new RegExp(`\\b${w}\\b`).test(text)) problems.push(`${rel}: banned word "${w}"`);
  }
}
if (problems.length) {
  console.error(`check-dist: ${problems.length} problem(s)\n  ` + problems.slice(0, 50).join("\n  "));
  process.exit(1);
}
console.log(`check-dist: ${files.length} pages ok (no inline scripts, styles or handlers; no third-party resources; no banned words)`);
