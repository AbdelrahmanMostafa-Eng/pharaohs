// Catalog search: loads the trimmed index (no registry) on first focus and filters it as you type.
import { fetchJSON } from "../lib/net";

type Row = [string, string, string, string, string, string];
const form = document.querySelector<HTMLFormElement>("[data-search]");
if (form) {
  form.hidden = false;
  const q = form.querySelector<HTMLInputElement>("[data-q]")!;
  const count = form.querySelector<HTMLElement>("[data-count]")!;
  const results = form.querySelector<HTMLOListElement>("[data-results]")!;
  // One fetch, shared by every caller; a failed fetch is forgotten so the next keystroke tries again.
  let rows: Promise<Row[]> | null = null;
  const load = () => {
    rows ??= fetchJSON<{ skills: Row[] }>("/catalog.json")
      .then((d) => d.skills)
      .catch((e: unknown) => { rows = null; throw e; });
    return rows;
  };
  let latest = 0;
  const path = (id: string) => {
    const [domain, ...rest] = id.split(".");
    return `https://github.com/AbdelrahmanMostafa-Eng/pharaohs/blob/main/skills/${domain}/${rest.join(".")}/SKILL.md`;
  };
  const run = async () => {
    const seq = ++latest;
    const term = q.value.trim().toLowerCase();
    if (term.length < 2) { results.replaceChildren(); count.textContent = ""; return; }
    let all: Row[];
    try { all = await load(); } catch { if (seq === latest) count.textContent = "The catalog did not load. Check the connection and type again."; return; }
    if (seq !== latest) return; // a newer keystroke owns the results
    results.replaceChildren();
    const words = term.split(/\s+/);
    const hits = all.filter((r) => words.every((w) => r[0].includes(w) || r[1].toLowerCase().includes(w)));
    hits.sort((a, b) => (a[4] === "stable" ? 0 : a[3] === "authored" ? 1 : 2) - (b[4] === "stable" ? 0 : b[3] === "authored" ? 1 : 2));
    const authored = hits.filter((r) => r[3] === "authored").length;
    count.textContent = `${hits.length} match${hits.length === 1 ? "" : "es"}; ${authored} authored, ${hits.length - authored} scaffolds${hits.length > 40 ? ". Showing 40." : "."}`;
    for (const r of hits.slice(0, 40)) {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = r[4] === "stable" ? `/canon/${r[0]}/` : path(r[0]);
      a.textContent = r[1];
      const meta = document.createElement("span");
      meta.className = "mono note";
      meta.textContent = ` ${r[0]} · ${r[3]} · ${r[4]} · risk ${r[5]}`;
      li.append(a, meta);
      results.append(li);
    }
  };
  let timer: number | undefined;
  q.addEventListener("focus", () => void load().catch(() => {}), { once: true }); // a failure is reported on typing
  q.addEventListener("input", () => { clearTimeout(timer); timer = window.setTimeout(run, 120); });
  form.addEventListener("submit", (e) => { e.preventDefault(); void run(); });
}
