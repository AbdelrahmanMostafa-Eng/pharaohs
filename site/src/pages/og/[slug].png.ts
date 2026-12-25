import { card } from "../../lib/og";
import { chambers } from "../../lib/data";
import type { GlyphName } from "../../components/Glyph.astro";

const d = chambers.declarations.count;
const CARDS: Record<string, [string, string, GlyphName]> = {
  home: ["Weigh the task before the agent acts.", "pharaohs · a workflow for coding agents", "scales"],
  declarations: [`${d} things an agent must be able to say`, "declarations", "feather"],
  weighing: ["The Weighing", "the risk check · live engine · benchmark", "heart"],
  ledger: ["The record a reviewer can check", "evidence ledger", "palette"],
  canon: ["A small canon, an honest catalog", "skills", "djed"],
  rosetta: ["One set of declarations, many agents", "rosetta · install per agent", "cartouche"],
  docs: ["Documentation", "rendered from the repository", "papyrus"],
  trust: ["Trust, limits and roadmap", "what to rely on", "eye"],
  install: ["One command, any computer", "install pharaohs · macOS, Linux, Windows", "boat"],
  "social-preview": ["Weigh the task before the agent acts.", "github.com/AbdelrahmanMostafa-Eng/pharaohs", "scales"],
};

export function getStaticPaths() {
  return Object.keys(CARDS).map((slug) => ({ params: { slug } }));
}

export function GET({ params }: { params: { slug: string } }) {
  const [title, kicker, sign] = CARDS[params.slug]!;
  const png = params.slug === "social-preview" ? card(title, kicker, sign, 1280, 640) : card(title, kicker, sign);
  return new Response(new Uint8Array(png), { headers: { "Content-Type": "image/png" } });
}
