// Browser and Node verifier for pharaohs.ledger/v1 (SPEC.md). No dependencies: WebCrypto for SHA-256 and a strict
// JSON parser, because JSON.parse silently keeps the last of two duplicate keys.
//
// verifyLedger(text, { anchor }) -> Promise<{ valid, count, head, error: { code, line, message } | null }>
// It must agree with pharaohs/ledger.py on every vector in ./vectors: same validity, same code, same line.

const FORMAT = "pharaohs.ledger/v1";
const GENESIS = "0".repeat(64);
const FIELDS = ["format", "seq", "time", "task", "actor", "action", "risk", "decision", "declaration_ids",
  "evidence", "tree", "prev_hash", "hash"];
const ACTIONS = ["assess", "plan", "authorize", "execute", "verify", "approve", "release", "note"];
const RISKS = ["low", "medium", "high", "critical"];
const ACTOR_KINDS = ["human", "agent", "tool"];
const DECISIONS = {
  assess: ["allow", "ask", "deny"], note: ["record"], plan: ["record"], execute: ["record"], verify: ["record"],
  authorize: ["allow", "deny"], approve: ["allow", "deny"], release: ["allow", "deny"],
};
const REQUIRES = { plan: null, authorize: "planned", execute: "authorized", verify: "executed", approve: "verified",
  release: "approved" };
const BECOMES = { plan: "planned", authorize: "authorized", execute: "executed", verify: "verified",
  approve: "approved", release: "released" };
const HUMAN_ONLY = new Set(["authorize", "approve", "release"]);
const EVIDENCE_FIELDS = new Set(["command", "exit", "files", "note"]);
const TIME = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?Z$/;
const ANCHOR = /^([0-9]+):([0-9a-f]{64})$/;
export const MAX_DEPTH = 64; // arrays and objects nested deeper than this are a parse problem (SPEC section 2)
const HEX64 = /^[0-9a-f]{64}$/;
const TREE = /^[0-9a-f]{40}(?:[0-9a-f]{24})?$/;
const DECLARATION = /^D[0-9]{2}$/;
const LONE_SURROGATE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/;

class ParseError extends Error {}

// ------------------------------------------------------------------------------------------- strict JSON (I-JSON)

export function parseStrict(text) {
  let i = 0;
  let depth = 0;
  const ws = () => { while (i < text.length && " \t\n\r".includes(text[i])) i++; };
  const fail = (what) => { throw new ParseError(`${what} at ${i}`); };
  const value = () => {
    ws();
    const c = text[i];
    if (c === "{" || c === "[") {
      if (++depth > MAX_DEPTH) fail(`nested deeper than ${MAX_DEPTH} levels`);
      const result = c === "{" ? object() : array();
      depth--;
      return result;
    }
    if (c === '"') return string();
    if (c === "-" || (c >= "0" && c <= "9")) return number();
    for (const [word, result] of [["true", true], ["false", false], ["null", null]]) {
      if (text.startsWith(word, i)) { i += word.length; return result; }
    }
    return fail("unexpected character");
  };
  const object = () => {
    i++;
    const out = {};
    const seen = new Set();
    ws();
    if (text[i] === "}") { i++; return out; }
    for (;;) {
      ws();
      if (text[i] !== '"') fail("expected a key");
      const key = string();
      if (seen.has(key)) fail(`duplicate key ${JSON.stringify(key)}`);
      seen.add(key);
      ws();
      if (text[i++] !== ":") fail("expected ':'");
      Object.defineProperty(out, key, { value: value(), enumerable: true, writable: true, configurable: true });
      ws();
      if (text[i] === ",") { i++; continue; }
      if (text[i] === "}") { i++; return out; }
      fail("expected ',' or '}'");
    }
  };
  const array = () => {
    i++;
    const out = [];
    ws();
    if (text[i] === "]") { i++; return out; }
    for (;;) {
      out.push(value());
      ws();
      if (text[i] === ",") { i++; continue; }
      if (text[i] === "]") { i++; return out; }
      fail("expected ',' or ']'");
    }
  };
  const string = () => {
    const start = i;
    i++;
    for (;;) {
      if (i >= text.length) fail("unterminated string");
      const c = text.charCodeAt(i);
      if (c === 0x22) break;
      if (c < 0x20) fail("control character in string");
      if (c === 0x5c) {
        const e = text[i + 1];
        if (e === "u") {
          if (!/^[0-9a-fA-F]{4}$/.test(text.slice(i + 2, i + 6))) fail("bad \\u escape");
          i += 6;
          continue;
        }
        if (!'"\\/bfnrt'.includes(e) || e === undefined) fail("bad escape");
        i += 2;
        continue;
      }
      i++;
    }
    i++;
    return JSON.parse(text.slice(start, i));
  };
  const number = () => {
    const match = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/.exec(text.slice(i));
    if (!match) fail("bad number");
    i += match[0].length;
    return Number(match[0]);
  };
  const result = value();
  ws();
  if (i !== text.length) fail("trailing characters");
  return result;
}

// ------------------------------------------------------------------------------------------- RFC 8785 (JCS)

export function canonicalize(value) {
  if (value === null || typeof value === "boolean" || typeof value === "string") return JSON.stringify(value);
  if (typeof value === "number") {
    if (!Number.isFinite(value)) throw new ParseError("NaN and Infinity have no JSON form");
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return `[${value.map(canonicalize).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((key) => `${JSON.stringify(key)}:${canonicalize(value[key])}`).join(",")}}`;
}

async function sha256Hex(text) {
  const digest = await globalThis.crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function entryHash(entry) {
  const body = {};
  for (const key of Object.keys(entry)) if (key !== "hash") body[key] = entry[key];
  return sha256Hex(canonicalize(body));
}

// ------------------------------------------------------------------------------------------- entry checks

const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const isInt = (value) => typeof value === "number" && Number.isSafeInteger(value);
const isText = (value) => typeof value === "string" && value !== "";
const exactKeys = (value, keys) => isObject(value) && Object.keys(value).length === keys.length
  && keys.every((key) => Object.hasOwn(value, key));

function hasLoneSurrogate(value) {
  if (typeof value === "string") return LONE_SURROGATE.test(value);
  if (Array.isArray(value)) return value.some(hasLoneSurrogate);
  if (isObject(value)) return Object.keys(value).some((key) => hasLoneSurrogate(key) || hasLoneSurrogate(value[key]));
  return false;
}

function evidenceProblem(items) {
  if (!Array.isArray(items)) return "evidence must be an array";
  for (const [index, item] of items.entries()) {
    const where = `evidence[${index}]`;
    if (!isObject(item) || Object.keys(item).length === 0 || !Object.keys(item).every((k) => EVIDENCE_FIELDS.has(k))) {
      return `${where} must be a non-empty object with only command, exit, files and note`;
    }
    if (Object.hasOwn(item, "command") && !isText(item.command)) return `${where}.command must be a non-empty string`;
    if (Object.hasOwn(item, "exit") && !isInt(item.exit)) return `${where}.exit must be an integer`;
    if (Object.hasOwn(item, "note") && typeof item.note !== "string") return `${where}.note must be a string`;
    if (Object.hasOwn(item, "files")) {
      if (!Array.isArray(item.files)) return `${where}.files must be an array`;
      for (const touched of item.files) {
        if (!(exactKeys(touched, ["path", "sha256"]) && isText(touched.path) && typeof touched.sha256 === "string"
          && HEX64.test(touched.sha256))) {
          return `${where}.files entries must be {path, sha256} with a hex SHA-256`;
        }
      }
    }
  }
  return null;
}

export function entryProblem(entry) {
  if (!isObject(entry)) return "an entry must be a JSON object";
  const missing = FIELDS.find((key) => !Object.hasOwn(entry, key));
  if (missing) return `missing field ${missing}`;
  const extra = Object.keys(entry).filter((key) => !FIELDS.includes(key)).sort();
  if (extra.length) return `unknown field ${extra[0]}`;
  const checks = [
    [entry.format === FORMAT, `format must be ${FORMAT}`],
    [isInt(entry.seq) && entry.seq >= 0, "seq must be a non-negative integer"],
    [typeof entry.time === "string" && TIME.test(entry.time), "time must be UTC RFC 3339"],
    [isText(entry.task), "task must be a non-empty string"],
    [exactKeys(entry.actor, ["kind", "id"]) && ACTOR_KINDS.includes(entry.actor.kind) && isText(entry.actor.id),
      "actor must be {kind: human|agent|tool, id}"],
    [ACTIONS.includes(entry.action), "unknown action"],
    [RISKS.includes(entry.risk), "risk must be low, medium, high or critical"],
  ];
  for (const [passed, message] of checks) if (!passed) return message;
  if (!DECISIONS[entry.action].includes(entry.decision)) {
    return `decision for ${entry.action} must be one of ${DECISIONS[entry.action].join(", ")}`;
  }
  const ids = entry.declaration_ids;
  if (!(Array.isArray(ids) && ids.every((id) => typeof id === "string" && DECLARATION.test(id))
    && ids.every((id, index) => index === 0 || ids[index - 1] < id))) {
    return "declaration_ids must be sorted, unique ids like D01";
  }
  const evidence = evidenceProblem(entry.evidence);
  if (evidence) return evidence;
  const tree = entry.tree;
  if (!(exactKeys(tree, ["hash", "dirty"]) && (tree.hash === null || (typeof tree.hash === "string"
    && TREE.test(tree.hash))) && typeof tree.dirty === "boolean")) {
    return "tree must be {hash: git tree hash or null, dirty: boolean}";
  }
  for (const key of ["prev_hash", "hash"]) {
    if (!(typeof entry[key] === "string" && HEX64.test(entry[key]))) return `${key} must be 64 lowercase hex digits`;
  }
  return null;
}

function stepProblem(entry, states, executors) {
  const { action, task, actor } = entry;
  if (!Object.hasOwn(REQUIRES, action)) return null;
  const current = Object.hasOwn(states, task) ? states[task] : null;
  if (current !== REQUIRES[action]) {
    return ["transition", `${action} needs the task ${REQUIRES[action] ?? "unplanned"}; it is ${current ?? "unplanned"}`];
  }
  if (HUMAN_ONLY.has(action) && actor.kind !== "human") return ["actor", `${action} must be done by a human`];
  if ((action === "verify" || action === "approve") && Object.hasOwn(executors, task) && executors[task] === actor.id) {
    return ["actor", `the executor cannot ${action} their own work`];
  }
  if (entry.decision === "allow" || entry.decision === "record") {
    states[task] = BECOMES[action];
    if (action === "execute") executors[task] = actor.id;
  }
  return null;
}

// ------------------------------------------------------------------------------------------- verification

export function parseAnchor(value) {
  if (typeof value === "string") {
    const match = ANCHOR.exec(value);
    if (!match) throw new Error("an anchor is SEQ:HASH");
    value = { seq: Number(match[1]), hash: match[2] };
  }
  if (!(isObject(value) && isInt(value.seq) && value.seq >= 0)) throw new Error("an anchor needs a non-negative seq");
  if (!(typeof value.hash === "string" && HEX64.test(value.hash))) throw new Error("an anchor needs a hex hash");
  return { seq: value.seq, hash: value.hash };
}

export async function verifyLedger(text, { anchor = null } = {}) {
  const entries = [];
  const states = Object.create(null);
  const executors = Object.create(null);
  const done = (error) => ({
    valid: error === null,
    count: entries.length,
    head: entries.length ? { seq: entries.at(-1).seq, hash: entries.at(-1).hash } : null,
    error,
  });
  const body = text.startsWith("\uFEFF") ? text.slice(1) : text; // one leading BOM is ignored (SPEC section 2)
  const lines = body.split("\n");
  if (lines.at(-1) === "") lines.pop();
  let previous = GENESIS;
  for (const [index, line] of lines.entries()) {
    const number = index + 1;
    let entry;
    try {
      entry = parseStrict(line);
    } catch (error) {
      return done({ code: "parse", line: number, message: `not a JSON object: ${error.message}` });
    }
    if (hasLoneSurrogate(entry)) return done({ code: "parse", line: number, message: "a string holds a lone surrogate" });
    const problem = entryProblem(entry);
    if (problem) return done({ code: "schema", line: number, message: problem });
    if (entry.seq !== index) return done({ code: "seq", line: number, message: `seq is ${entry.seq}, expected ${index}` });
    if (entry.prev_hash !== previous) {
      return done({ code: "link", line: number, message: "prev_hash does not match the previous entry's hash" });
    }
    if (entry.hash !== await entryHash(entry)) {
      return done({ code: "hash", line: number, message: "hash does not match the entry" });
    }
    const step = stepProblem(entry, states, executors);
    if (step) return done({ code: step[0], line: number, message: step[1] });
    previous = entry.hash;
    entries.push(entry);
  }
  if (anchor !== null) {
    if (anchor.seq >= entries.length) {
      return done({ code: "anchor", line: null, message: `the anchored entry ${anchor.seq} is missing: truncated` });
    }
    if (entries[anchor.seq].hash !== anchor.hash) {
      return done({ code: "anchor", line: anchor.seq + 1, message: "the anchored entry's hash differs: rewritten" });
    }
  }
  return done(null);
}
