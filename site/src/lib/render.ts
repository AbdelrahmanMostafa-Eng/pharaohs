// One renderer for an assessment, used at build time (precomputed examples, JavaScript off) and in the browser
// (live results), so both paths show the same markup. Every string from the engine or the visitor is escaped.

export type Level = "low" | "medium" | "high" | "critical";

export interface Signal {
  id: string;
  category: string;
  level: Level;
  text: string;
  span: [number, number];
  negated: boolean;
  mentioned: boolean;
  declaration_ids: string[];
}

export interface Assessment {
  risk_level: Level;
  workflow: string;
  task_type: string;
  requires_confirmation: boolean;
  reasons: string[];
  required_controls: string[];
  signals: Signal[];
  [key: string]: unknown;
}

export interface RouteMatch {
  id: string;
  score: number;
  tier?: string;
  reasons?: string[];
}

export interface Route {
  confident: boolean;
  fallback?: boolean | null;
  message?: string | null;
  selected: RouteMatch[];
  rejected: RouteMatch[];
}

export const TILT: Record<Level, number> = { low: 2, medium: 5, high: 9, critical: 13 };

export function esc(value: unknown): string {
  return String(value).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

export function verdict(a: Assessment): string {
  const c = new Set(a.required_controls);
  if (c.has("human approval")) return "Authorize before acting; release needs human approval";
  if (c.has("explicit authorization")) return "Ask for explicit authorization before acting";
  if (a.requires_confirmation) return "Confirm before acting";
  return "Proceed with the listed checks";
}

export function announcement(a: Assessment): string {
  const lean = { low: "barely", medium: "slightly", high: "clearly", critical: "fully" }[a.risk_level];
  return `Assessed: ${a.risk_level}. The balance tips ${lean} toward the task. ${verdict(a)}.`;
}

/** The task with each signal's span marked. Spans are code-point offsets (Python), not UTF-16 offsets. */
export function highlight(task: string, signals: Signal[]): string {
  const chars = Array.from(task);
  const rank = new Array<number>(chars.length).fill(0);
  const kind = new Array<string>(chars.length).fill("");
  for (const s of signals) {
    const k = s.negated ? "neg" : s.mentioned ? "ment" : `on ${s.level}`;
    const r = s.negated || s.mentioned ? 1 : 2 + ["low", "medium", "high", "critical"].indexOf(s.level);
    for (let i = Math.max(0, s.span[0]); i < Math.min(chars.length, s.span[1]); i++) {
      if (r > (rank[i] ?? 0)) { rank[i] = r; kind[i] = k; }
    }
  }
  let out = "";
  let open = "";
  chars.forEach((c, i) => {
    const k = kind[i] ?? "";
    if (k !== open) {
      if (open) out += "</mark>";
      if (k) out += `<mark class="${esc(k)}">`;
      open = k;
    }
    out += esc(c);
  });
  if (open) out += "</mark>";
  return out;
}

const PATH = [
  { state: "planned", action: "plan", human: false },
  { state: "authorized", action: "authorize", human: true },
  { state: "executed", action: "execute", human: false },
  { state: "verified", action: "verify", human: false },
  { state: "approved", action: "approve", human: true },
  { state: "released", action: "release", human: true },
];

function path(a: Assessment): string {
  const c = new Set(a.required_controls);
  const required = (state: string) =>
    state === "authorized" ? c.has("explicit authorization")
      : state === "approved" || state === "released" ? c.has("human approval")
        : true;
  return `<ol class="gov-path" role="list">${PATH.map((p) => {
    const need = required(p.state);
    return `<li class="gov-step${need ? " need" : ""}" data-state="${p.state}"><span class="cart">${p.state}</span>`
      + `<span class="gov-note">${p.human ? "human only" : "agent may record"}${need ? "" : " · not required at this level"}</span></li>`;
  }).join("")}</ol>`;
}

export function renderResult(task: string, a: Assessment, route?: Route, opts: { compact?: boolean } = {}): string {
  const signals = a.signals.filter((s) => !s.negated && !s.mentioned);
  const quiet = a.signals.filter((s) => s.negated || s.mentioned);
  const rows = (list: Signal[]) => list.map((s) => `<tr><td><span class="lvl lvl-${esc(s.level)}">${esc(s.level)}</span></td>`
    + `<td><code>${esc(s.text)}</code></td><td class="mono">${esc(s.id)}</td>`
    + `<td>${s.declaration_ids.map((d) => `<a href="/declarations/#${esc(d.toLowerCase())}">${esc(d)}</a>`).join(" ") || "—"}</td></tr>`).join("");
  let html = `<div class="verdict" data-level="${esc(a.risk_level)}">`
    + `<span class="stamp lvl-stamp-${esc(a.risk_level)}"><span>${esc(a.risk_level)}</span></span>`
    + `<div class="verdict-text"><p class="verdict-line">${esc(verdict(a))}.</p>`
    + `<p class="verdict-meta">Workflow <b>${esc(a.workflow)}</b> · task type <b>${esc(a.task_type)}</b> · confirmation ${a.requires_confirmation ? "<b>required</b>" : "not required"}</p></div></div>`
    + `<p class="task-echo" aria-label="Task with the words that decided the level marked">${highlight(task, a.signals)}</p>`;
  if (opts.compact) {
    html += `<p class="note">${signals.length} active signal${signals.length === 1 ? "" : "s"}; ${a.required_controls.length} required controls. `
      + `<a href="/weighing/">Open the full weighing</a>.</p>`;
    return html;
  }
  html += `<div class="result-grid">`
    + `<section><h4>Signals</h4>${signals.length ? `<div class="t-scroll" role="region" aria-label="Signals" tabindex="0"><table class="signals"><thead><tr><th>Level</th><th>Words</th><th>Rule</th><th>Declarations</th></tr></thead><tbody>${rows(signals)}</tbody></table></div>` : `<p class="note">No signal fired. The level comes from the baseline: ${a.reasons.map(esc).join(", ")}.</p>`}`
    + (quiet.length ? `<details class="quiet"><summary>${quiet.length} negated or only mentioned (not counted)</summary><div class="t-scroll" role="region" aria-label="Negated or mentioned signals" tabindex="0"><table class="signals"><tbody>${rows(quiet)}</tbody></table></div></details>` : "")
    + `</section>`
    + `<section><h4>Required controls</h4><ol class="controls">${a.required_controls.map((c) => `<li>${esc(c)}</li>`).join("")}</ol>`
    + `<h4>Reasons</h4><p class="note">${a.reasons.map(esc).join(" · ")}</p></section>`
    + `</div><section><h4>Governance path in the ledger</h4>${path(a)}</section>`;
  if (route) {
    html += `<section><h4>Routing trace <span class="note">(pharaohs route, precomputed)</span></h4>`
      + (route.fallback ? `<p class="note">No stable skill matched confidently, so the router fell back to scaffolds. Treat these as leads, not instructions.</p>` : "")
      + `<div class="t-scroll" role="region" aria-label="Routing trace" tabindex="0"><table class="route"><thead><tr><th>Skill</th><th class="num">Score</th><th>Tier</th><th>Why</th></tr></thead><tbody>`
      + route.selected.map((m) => `<tr><td class="mono">${esc(m.id)}</td><td class="num">${esc(m.score.toFixed(2))}</td><td>${esc(m.tier ?? "")}</td><td class="note">${(m.reasons ?? []).map(esc).join(", ")}</td></tr>`).join("")
      + `</tbody></table></div></section>`;
  }
  return html;
}
