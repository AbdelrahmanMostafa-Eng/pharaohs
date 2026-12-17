// Fails the build when the site's generated data and the claims ledger (docs/claims.md) disagree.
// The data in src/data/ is written by tools/site_data.py from the repository; claims.md records command output.
import { readFileSync } from "node:fs";

const read = (p) => JSON.parse(readFileSync(new URL(`../src/data/${p}`, import.meta.url), "utf8"));
const ledger = readFileSync(new URL("../../docs/claims.md", import.meta.url), "utf8");
const rows = Object.fromEntries(
  ledger.split("\n").filter((l) => l.startsWith("| C-")).map((l) => {
    const cells = l.split(/(?<!\\)\|/).slice(1, -1).map((c) => c.trim());
    return [cells[0], cells[2]];
  }),
);
const claims = Object.fromEntries(read("claims.json").map((c) => [c.id, c.value]));
const chambers = read("chambers.json");
const matrix = read("matrix.json");
const catalog = read("catalog.json");
const n = (x) => x.toLocaleString("en-US");

const problems = [];
const expect = (id, fragment, why) => {
  const value = rows[id];
  if (value === undefined) problems.push(`${id}: missing from docs/claims.md`);
  else if (!value.includes(fragment)) problems.push(`${id}: claims.md says "${value}" but ${why} gives "${fragment}"`);
};

for (const [id, value] of Object.entries(rows)) {
  if (claims[id] !== value) problems.push(`${id}: src/data/claims.json is stale (run python tools/site_data.py)`);
}
const d = chambers.declarations;
expect("C-021", `${d.proven} of ${d.count}`, "hieroglyphics/chambers.json");
const dev = chambers.weighing.dev;
expect("C-022", `${dev.under_severe} of ${dev.severe}; ${dev.exact} of ${dev.total}`, "chambers.json weighing.dev");
const test = chambers.weighing.test;
expect("C-023", `${test.under_severe} of ${test.severe}`, "chambers.json weighing.test");
expect("C-023", `${test.exact} of ${test.total}`, "chambers.json weighing.test");
expect("C-024", `${chambers.canon.count} of ${chambers.canon.count}; ${chambers.canon.problems} problems`, "chambers.json canon");
const h = matrix.counts.harnesses;
const f = matrix.counts.floor;
expect("C-029", `verified ${h.verified}, documented ${h.documented}, generic ${h.generic}`, "hieroglyphics/rosetta/matrix.json");
expect("C-029", `floor: documented ${f.documented}, generic ${f.generic}`, "matrix.json floor");
for (const level of ["3", "2", "1"]) expect("C-029", `level ${level}: ${matrix.counts.levels[level]}`, "matrix.json levels");
expect("C-006", n(catalog.count), "registry/skills.json");
const tiers = catalog.skills.reduce((acc, s) => ((acc[s[3]] = (acc[s[3]] ?? 0) + 1), acc), {});
expect("C-007", `${n(tiers.authored ?? 0)}; ${n(tiers.scaffold ?? 0)}`, "registry/skills.json tiers");

if (problems.length) {
  console.error("check-data: site data and the claims ledger disagree:\n  " + problems.join("\n  "));
  process.exit(1);
}
console.log(`check-data: ${Object.keys(rows).length} claims, cross-checks ok`);
