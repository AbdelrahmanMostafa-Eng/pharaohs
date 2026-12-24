// Fails the build when the site's generated data and the claims ledger (docs/claims.md) disagree.
// The data in src/data/ is written by tools/site_data.py from the repository; claims.md records command output.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { walk } from "./walk.mjs";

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
const measured = read("measured.json");
const n = (x) => x.toLocaleString("en-US");

const problems = [];
const checked = new Set();
// A fragment matches only as a whole number: "2,942" is not found in "12,942", nor "42 of 42" in "142 of 42".
const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const contains = (value, fragment) => new RegExp(`(?<!\\d|\\d[.,])${escape(fragment)}(?!\\d|[.,]\\d)`).test(value);
const expect = (id, fragment, why) => {
  checked.add(id);
  const value = rows[id];
  if (value === undefined) problems.push(`${id}: missing from docs/claims.md`);
  else if (!contains(value, fragment)) problems.push(`${id}: claims.md says "${value}" but ${why} gives "${fragment}"`);
};

for (const [id, value] of Object.entries(rows)) {
  if (claims[id] !== value) problems.push(`${id}: src/data/claims.json is stale (run python tools/site_data.py)`);
}
const d = chambers.declarations;
expect("C-021", `${d.proven} of ${d.count}`, "hieroglyphics/chambers.json");
const decls = read("declarations.json").declarations;
expect("C-021", `${decls.filter((x) => x.proven).length} of ${decls.length}`, "pharaohs declarations check (declarations.json)");
const dev = chambers.weighing.dev;
expect("C-022", `${dev.under_severe} of ${dev.severe}; ${dev.exact} of ${dev.total}`, "chambers.json weighing.dev");
const test = chambers.weighing.test;
expect("C-023", `${test.under_severe} of ${test.severe}`, "chambers.json weighing.test");
expect("C-023", `${test.exact} of ${test.total}`, "chambers.json weighing.test");
expect("C-024", `${chambers.canon.count} of ${chambers.canon.count}; ${chambers.canon.problems} problems`, "chambers.json canon");
const h = matrix.counts.harnesses;
const f = matrix.counts.floor;
expect("C-029", `verified ${h.verified}, documented ${h.documented}, generic ${h.generic}`, "hieroglyphics/rosetta/matrix.json");
const floorVerified = f.verified ? `, verified ${f.verified}` : "";
expect("C-029", `floor: documented ${f.documented}, generic ${f.generic}${floorVerified}`, "matrix.json floor");
for (const level of ["3", "2", "1"]) expect("C-029", `level ${level}: ${matrix.counts.levels[level]}`, "matrix.json levels");
expect("C-006", n(catalog.count), "registry/skills.json");
const tiers = catalog.skills.reduce((acc, s) => ((acc[s[3]] = (acc[s[3]] ?? 0) + 1), acc), {});
expect("C-007", `${n(tiers.authored ?? 0)}; ${n(tiers.scaffold ?? 0)}`, "registry/skills.json tiers");

// Recomputed from the repository by tools/site_data.py (measured.json).
const exactly = (id, value, why) => {
  checked.add(id);
  if (rows[id] !== value) problems.push(`${id}: claims.md says "${rows[id]}" but ${why} gives "${value}"`);
};
exactly("C-001", String(measured.dependencies), "pyproject.toml dependencies");
checked.add("C-002");
if (!rows["C-002"]?.startsWith(`${n(measured.tests)} (`)) {
  problems.push(`C-002: claims.md says "${rows["C-002"]}" but the test collection (unittest discover -s tests) has ${n(measured.tests)}`);
}
expect("C-012", measured.heldout, "reports/policy/heldout-1-v2.json");
for (const [name, p] of Object.entries(measured.hooks)) {
  expect("C-025", `${name} ${p.catch}`, "evaluation/hooks/results.json");
  expect("C-026", `${name} ${p.false_ask}`, "evaluation/hooks/results.json");
}
expect("C-025", `${measured.hooks.minimal.warned} more warned`, "evaluation/hooks/results.json");

// Checked outside the build, because it needs a full instrumented test run: the Site workflow runs
// `python tools/check_claims.py --coverage`, which fails on a mismatch.
const CHECKED_IN_CI = { "C-003": "tools/check_claims.py --coverage" };
for (const id of Object.keys(CHECKED_IN_CI)) checked.add(id);

// Every claim a page quotes must be checked by one of the above.
const src = fileURLToPath(new URL("../src/", import.meta.url));
const used = new Set();
for (const f of walk(src).filter((f) => /\.(astro|ts|mdx)$/.test(f))) {
  for (const m of readFileSync(f, "utf8").matchAll(/["'`](C-\d{3})["'`]/g)) used.add(m[1]);
}
for (const id of [...used].sort()) if (!checked.has(id)) problems.push(`${id}: quoted by a page but not checked against the repository`);

if (problems.length) {
  console.error("check-data: site data and the claims ledger disagree:\n  " + problems.join("\n  "));
  process.exit(1);
}
console.log(`check-data: ${Object.keys(rows).length} claims; ${used.size} quoted by pages, all checked (${Object.keys(CHECKED_IN_CI).join(", ")} in CI)`);
