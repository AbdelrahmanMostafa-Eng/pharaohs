// Every file under a directory, depth first. Shared by the build checks and the end-to-end test.
import { readdirSync, statSync } from "node:fs";
import { join } from "node:path";

export const walk = (d) => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? walk(join(d, f)) : [join(d, f)]));
