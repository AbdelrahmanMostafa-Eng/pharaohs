// Quick search: the header's Search link opens a dialog that searches the site's own index (/search.json: pages,
// documents, declarations, canon skills, agents) and, once a query is two letters long, the full skills catalog
// (/catalog.json). Both are static files built with the site, so nothing leaves it. Without JavaScript the Search
// link goes to the catalog search on the Canon page.
import { fetchJSON } from "../lib/net";

type Item = [kind: string, title: string, url: string, detail: string, words: string];
type Row = [id: string, name: string, domain: string, tier: string, status: string, risk: string];

const dialog = document.querySelector<HTMLDialogElement>("[data-qs]");
if (dialog && typeof dialog.showModal === "function") quickSearch(dialog);

function quickSearch(dlg: HTMLDialogElement): void {
  const input = dlg.querySelector<HTMLInputElement>("[data-qs-input]")!;
  const list = dlg.querySelector<HTMLElement>("[data-qs-list]")!;
  const status = dlg.querySelector<HTMLElement>("[data-qs-status]")!;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const SKILLS = `${dlg.dataset.repo ?? ""}/blob/main/skills/`; // the repository URL comes from data.ts via Base.astro
  // Group order, the sign drawn beside each kind (a <symbol> in the dialog), and how many to show.
  const KINDS: Record<string, { label: string; sign: string; max: number }> = {
    Page: { label: "Pages", sign: "house", max: 6 },
    Skill: { label: "Canon skills", sign: "djed", max: 6 },
    Declaration: { label: "Declarations", sign: "feather", max: 6 },
    Doc: { label: "Documents", sign: "papyrus", max: 6 },
    Agent: { label: "Agents", sign: "cartouche", max: 6 },
    Catalog: { label: "Catalog skills", sign: "djed", max: 8 },
  };

  // One fetch each, shared; a failed fetch is forgotten so the next keystroke tries again.
  let index: Promise<Item[]> | null = null;
  let catalog: Promise<Item[]> | null = null;
  const loadIndex = () =>
    (index ??= fetchJSON<{ items: Item[] }>("/search.json")
      .then((d) => d.items)
      .catch((e: unknown) => { index = null; throw e; }));
  const loadCatalog = () =>
    (catalog ??= fetchJSON<{ skills: Row[] }>("/catalog.json")
      .then((d) =>
        d.skills
          .filter((r) => r[4] !== "stable") // stable skills are the canon, already in the index
          .map((r): Item => {
            const [domain, ...rest] = r[0].split(".");
            return ["Catalog", r[1], `${SKILLS}${domain}/${rest.join(".")}/SKILL.md`, `${r[3]} · ${r[2]} · risk ${r[5]} · on GitHub`, r[0].replace(/[._-]/g, " ")];
          }),
      )
      .catch((e: unknown) => { catalog = null; throw e; }));

  const fold = (s: string) => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const rank = (it: Item, term: string, words: string[]): number => {
    const t = fold(it[1]);
    if (t.startsWith(term)) return 0;
    if (t.includes(term)) return 1;
    if (words.every((w) => t.includes(w))) return 2;
    return 3;
  };

  let active = -1;
  let options: HTMLAnchorElement[] = [];
  let latest = 0;
  let opener: HTMLElement | null = null;
  let shownFor: string | null = null; // the query the listed results were built for
  let leaving = false; // a result was chosen: closing must not send focus back to the opener
  let pending: string | null = null; // a result on this page, opened once the dialog has closed

  const setActive = (i: number) => {
    options[active]?.classList.remove("on");
    options[active]?.setAttribute("aria-selected", "false");
    active = options.length ? (i + options.length) % options.length : -1;
    const o = options[active];
    if (o) {
      o.classList.add("on");
      o.setAttribute("aria-selected", "true");
      input.setAttribute("aria-activedescendant", o.id);
      o.scrollIntoView({ block: "nearest" });
    } else input.removeAttribute("aria-activedescendant");
  };

  const mark = (el: HTMLElement, text: string, words: string[]) => {
    const f = fold(text);
    const spans: [number, number][] = [];
    for (const w of words) {
      let at = f.indexOf(w);
      while (w && at >= 0) { spans.push([at, at + w.length]); at = f.indexOf(w, at + w.length); }
    }
    spans.sort((a, b) => a[0] - b[0]);
    let pos = 0;
    for (const [s, e] of spans) {
      if (s < pos) continue;
      el.append(text.slice(pos, s));
      const m = document.createElement("mark");
      m.textContent = text.slice(s, e);
      el.append(m);
      pos = e;
    }
    el.append(text.slice(pos));
  };

  const sign = (name: string) => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "qs-g");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
    use.setAttribute("href", `#qs-${name}`);
    svg.append(use);
    return svg;
  };

  const show = (groups: [string, Item[], number][], words: string[]) => {
    list.replaceChildren();
    options = [];
    let n = 0;
    for (const [kind, hits, total] of groups) {
      if (!hits.length) continue;
      const k = KINDS[kind]!;
      const group = document.createElement("div");
      group.setAttribute("role", "group");
      group.className = "qs-group";
      group.setAttribute("aria-labelledby", `qs-h-${kind}`);
      const head = document.createElement("div");
      head.className = "qs-gh";
      head.id = `qs-h-${kind}`;
      head.textContent = total > hits.length ? `${k.label} · ${hits.length} of ${total.toLocaleString("en-US")}` : k.label;
      group.append(head);
      for (const it of hits) {
        const a = document.createElement("a");
        a.className = "qs-o";
        a.id = `qs-o-${n++}`;
        a.href = it[2];
        a.tabIndex = -1;
        a.setAttribute("role", "option");
        a.setAttribute("aria-selected", "false");
        const tile = document.createElement("span");
        tile.className = "qs-tile";
        tile.append(sign(k.sign));
        const body = document.createElement("span");
        body.className = "qs-b";
        const title = document.createElement("span");
        title.className = "qs-t";
        mark(title, it[1], words);
        const detail = document.createElement("span");
        detail.className = "qs-d";
        detail.textContent = it[3];
        body.append(title, detail);
        const arrow = document.createElement("span");
        arrow.className = "qs-go";
        arrow.setAttribute("aria-hidden", "true");
        arrow.textContent = it[2].startsWith("http") ? "↗" : "↵";
        a.append(tile, body, arrow);
        a.addEventListener("pointermove", () => { if (options[active] !== a) setActive(options.indexOf(a)); });
        a.addEventListener("click", (e) => {
          if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; // a new tab or window
          e.preventDefault();
          go(a.href);
        });
        options.push(a);
        group.append(a);
      }
      list.append(group);
    }
    list.hidden = options.length === 0;
    input.setAttribute("aria-expanded", String(options.length > 0));
    active = -1;
    setActive(0);
  };

  const run = async () => {
    const seq = ++latest;
    const value = input.value;
    const term = fold(value.trim());
    const words = term.split(/\s+/).filter(Boolean);
    let items: Item[];
    let partial = false;
    try {
      if (!index) status.textContent = "Loading the index…";
      items = await loadIndex();
    } catch {
      if (seq === latest) status.textContent = "The search index did not load. Check the connection and type again.";
      return;
    }
    // Without the catalog the site's own index still answers; the status says what is missing.
    if (term.length >= 2) {
      try { items = items.concat(await loadCatalog()); } catch { partial = true; }
    }
    if (seq !== latest) return; // a newer keystroke owns the results
    shownFor = value;
    if (!words.length) {
      show([["Page", items.filter((i) => i[0] === "Page"), 0]], []);
      status.textContent = "Type to search pages, canon skills, the declarations, the documents, the agents and the full catalog.";
      return;
    }
    const hits = items.filter((it) => {
      const hay = fold(`${it[1]} ${it[3]} ${it[4]}`);
      return words.every((w) => hay.includes(w));
    });
    const groups: [string, Item[], number][] = Object.keys(KINDS).map((kind) => {
      const all = hits
        .filter((h) => h[0] === kind)
        .map((h) => [rank(h, term, words), h] as const)
        .sort((a, b) => a[0] - b[0] || a[1][1].length - b[1][1].length)
        .map((x) => x[1]);
      return [kind, all.slice(0, KINDS[kind]!.max), all.length];
    });
    show(groups, words);
    status.textContent = (hits.length
      ? `${hits.length.toLocaleString("en-US")} result${hits.length === 1 ? "" : "s"}.`
      : `No results for “${input.value.trim()}”. Try a skill, a declaration number such as D03, or an agent's name.`)
      + (partial ? " The full catalog did not load, so catalog skills are missing; type again to retry." : "");
  };

  const open = (from: HTMLElement | null) => {
    opener = from;
    dlg.classList.remove("closing");
    if (!dlg.open) dlg.showModal();
    input.focus();
    input.select();
    void run();
  };
  const close = () => {
    if (!dlg.open || dlg.classList.contains("closing")) return;
    if (still) { dlg.close(); return; }
    dlg.classList.add("closing");
    setTimeout(() => { if (dlg.classList.contains("closing")) { dlg.classList.remove("closing"); dlg.close(); } }, 160);
  };
  // Go to a chosen result. Another page loads at once. A result on this page waits until the dialog has closed,
  // because closing a modal dialog moves focus back to where it was opened, which would scroll the page back there.
  const go = (href: string) => {
    leaving = true;
    const url = new URL(href, location.href);
    if (url.origin === location.origin && url.pathname === location.pathname) pending = href;
    close();
    if (!pending) location.href = href;
  };
  dlg.addEventListener("close", () => {
    dlg.classList.remove("closing");
    if (pending) {
      location.href = pending;
      pending = null;
      const target = location.hash ? document.getElementById(decodeURIComponent(location.hash.slice(1))) : null;
      if (target) {
        if (target.tabIndex < 0 && !target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
        target.focus({ preventScroll: true });
      }
    } else if (!leaving) opener?.focus();
    leaving = false;
  });
  dlg.addEventListener("cancel", (e) => { e.preventDefault(); close(); });
  dlg.addEventListener("click", (e) => { if (e.target === dlg) close(); });
  dlg.querySelector("[data-qs-close]")?.addEventListener("click", () => close());

  let timer: number | undefined;
  // Enter typed straight after a keystroke would otherwise open a result of the previous query: search first.
  const enter = async () => {
    if (shownFor !== input.value) { clearTimeout(timer); await run(); }
    const o = options[active];
    if (o && shownFor === input.value) go(o.href);
  };
  input.addEventListener("input", () => { clearTimeout(timer); timer = window.setTimeout(run, 90); });
  input.addEventListener("keydown", (e) => {
    // A search field would spend the first Escape on clearing itself; here Escape always closes.
    if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); setActive(active + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive(active - 1); }
    else if (e.key === "Enter") { e.preventDefault(); void enter(); }
  });

  for (const a of document.querySelectorAll<HTMLElement>("[data-qs-open]")) {
    a.addEventListener("click", (e) => { e.preventDefault(); open(a); });
  }
  // "/" or Ctrl/Cmd+K opens it from anywhere, except while typing in a field.
  document.addEventListener("keydown", (e) => {
    const t = e.target as HTMLElement | null;
    const typing = !!t?.closest("input, textarea, select, [contenteditable='true']");
    const here = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) { e.preventDefault(); open(here); }
    else if (e.key === "/" && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) { e.preventDefault(); open(here); }
  });
}
