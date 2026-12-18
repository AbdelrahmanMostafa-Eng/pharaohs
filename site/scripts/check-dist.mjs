// Post-build gates on dist/: no inline scripts or event handlers (the CSP forbids them), no inline style
// attributes, no banned copy words, no third-party URLs in src/href attributes that load resources.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const dist = fileURLToPath(new URL("../dist/", import.meta.url));
const walk = (d) => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? walk(join(d, f)) : [join(d, f)]));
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
  if (/\son[a-z]+="/i.test(html.replace(/<pre[\s\S]*?<\/pre>|<code[\s\S]*?<\/code>/g, ""))) problems.push(`${rel}: inline event handler`);
  if (/\sstyle="/i.test(html.replace(/<svg[\s\S]*?<\/svg>/g, ""))) problems.push(`${rel}: inline style attribute`);
  for (const m of html.matchAll(/<(?:script|link|img|iframe|source)\b[^>]*\b(?:src|href)="(https?:)?\/\/(?!localhost)([^"/]+)/gi)) {
    if (!/rel="canonical"/.test(m[0])) problems.push(`${rel}: third-party resource ${m[2]}`);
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
