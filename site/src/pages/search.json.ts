// The site's own search index, built with the site and served as a static file: pages, documents, declarations,
// canon skills and agents. The quick search (scripts/quick-search.ts) adds the full skills catalog from
// /catalog.json. Each item: [kind, title, url, detail, extra words to match].
import { CHAMBER_NAV, chambers } from "../lib/data";
import { allDocs } from "../lib/docs";
import declarations from "../data/declarations.json";
import matrix from "../data/matrix.json";

type Item = [string, string, string, string, string];

export async function GET() {
  const items: Item[] = [
    ["Page", "Home", "/", "Weigh the task before the agent acts", "start overview assess risk check"],
    ...CHAMBER_NAV.map((c): Item => ["Page", c.label, c.href, c.desc, c.sign]),
    ["Page", "Method", "/docs/method/", "How the sprint and the declarations fit together", "sprint stages workflow"],
    ["Page", "Docs", "/docs/", "All documentation, rendered from the repository", "documentation guides"],
    ["Page", "Trust and roadmap", "/trust/", "The trust model, the known limits, the changelog and the roadmap", "limitations changelog roadmap security"],
    ["Page", "Changelog", "/trust/#changelog", "What changed in each release", "release history versions"],
    ["Page", "Claims ledger", "/docs/claims/", "Where every number on this site comes from", "numbers evidence figures"],
    ["Page", "Credits", "/docs/credits/", "Fonts, signs and the work this builds on", "hieroglyphs noto license"],
  ];
  for (const d of await allDocs()) {
    if (items.some((i) => i[2] === `/docs/${d.id}/`)) continue;
    items.push(["Doc", d.title, `/docs/${d.id}/`, d.group, d.id.replace(/[/-]/g, " ")]);
  }
  for (const x of declarations.declarations) {
    items.push(["Declaration", `${x.id} ${x.statement}`, `/declarations/#${x.id.toLowerCase()}`, `${x.severity} · ${x.enforcement} · ${x.category}`, x.rationale]);
  }
  for (const s of chambers.canon.skills) {
    items.push(["Skill", s.title, `/canon/${s.id}/`, `canon · ${s.stage} · ${s.summary}`, s.id.replace(/[._-]/g, " ")]);
  }
  for (const h of matrix.harnesses) {
    items.push(["Agent", h.name, `/rosetta/#${h.id}`, `${h.label} · install with pharaohs install ${h.id}`, h.id]);
  }
  return new Response(JSON.stringify({ items }), { headers: { "Content-Type": "application/json" } });
}
