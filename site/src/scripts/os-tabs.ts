// Install tabs: open on the visitor's system, remember a choice, and follow the ARIA tabs pattern (arrow keys,
// Home and End move between tabs; the selected tab is the only one in the tab order). The gold ink slides under
// the selected tab; its place is set through CSS custom properties, never a style attribute.
const KEY = "pharaohs-os";

function detect(): string | null {
  const data = (navigator as Navigator & { userAgentData?: { platform?: string } }).userAgentData;
  const s = `${data?.platform ?? ""} ${navigator.platform ?? ""} ${navigator.userAgent}`;
  if (/Android|iPhone|iPad|iPod/i.test(s)) return null;
  if (/Win/i.test(s)) return "windows";
  if (/Mac/i.test(s)) return "macos";
  if (/Linux|X11|CrOS/i.test(s)) return "linux";
  return null;
}

function stored(): string | null {
  try { return localStorage.getItem(KEY); } catch { return null; }
}

function remember(value: string) {
  try { localStorage.setItem(KEY, value); } catch { /* storage refused: the choice lasts for this page */ }
}

const found = detect();
const groups = [...document.querySelectorAll<HTMLElement>("[data-os-tabs]")];

function setup(root: HTMLElement) {
  const bar = root.querySelector<HTMLElement>("[data-os-bar]");
  const tabs = [...root.querySelectorAll<HTMLButtonElement>(".os-tab")];
  const panels = [...root.querySelectorAll<HTMLElement>("[data-os-panel]")];
  if (!bar || !tabs.length || tabs.length !== panels.length) return;
  bar.hidden = false;
  bar.setAttribute("role", "tablist");
  bar.setAttribute("aria-label", "Your system");
  root.classList.add("live");
  const pairs = tabs.map((tab, i) => [tab, panels[i]] as [HTMLButtonElement, HTMLElement]);
  for (const [tab, panel] of pairs) {
    tab.setAttribute("role", "tab");
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", tab.id);
    panel.tabIndex = 0;
    if (tab.dataset.os === found) {
      tab.dataset.found = "";
      tab.querySelector<HTMLElement>(".os-yours")?.removeAttribute("hidden");
    }
  }

  const place = () => {
    const tab = tabs.find((t) => t.getAttribute("aria-selected") === "true");
    if (!tab || !tab.offsetWidth) return;
    bar.style.setProperty("--ink-x", `${tab.offsetLeft}px`);
    bar.style.setProperty("--ink-y", `${tab.offsetTop}px`);
    bar.style.setProperty("--ink-w", `${tab.offsetWidth}px`);
    bar.style.setProperty("--ink-h", `${tab.offsetHeight}px`);
    bar.classList.add("ink-on");
  };

  const select = (index: number, focus: boolean) => {
    pairs.forEach(([tab, panel], i) => {
      const on = i === index;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      panel.hidden = !on;
    });
    place();
    if (focus) tabs[index]?.focus();
  };

  // A choice by click or by key is remembered, and every group on the page follows it.
  const choose = (index: number, focus: boolean) => {
    select(index, focus);
    const value = tabs[index]?.dataset.os ?? "";
    remember(value);
    for (const other of groups) if (other !== root) other.dispatchEvent(new CustomEvent("os-choose", { detail: value }));
  };
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => choose(i, false));
    tab.addEventListener("keydown", (event) => {
      const last = tabs.length - 1;
      const next = { ArrowRight: i === last ? 0 : i + 1, ArrowLeft: i === 0 ? last : i - 1, Home: 0, End: last }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      choose(next, true);
    });
  });
  root.addEventListener("os-choose", (event) => {
    const index = tabs.findIndex((t) => t.dataset.os === (event as CustomEvent<string>).detail);
    if (index >= 0) select(index, false);
  });

  const start = tabs.findIndex((t) => t.dataset.os === stored());
  const own = tabs.findIndex((t) => t.dataset.os === found);
  select(start >= 0 ? start : Math.max(own, 0), false);
  new ResizeObserver(place).observe(bar);
  void document.fonts?.ready.then(place);
}

groups.forEach(setup);
