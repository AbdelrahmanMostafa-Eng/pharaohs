import { card } from "../../lib/og";
import { chambers } from "../../lib/data";

const d = chambers.declarations.count;
const CARDS: Record<string, [string, string]> = {
  home: ["Weigh the task before the agent acts.", "pharaohs · a workflow for coding agents"],
  declarations: [`${d} things an agent must be able to say`, "declarations"],
  weighing: ["The Weighing", "the risk check · live engine · benchmark"],
  ledger: ["The record a reviewer can check", "evidence ledger"],
  canon: ["A small canon, an honest catalog", "skills"],
  rosetta: ["One set of declarations, many agents", "rosetta · install per agent"],
  docs: ["Documentation", "rendered from the repository"],
  trust: ["Trust, limits and roadmap", "what to rely on"],
  "social-preview": ["Weigh the task before the agent acts.", "github.com/AbdelrahmanMostafa-Eng/pharaohs"],
};

export function getStaticPaths() {
  return Object.keys(CARDS).map((slug) => ({ params: { slug } }));
}

export function GET({ params }: { params: { slug: string } }) {
  const [title, kicker] = CARDS[params.slug]!;
  const png = params.slug === "social-preview" ? card(title, kicker, 1280, 640) : card(title, kicker);
  return new Response(new Uint8Array(png), { headers: { "Content-Type": "image/png" } });
}
