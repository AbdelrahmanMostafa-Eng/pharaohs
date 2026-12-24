// Typed access to the generated data in src/data/. Every number on the site is read through `claim()` or
// `fromClaim()`, which fail the build if the claims ledger does not hold the value.
import claimsJson from "../data/claims.json";
import chambersJson from "../data/chambers.json";
import metaJson from "../data/meta.json";

export interface Claim {
  id: string;
  claim: string;
  value: string;
  command: string;
  status: string;
  measured_at: string;
  used_in: string;
}

export const claims: Claim[] = claimsJson;
export const chambers = chambersJson;
export const meta = metaJson;
export const REPO = "https://github.com/AbdelrahmanMostafa-Eng/pharaohs";
export const CLAIMS_URL = "/docs/claims/";

export function claim(id: string): Claim {
  const found = claims.find((c) => c.id === id);
  if (!found) throw new Error(`claims.md has no row ${id}`);
  return found;
}

/** Pull one figure out of a claim's value by pattern; the build fails if the claim no longer says it. */
export function fromClaim(id: string, pattern: RegExp, group = 1): string {
  const c = claim(id);
  const match = c.value.match(pattern);
  if (!match || match[group] === undefined) throw new Error(`${id} value "${c.value}" does not match ${pattern}`);
  return match[group];
}

export const claimHref = (id: string) => `${CLAIMS_URL}#claim-${id.toLowerCase()}`;

export const fmt = (n: number) => n.toLocaleString("en-US");

export const STAGES = [
  { name: "Assess", ledger: "assess", note: "level, mode, controls" },
  { name: "Frame", ledger: "plan", note: "task contract, non-goals" },
  { name: "Plan", ledger: "plan · authorize", note: "checks and rollbacks" },
  { name: "Build", ledger: "execute", note: "tested changes" },
  { name: "Review", ledger: "verify", note: "reviewers who did not write it" },
  { name: "Verify", ledger: "verify", note: "commands and outputs" },
  { name: "Ship", ledger: "approve · release", note: "approval, release record" },
  { name: "Reflect", ledger: "—", note: "lessons into tests and docs" },
] as const;

export const NAV = [
  { href: "/", label: "Home" },
  { href: "/declarations/", label: "Declarations" },
  { href: "/weighing/", label: "The Weighing" },
  { href: "/ledger/", label: "Ledger" },
  { href: "/canon/", label: "Canon" },
  { href: "/rosetta/", label: "Rosetta" },
  { href: "/docs/", label: "Docs" },
  { href: "/trust/", label: "Trust" },
] as const;

// The header: the five chambers in a menu, each with its sign, then the plain links.
export const CHAMBER_NAV = [
  { href: "/declarations/", label: "Declarations", sign: "feather", desc: "What the agent must be able to say" },
  { href: "/weighing/", label: "The Weighing", sign: "heart", desc: "The live risk check and its scoreboard" },
  { href: "/ledger/", label: "Ledger", sign: "palette", desc: "The record a reviewer can verify" },
  { href: "/canon/", label: "Canon", sign: "djed", desc: "Curated skills and the full catalog" },
  { href: "/rosetta/", label: "Rosetta", sign: "cartouche", desc: "One set of declarations, many agents" },
] as const;
export const HEAD_LINKS = [
  { href: "/install/", label: "Install", exact: true },
  { href: "/docs/method/", label: "Method", exact: true },
  { href: "/docs/", label: "Docs", exact: false },
  { href: "/trust/", label: "Trust", exact: false },
] as const;
