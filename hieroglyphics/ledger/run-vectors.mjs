// Run verify.js against every vector in ./vectors and exit 1 on any disagreement with the manifest.
// Usage: node hieroglyphics/ledger/run-vectors.mjs [--json]
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { verifyLedger } from "./verify.js";

const here = dirname(fileURLToPath(import.meta.url));
const vectors = join(here, "vectors");
const manifest = JSON.parse(readFileSync(join(vectors, "manifest.json"), "utf8"));
const results = [];
let failed = 0;
for (const vector of manifest.vectors) {
  const text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(readFileSync(join(vectors, vector.file)));
  const result = await verifyLedger(text, { anchor: vector.anchor });
  const got = { valid: result.valid, code: result.error?.code ?? null, line: result.error?.line ?? null };
  const ok = got.valid === vector.expect.valid && got.code === vector.expect.code && got.line === vector.expect.line;
  if (!ok) failed += 1;
  results.push({ name: vector.name, ok, got, expect: vector.expect });
}
if (process.argv.includes("--json")) {
  console.log(JSON.stringify({ total: results.length, failed, results }));
} else {
  for (const r of results) if (!r.ok) console.log(`FAIL ${r.name}: got ${JSON.stringify(r.got)}, expected ${JSON.stringify(r.expect)}`);
  console.log(`verify.js: ${results.length - failed} of ${results.length} vectors as expected`);
}
process.exit(failed ? 1 : 0);
