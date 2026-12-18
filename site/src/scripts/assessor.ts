// The live assessor. Progressive enhancement over precomputed examples: without JavaScript, or when the function
// fails, the examples (real engine output from build time) remain and a note says why.
import { announcement, renderResult, type Assessment } from "../lib/render";

const fmt = (n: number) => n.toLocaleString("en-US");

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

  const show = (el: HTMLElement, level: string) => {
    for (const r of [...examples, live]) r.classList.toggle("shown", r === el);
    live.hidden = el !== live;
    root.dataset.level = level;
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

  input.addEventListener("input", () => {
    counter.textContent = `${fmt(input.value.length)} / 2,000`;
  });

  for (const link of root.querySelectorAll<HTMLAnchorElement>("[data-example]")) {
    link.addEventListener("click", (event) => {
      event.preventDefault();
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
    if (!task) return;
    button.disabled = true;
    fallback.hidden = true;
    try {
      const response = await fetch("/api/assess/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: task }),
        credentials: "same-origin",
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(typeof body.error === "string" ? body.error : `HTTP ${response.status}`);
      const a = body as Assessment;
      live.innerHTML = renderResult(task, a, undefined, { compact });
      show(live, a.risk_level);
      announce.textContent = announcement(a);
      append(a.risk_level, task);
    } catch (error) {
      fallback.hidden = false;
      fallback.textContent = `The live engine did not answer (${(error as Error).message}). The examples below are real engine output from build time.`;
    } finally {
      button.disabled = false;
    }
  });

  // A hash from a shared link selects that example.
  let id = "";
  try { id = decodeURIComponent(location.hash.slice(1)); } catch { /* a malformed hash selects nothing */ }
  const target = id ? document.getElementById(id) : null;
  if (target && examples.includes(target)) show(target, target.dataset.level ?? "low");
  else show(examples[0]!, examples[0]!.dataset.level ?? "low");
}
