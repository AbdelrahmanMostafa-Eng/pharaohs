import { NAV } from "../lib/data";
import { allDocs } from "../lib/docs";
import { chambers } from "../lib/data";

export async function GET({ site }: { site: URL }) {
  const paths = [
    ...NAV.map((n) => n.href),
    ...(await allDocs()).map((d) => `/docs/${d.id}/`),
    ...chambers.canon.skills.map((s) => `/canon/${s.id}/`),
  ];
  const body = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${[...new Set(paths)].map((p) => `  <url><loc>${new URL(p, site).href}</loc></url>`).join("\n")}\n</urlset>\n`;
  return new Response(body, { headers: { "Content-Type": "application/xml" } });
}
