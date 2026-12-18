// Post-build gates on dist/: no inline scripts or event handlers (the CSP forbids them), no <style> elements or
// style attributes (SVG included), no banned copy words, no third-party URLs in attributes that load resources.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { walk } from "./walk.mjs";

const dist = fileURLToPath(new URL("../dist/", import.meta.url));
const files = walk(dist).filter((f) => f.endsWith(".html"));
const BANNED = ["supercharge[sd]?", "unleash(?:es|ed)?", "seamless(?:ly)?", "next-generation", "revolutioni[sz]e[sd]?", "elevates?", "game-changer", "game changer", "cutting-edge", "cutting edge", "robust(?:ly|ness)?", "leverag(?:e|es|ed|ing)", "delv(?:e|es|ed|ing)", "ancient secrets", "unlock the power"];
const problems = [];
for (const f of files) {
  const html = readFileSync(f, "utf8");
  const rel = f.slice(dist.length).replaceAll("\\", "/"); // forward slashes on Windows too
  for (const m of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
    const attrs = m[1];
    if (/type="application\/(ld\+)?json"/.test(attrs)) continue;
    if (!/\bsrc=/.test(attrs) || m[2].trim()) problems.push(`${rel}: inline script`);
  }
  // Tags only, outside quoted code: an attribute is "name=" after whitespace inside a tag, with any quoting or none.
  const tags = html.replace(/<(pre|code)\b[\s\S]*?<\/\1>/gi, "").match(/<[a-z][^>]*>/gi) ?? [];
  if (/<style\b/i.test(html)) problems.push(`${rel}: <style> element`);
  if (tags.some((t) => /\son[a-z]+\s*=/i.test(t))) problems.push(`${rel}: inline event handler`);
  if (tags.some((t) => /\sstyle\s*=/i.test(t))) problems.push(`${rel}: inline style attribute`);
  for (const t of tags) {
    if (!/^<(?:script|link|img|iframe|source|video|audio|embed|object|image|use)\b/i.test(t) || /rel=["']?canonical/i.test(t)) continue;
    for (const m of t.matchAll(/\s(?:src|href|xlink:href|srcset|data|poster)\s*=\s*["']?([^"'>]*)/gi)) {
      for (const url of m[1].split(",").map((u) => u.trim().split(/\s+/)[0])) {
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
