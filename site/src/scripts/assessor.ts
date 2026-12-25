// The live assessor. Progressive enhancement over precomputed examples: without JavaScript, or when the function
// fails, the examples (real engine output from build time) remain and a note says why.
import { announcement, renderResult, type Assessment } from "../lib/render";
import { FetchError, fetchJSON, pause } from "../lib/net";

const fmt = (n: number) => n.toLocaleString("en-US");
const LEVELS = new Set(["low", "medium", "high", "critical"]);
const TIMEOUT = 12_000; // the function may run for 10 seconds
const strs = (x: unknown) => Array.isArray(x) && x.every((v) => typeof v === "string");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
/** How far the beam tips toward the heart (degrees, negative is toward the left pan) at each level: twice the CSS
 * --tilt, so the drawing agrees with or without JavaScript. */
const BEAM: Record<string, number> = { low: -4, medium: -8, high: -14, critical: -20 };

/** The scales as a damped spring. While the engine weighs, the target swings from side to side, as a balance does
 * before it settles; once the answer comes, the beam settles on the level and the loop stops, so a page at rest asks
 * for no frames. */
function scales(svg: SVGSVGElement | null, start: string) {
  let angle = BEAM[start] ?? 0, speed = 0, target = angle, swinging = false, frame = 0, last = 0, turn = 0;
  const draw = () => svg?.style.setProperty("--beam", `${angle.toFixed(2)}deg`);
  const step = (now: number) => {
    const dt = last ? Math.min(0.034, (now - last) / 1000) : 1 / 60;
    last = now;
    if (swinging && now >= turn) { target = target > -6 ? -15 : 4; turn = now + 460; }
    speed += (-52 * (angle - target) - 6.2 * speed) * dt; // stiffness and damping: a few swings, then rest
    angle += speed * dt;
    if (!swinging && Math.abs(angle - target) < 0.03 && Math.abs(speed) < 0.05) {
      angle = target; speed = 0; frame = 0; last = 0;
      draw();
      return;
    }
    draw();
    frame = requestAnimationFrame(step);
  };
  const run = () => { if (!frame) frame = requestAnimationFrame(step); };
  draw();
  return {
    /** Stand at a level at once, with no swing (the page opening on a result). */
    set(level: string) { angle = target = BEAM[level] ?? 0; speed = 0; swinging = false; draw(); },
    /** Come to rest at a level. */
    tip(level: string) {
      target = BEAM[level] ?? 0;
      swinging = false;
      if (still || !svg) { angle = target; speed = 0; draw(); return; }
      if (angle !== target || speed !== 0) run();
    },
    /** Swing until tip() is called. */
    swing() {
      if (still || !svg) return;
      swinging = true;
      turn = 0;
      run();
    },
  };
}

/** True when the answer has every field the result card reads, so a half answer is never drawn. */
function isAssessment(x: unknown): x is Assessment {
  if (!x || typeof x !== "object") return false;
  const a = x as Record<string, unknown>;
  return LEVELS.has(a.risk_level as string) && typeof a.workflow === "string" && typeof a.task_type === "string"
    && typeof a.requires_confirmation === "boolean" && strs(a.reasons) && strs(a.required_controls)
    && Array.isArray(a.signals) && a.signals.every((g) => !!g && typeof g === "object");
}

/** What to tell the reader when the engine does not answer. */
function why(error: unknown): string {
  if (!(error instanceof FetchError)) return "the answer could not be shown";
  const said = (error.body as { error?: unknown } | null)?.error;
  switch (error.kind) {
    case "offline": return "you are offline";
    case "timeout": return `no answer within ${TIMEOUT / 1000} seconds`;
    case "network": return "the connection failed";
    case "parse": return "the answer could not be read";
    default:
      if (error.status === 429) return "too many checks in a short time; wait a moment";
      if (error.status < 500 && typeof said === "string") return said.replace(/\.$/, "");
      return `the server had a fault, HTTP ${error.status}`;
  }
}

for (const root of document.querySelectorAll<HTMLElement>("[data-assessor]")) {
  const compact = root.classList.contains("compact");
  const form = root.querySelector<HTMLFormElement>("[data-form]")!;
  const input = form.querySelector("textarea")!;
  const counter = root.querySelector<HTMLElement>("[data-counter]")!;
  const live = root.querySelector<HTMLElement>("[data-live]")!;
  const announce = root.querySelector<HTMLElement>("[data-announce]")!;
  const fallback = root.querySelector<HTMLElement>("[data-fallback]")!;
  const strip = root.querySelector<HTMLOListElement>("[data-strip]")!;
  const examples = [...root.querySelectorAll<HTMLElement>(".result.example")];
  const button = form.querySelector<HTMLButtonElement>("button[type=submit]")!;
  let seq = 0;

  form.hidden = false;
  root.classList.add("js");
  const balance = scales(root.querySelector<SVGSVGElement>(".balance"), root.dataset.level ?? "low");
  const sayVerdict = root.querySelector<HTMLElement>("[data-say-verdict]");

  const show = (el: HTMLElement, level: string) => {
    for (const r of [...examples, live]) r.classList.toggle("shown", r === el);
    live.hidden = el !== live;
    root.dataset.level = level;
    balance.tip(level);
    if (sayVerdict) sayVerdict.textContent = el.querySelector(".verdict-line")?.textContent ?? "";
    root.classList.remove("settled");
    void root.offsetWidth; // restart the stamp animation
    root.classList.add("settled");
  };

  const append = (level: string, task: string) => {
    seq += 1;
    strip.hidden = false;
    const li = document.createElement("li");
    li.dataset.level = level;
    const short = task.length > 64 ? `${task.slice(0, 63)}…` : task;
    li.textContent = `${String(seq).padStart(2, "0")}  assess  ${level.padEnd(8)}  ${short}`;
    strip.prepend(li);
    while (strip.children.length > 4) strip.lastElementChild?.remove();
  };

  const count = () => { counter.textContent = `${fmt(input.value.length)} / 2,000`; };
  input.addEventListener("input", count);
  count(); // a browser may restore the text when the page comes back
  // Ctrl+Enter or Cmd+Enter weighs the task without leaving the box.
  input.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey) || event.isComposing) return;
    event.preventDefault();
    if (!button.disabled) form.requestSubmit ? form.requestSubmit(button) : button.click();
  });

  let inflight: AbortController | null = null;
  const idle = () => {
    inflight = null;
    button.disabled = false;
    button.removeAttribute("aria-busy");
  };

  for (const link of root.querySelectorAll<HTMLAnchorElement>("[data-example]")) {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      inflight?.abort(); // the reader chose an example; a late answer must not replace it
      const i = Number(link.dataset.example);
      const el = examples[i]!;
      input.value = link.querySelector(".ex-task")?.textContent ?? "";
      input.dispatchEvent(new Event("input"));
      show(el, link.dataset.level ?? "low");
      announce.textContent = `Example: ${el.dataset.level}. ${input.value}`;
      history.replaceState(null, "", `#${el.id}`);
    });
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const task = input.value.trim();
    if (!task) { input.focus(); return; }
    if (inflight) return;
    const ctrl = (inflight = new AbortController());
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    fallback.hidden = true;
    balance.swing();
    const init: RequestInit = {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: task }),
      credentials: "same-origin",
    };
    try {
      let answer: unknown;
      try {
        answer = await fetchJSON<unknown>("/api/assess/", init, TIMEOUT, ctrl.signal);
      } catch (error) {
        // A dropped connection or a function that is starting up gets one more try.
        const retry = error instanceof FetchError && (error.kind === "network" || [502, 503, 504].includes(error.status));
        if (!retry) throw error;
        await pause(700, ctrl.signal);
        answer = await fetchJSON<unknown>("/api/assess/", init, TIMEOUT, ctrl.signal);
      }
      if (!isAssessment(answer)) throw new FetchError("parse", "Unexpected answer.");
      const html = renderResult(task, answer, undefined, { compact });
      live.innerHTML = html;
      show(live, answer.risk_level);
      announce.textContent = announcement(answer);
      append(answer.risk_level, task);
    } catch (error) {
      if (error instanceof FetchError && error.kind === "aborted") return;
      balance.tip(root.dataset.level ?? "low"); // no answer: the scales go back to the result still shown
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "a-retry";
      retry.textContent = "Try again";
      retry.addEventListener("click", () => {
        input.focus(); // the button is about to be hidden; keep the reader's place in the form
        fallback.hidden = true;
        form.requestSubmit ? form.requestSubmit(button) : button.click();
      });
      fallback.replaceChildren(`The live engine did not answer: ${why(error)}. The examples are real engine output from build time. `, retry);
      fallback.hidden = false;
      announce.textContent = `The live engine did not answer: ${why(error)}.`;
    } finally {
      if (inflight === ctrl) idle();
    }
  });

  // A hash from a shared link selects that example.
  let id = "";
  try { id = decodeURIComponent(location.hash.slice(1)); } catch { /* a malformed hash selects nothing */ }
  const target = id ? document.getElementById(id) : null;
  const opening = target && examples.includes(target) ? target : examples[0]!;
  balance.set(opening.dataset.level ?? "low");
  show(opening, opening.dataset.level ?? "low");
}
