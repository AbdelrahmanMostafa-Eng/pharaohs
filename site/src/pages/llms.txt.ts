// /llms.txt: a plain-text map of the site for AI agents, generated from the same data as the pages.
import { chambers, claims, meta, NAV, REPO } from "../lib/data";
import matrix from "../data/matrix.json";
import { allDocs } from "../lib/docs";

export async function GET({ site }: { site: URL }) {
  const docs = await allDocs();
  const url = (p: string) => new URL(p, site).href;
  const lines = [
    `# Pharaohs`,
    ``,
    `> A risk-aware engineering workflow for coding agents: assess a task's risk before acting, hold the agent to ${chambers.declarations.count} declarations, and record each step in a hash-chained ledger. Python ${meta.python.replace(">=", "")}+, no runtime dependencies, MIT. Version ${meta.version}.`,
    ``,
    `Key facts (each from docs/claims.md, with the command that reproduces it):`,
    ...claims.filter((c) => ["C-002", "C-021", "C-022", "C-023", "C-029"].includes(c.id)).map((c) => `- ${c.claim}: ${c.value} (${c.id})`),
    ``,
    `The engine is a heuristic. Treat its level as a first pass, and follow the controls it names. Agents with adapters: ${matrix.harnesses.map((h) => h.id).join(", ")}.`,
    ``,
    `## Pages`,
    ...NAV.map((n) => `- [${n.label}](${url(n.href)})`),
    ``,
    `## Documentation`,
    ...docs.map((d) => `- [${d.title}](${url(`/docs/${d.id}/`)})`),
    ``,
    `## Source`,
    `- [Repository](${REPO})`,
    `- [AGENTS.md: rules for coding agents](${REPO}/blob/main/AGENTS.md)`,
    `- [Claims ledger](${url("/docs/claims/")})`,
    ``,
  ];
  return new Response(lines.join("\n"), { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
