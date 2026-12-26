// Copy buttons for command blocks. Without JavaScript the commands stay selectable text. Where the clipboard is
// refused (an insecure page, a browser setting), the command is selected so a key press copies it.
const mac = /Mac|iPhone|iPad/.test(navigator.userAgent);
// The buttons keep their aria-label, so the outcome is also read out from one polite status region. It exists
// from the start (a region created already filled is often not read), and is emptied first so a repeat is read.
const region = document.createElement("div");
region.className = "visually-hidden";
region.setAttribute("role", "status");
if (document.querySelector("[data-copy]")) document.body.append(region);
const say = (message: string) => {
  region.textContent = "";
  window.setTimeout(() => { region.textContent = message; }, 60);
};
for (const button of document.querySelectorAll<HTMLButtonElement>("[data-copy]")) {
  button.hidden = false;
  let timer = 0;
  button.addEventListener("click", async () => {
    const node = button.closest(".cmd")?.querySelector("code");
    const code = node?.textContent ?? "";
    window.clearTimeout(timer);
    try {
      if (!navigator.clipboard?.writeText) throw new Error("no clipboard");
      await navigator.clipboard.writeText(code);
      button.textContent = "Copied";
      button.dataset.state = "done";
      say("Copied to the clipboard.");
    } catch {
      const selection = getSelection();
      if (node && selection) {
        const range = document.createRange();
        range.selectNodeContents(node);
        selection.removeAllRanges();
        selection.addRange(range);
      }
      button.textContent = mac ? "Press ⌘C" : "Press Ctrl+C";
      delete button.dataset.state;
      say(`The clipboard is not available here. The command is selected: press ${mac ? "Command C" : "Control C"} to copy it.`);
    }
    timer = window.setTimeout(() => {
      button.textContent = "Copy";
      delete button.dataset.state;
    }, 1800);
  });
}

// ---------------------------------------------------------------- header
/** The two header menus are <details> elements, so they work without JavaScript. This adds the rest: Escape and an
    outside click close them, opening one closes the other, focus leaving one closes it, it plays a short closing
    animation, and on a mouse the chambers menu also opens on hover. */
function menus(): void {
  const all = [...document.querySelectorAll<HTMLDetailsElement>("details[data-menu]")];
  let hovered = 0;
  const close = (d: HTMLDetailsElement, focus = false) => {
    if (!d.open || d.classList.contains("closing")) return;
    if (focus) d.querySelector("summary")?.focus();
    const done = () => {
      if (!d.classList.contains("closing")) return;
      d.classList.remove("closing");
      d.open = false;
    };
    d.classList.add("closing");
    if (still) done();
    else setTimeout(done, 230);
  };
  const open = (d: HTMLDetailsElement) => {
    d.classList.remove("closing");
    d.open = true;
    for (const o of all) if (o !== d) close(o);
  };
  for (const d of all) {
    d.querySelector("summary")?.addEventListener("click", (e) => {
      e.preventDefault();
      if (!d.open || d.classList.contains("closing")) open(d);
      else if (Date.now() - hovered > 500) close(d);
    });
    d.addEventListener("focusout", (e) => {
      if (!d.contains(e.relatedTarget as Node | null)) close(d);
    });
    for (const a of d.querySelectorAll("a")) a.addEventListener("click", () => close(d));
    // The phone menu also marks the root, which does what the CSS :has() rules do for browsers without :has().
    if (d.classList.contains("m-menu")) d.addEventListener("toggle", () => document.documentElement.classList.toggle("m-open", d.open));
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") for (const d of all) if (d.open) close(d, true);
  });
  document.addEventListener("click", (e) => {
    for (const d of all) if (d.open && !d.contains(e.target as Node)) close(d);
  });
  const mega = document.querySelector<HTMLDetailsElement>("details.mega");
  if (!mega || !fine) return;
  let timer = 0;
  mega.addEventListener("pointerenter", (e) => {
    if (e.pointerType !== "mouse") return;
    clearTimeout(timer);
    if (!mega.open || mega.classList.contains("closing")) { open(mega); hovered = Date.now(); }
  });
  mega.addEventListener("pointerleave", (e) => {
    if (e.pointerType === "mouse") timer = window.setTimeout(() => close(mega), 220);
  });
}

/** One ink pill glides behind the hovered navigation item and comes to rest on the current page's item. */
function navPill(): void {
  const nav = document.querySelector<HTMLElement>("[data-nav]");
  const pill = nav?.querySelector<HTMLElement>(".nav-pill");
  const bar = nav?.closest<HTMLElement>(".head-bar");
  if (!nav || !pill || !bar) return;
  const items = [...nav.querySelectorAll<HTMLElement>(".nav-i")];
  const home = items.find((i) => i.matches("[aria-current='page'], .on")) ?? null;
  let lit: HTMLElement | null = null;
  const place = (el: HTMLElement | null, instant = false) => {
    lit?.classList.remove("lit");
    lit = el;
    if (!el || !el.offsetWidth) { pill.classList.remove("shown"); return; }
    const b = bar.getBoundingClientRect();
    const r = el.getBoundingClientRect();
    const jump = instant || !pill.classList.contains("shown");
    if (jump) pill.style.transition = "none";
    pill.style.width = `${r.width}px`;
    pill.style.height = `${r.height}px`;
    pill.style.transform = `translate(${r.left - b.left}px, ${r.top - b.top}px)`;
    if (jump) { void pill.offsetWidth; pill.style.transition = ""; }
    pill.classList.add("shown");
    el.classList.add("lit");
  };
  nav.classList.add("pill-on");
  place(home, true);
  for (const i of items) {
    i.addEventListener("pointerenter", () => place(i));
    i.addEventListener("focus", () => place(i));
  }
  const rest = () => {
    if (!nav.querySelector("details[open]:not(.closing)")) place(home);
  };
  nav.addEventListener("pointerleave", () => setTimeout(rest, 240));
  nav.addEventListener("focusout", (e) => {
    if (!nav.contains(e.relatedTarget as Node | null)) setTimeout(rest, 240);
  });
  bar.addEventListener("transitionend", (e) => {
    if (e.target === bar && e.propertyName === "width") place(lit, true);
  });
  // Measured again once the first-visit intro has moved everything into place and the fonts have loaded.
  bar.addEventListener("animationend", (e) => {
    if (e.target === nav || e.target === bar) place(lit ?? home, true);
  });
  void document.fonts?.ready.then(() => place(lit ?? home, true));
  addEventListener("resize", () => place(lit ?? home, true));
}

// ---------------------------------------------------------------- one frame per scroll
// Every scroll-driven part registers here. In each frame all of them read the page first and then write, so the
// browser lays the page out at most once; the scroll length is measured only when the page changes size.
const scrollParts: { read?: () => void; write: () => void }[] = [];
let scrollQueued = false;
let maxScroll = 0;
const measureScroll = () => { maxScroll = Math.max(0, document.documentElement.scrollHeight - innerHeight); };
const scrollFrame = () => {
  scrollQueued = false;
  for (const part of scrollParts) part.read?.();
  for (const part of scrollParts) part.write();
};
const queueScroll = () => { if (!scrollQueued) { scrollQueued = true; requestAnimationFrame(scrollFrame); } };
addEventListener("scroll", queueScroll, { passive: true });
addEventListener("resize", () => { measureScroll(); queueScroll(); });
if ("ResizeObserver" in window) new ResizeObserver(() => { measureScroll(); queueScroll(); }).observe(document.body);
measureScroll();

// ---------------------------------------------------------------- back to top
// The seal shows past the first screen, its ring follows how far the page has been read, and it steps aside while
// the footer's own Back to top is on screen. Without JavaScript it stays hidden and the footer link remains.
{
  const up = document.querySelector<HTMLElement>("[data-to-top]");
  if (up) {
    const foot = document.querySelector(".site-foot .foot-top");
    let footSeen = false;
    let shownP = "";
    const update = () => {
      const p = maxScroll > 0 ? Math.min(1, Math.max(0, scrollY / maxScroll)).toFixed(3) : "0";
      if (p !== shownP) { shownP = p; up.style.setProperty("--p", p); }
      up.classList.toggle("shown", scrollY > innerHeight * 0.6 && !footSeen);
    };
    scrollParts.push({ write: update });
    if (foot && "IntersectionObserver" in window) {
      new IntersectionObserver((entries) => { footSeen = entries.some((e) => e.isIntersecting); queueScroll(); }).observe(foot);
    }
    update();
  }
}

// ---------------------------------------------------------------- motion
// Everything below is presentation. It runs only when the reader has not asked for reduced motion; without it, or
// without JavaScript, every element is shown in place. Styles are set through the CSSOM (allowed by the CSP).
const root = document.documentElement;
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;

menus();
if (!still) {
  root.classList.add("motion");
  navPill();
  reveal();
  scrolling();
  countUp();
  words();
  if (fine) {
    cursor();
    magnetic();
    spotlight();
  }
}

/** Elements below the first screen fade up as they enter; signs are carved in when they first show. */
function reveal(): void {
  const groups = ".figures > *, .chambers > li, .sprint > li, .install-cards > *, .frieze li, .install-hero > *, .steps-n > li, .verify-grid > *";
  const singles = ".register-head, .register-body > p, .about-label, .about-foot, .closing-card, .title-facts, .marquee-head, .result-grid, .ruled > li";
  const fold = innerHeight * 0.92;
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      e.target.classList.add("in");
      io.unobserve(e.target);
    }
  }, { rootMargin: "0px 0px -8% 0px" });
  const watch = (el: Element, delay = 0) => {
    if (el.getBoundingClientRect().top < fold) return;
    el.classList.add("rv");
    if (delay) (el as HTMLElement).style.setProperty("--d", `${delay}ms`);
    io.observe(el);
  };
  for (const el of document.querySelectorAll(singles)) watch(el);
  // Items in a grid follow each other by a short step, restarting on every row.
  for (const el of document.querySelectorAll(groups)) {
    const i = Array.prototype.indexOf.call(el.parentElement?.children ?? [], el);
    watch(el, (i % 4) * 80);
  }
  // Signs that come into view together are carved one after another, in reading order: the footer's chamber list and
  // then its frieze run left to right, and a strip of seals on a phone carves each seal as it is swiped in.
  const signs = new IntersectionObserver((entries) => {
    let k = 0;
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      (e.target as SVGElement).style.setProperty("--ink-d", `${Math.min(k++, 18) * 85}ms`);
      e.target.classList.add("in");
      signs.unobserve(e.target);
    }
  }, { threshold: 0.3 });
  for (const g of document.querySelectorAll(".glyph.inscribe")) if (!g.closest("details[data-menu]")) signs.observe(g);
  // The menus carve their signs again each time they open.
  for (const d of document.querySelectorAll<HTMLDetailsElement>("details[data-menu]")) {
    d.addEventListener("toggle", () => {
      if (!d.open) return;
      // They start once their items have risen into place.
      d.querySelectorAll<SVGElement>(".glyph.inscribe").forEach((g, i) => {
        g.style.setProperty("--ink-d", `${140 + i * 60}ms`);
        g.classList.remove("in");
        void g.getBoundingClientRect(); // restart the animation
        g.classList.add("in");
      });
    });
  }
}

/** The reading line, the header that tightens once the page moves, and the marquee that speeds up with the scroll. */
function scrolling(): void {
  const bar = document.querySelector<HTMLElement>("[data-progress]");
  const head = document.querySelector<HTMLElement>("[data-head]");
  const track = document.querySelector<HTMLElement>("[data-marquee]");
  let last = scrollY;
  let boost = 1;
  const frame = () => {
    const y = scrollY;
    if (bar) bar.style.transform = `scaleX(${maxScroll > 0 ? Math.min(1, y / maxScroll).toFixed(4) : 0})`;
    head?.classList.toggle("scrolled", y > 24);
    const speed = Math.min(Math.abs(y - last), 80);
    last = y;
    if (track && visible && speed > 0) {
      boost = Math.max(boost, 1 + speed / 12);
      if (!decaying) { decaying = true; requestAnimationFrame(decay); }
    }
  };
  scrollParts.push({ write: frame });
  // The marquee runs on the compositor; script touches it only while a scroll has sped it up, and it stops
  // altogether while it is off screen.
  let visible = true;
  let decaying = false;
  let then = 0;
  let applied = 1;
  // The speed-up fades by time, not by frame (a time constant of 270 ms, about 6% a frame at 60 Hz), so it settles
  // within about 2 s however fast the screen refreshes.
  const decay = (now: number) => {
    const dt = then ? Math.min(100, now - then) : 16.7;
    then = now;
    boost = 1 + (boost - 1) * Math.exp(-dt / 270);
    if (boost < 1.003) boost = 1;
    // Re-time the animations only when the speed has moved by an eighth or has come back to normal: each change sends
    // the marquee back through the main thread, and doing it on every frame made scrolling Home stutter.
    if (boost === 1 ? applied !== 1 : Math.abs(boost / applied - 1) > 0.125) {
      applied = boost;
      for (const a of track?.getAnimations() ?? []) a.playbackRate = boost;
    }
    if (boost > 1) requestAnimationFrame(decay);
    else { decaying = false; then = 0; }
  };
  if (track && "IntersectionObserver" in window) {
    new IntersectionObserver((entries) => {
      visible = entries.some((e) => e.isIntersecting);
      track.classList.toggle("off", !visible);
    }).observe(track);
  }
  frame();
}

/** Figures count up from zero when they come into view. The real value stays readable to assistive technology. */
function countUp(): void {
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      io.unobserve(e.target);
      run(e.target as HTMLElement);
    }
  }, { threshold: 0.4 });
  for (const el of document.querySelectorAll<HTMLElement>("[data-count]")) {
    if (el.getBoundingClientRect().top < innerHeight) continue;
    const text = el.textContent ?? "";
    const label = document.createElement("span");
    label.className = "visually-hidden";
    label.textContent = text;
    el.before(label);
    el.setAttribute("aria-hidden", "true");
    el.dataset.final = text;
    io.observe(el);
  }
  function run(el: HTMLElement) {
    const final = el.dataset.final ?? "";
    const parts = final.split(/(\d[\d,]*(?:\.\d+)?)/);
    const start = performance.now();
    const ms = 1400;
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / ms);
      const k = 1 - Math.pow(1 - t, 4);
      el.textContent = parts.map((p, i) => {
        if (i % 2 === 0) return p;
        const n = Number(p.replace(/,/g, ""));
        const v = Math.round(n * k);
        return p.includes(",") ? v.toLocaleString("en-US") : String(v);
      }).join("");
      if (t < 1) requestAnimationFrame(step);
      else el.textContent = final;
    };
    requestAnimationFrame(step);
  }
}

/** The Home statement: its words darken one by one as it scrolls up through the screen. */
function words(): void {
  const box = document.querySelector<HTMLElement>("[data-words]");
  if (!box) return;
  const list = [...box.querySelectorAll<HTMLElement>(".w")];
  let lit = -1;
  // Where the statement sits on the page, measured when the page changes size rather than on every frame: reading
  // its box while scrolling made the browser lay the page out again in each frame.
  let docTop = 0;
  const measure = () => { docTop = box.getBoundingClientRect().top + scrollY; };
  const write = () => {
    const top = docTop - scrollY;
    const p = Math.min(1, Math.max(0, (innerHeight * 0.85 - top) / (innerHeight * 0.55)));
    const on = Math.round(p * list.length);
    if (on === lit) return;
    lit = on;
    list.forEach((w, i) => w.classList.toggle("on", i < on));
  };
  scrollParts.push({ write });
  measure();
  addEventListener("resize", measure);
  if ("ResizeObserver" in window) new ResizeObserver(measure).observe(document.body);
  write();
}

/** A dot on the pointer and a ring that trails it; the ring grows over links and names cards. The system pointer is
 * hidden only while the drawn one can be seen: a modal dialog sits in the top layer above it, so the system pointer
 * comes back there, and on touch or pen, and in text fields. What lies beneath is looked at again as the page
 * scrolls under a still pointer, and a page opened from another keeps the cursor where the pointer was left. */
function cursor(): void {
  const dot = document.createElement("div");
  const ring = document.createElement("div");
  dot.className = "cursor-dot";
  ring.className = "cursor-ring";
  dot.setAttribute("aria-hidden", "true");
  ring.setAttribute("aria-hidden", "true");
  document.body.append(dot, ring);
  const KEY = "pharaohs-cursor";
  let x = -100, y = -100, rx = -100, ry = -100;
  let mouse = false; // the last pointer to move was a mouse
  let modal = false; // a modal dialog is open
  let moving = false;
  let beneath: Element | null = null;
  const clickable = "a, button, summary, label, [role=button], .frieze li";
  const sync = () => root.classList.toggle("cursor-on", mouse && !modal);
  const jump = () => {
    rx = x; ry = y;
    dot.style.transform = `translate(${x}px, ${y}px)`;
    ring.style.transform = `translate(${x}px, ${y}px)`;
  };
  const hover = (t: Element | null) => {
    root.classList.toggle("cursor-text", !!t?.closest("textarea, input, select"));
    const card = t?.closest<HTMLElement>("[data-cursor]");
    const link = !card && !!t?.closest(clickable);
    ring.classList.toggle("label", !!card);
    ring.classList.toggle("link", link);
    dot.classList.toggle("label", !!card);
    dot.classList.toggle("link", link);
    if (card) ring.dataset.label = card.dataset.cursor ?? "";
  };
  addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse") { if (mouse) { mouse = false; sync(); } return; }
    x = e.clientX; y = e.clientY;
    if (!mouse) { mouse = true; jump(); sync(); }
    dot.style.transform = `translate(${x}px, ${y}px)`;
    root.classList.remove("cursor-out");
    if (!moving) { moving = true; requestAnimationFrame(follow); }
    hover(e.target as Element | null);
  }, { passive: true });
  addEventListener("pointerdown", () => ring.classList.add("down"));
  addEventListener("pointerup", () => ring.classList.remove("down"));
  document.addEventListener("pointerleave", () => root.classList.add("cursor-out"));
  document.addEventListener("pointerenter", () => root.classList.remove("cursor-out"));
  // The page moves under a still pointer: a card that arrives beneath it gets its label, a link that leaves loses it.
  // Finding what is under the pointer makes the browser bring the page up to date, so while the page scrolls it is done
  // at most every 120 ms, and once more just after the scroll stops.
  let hitAt = 0, trail = 0;
  scrollParts.push({
    read: () => {
      const now = performance.now();
      clearTimeout(trail);
      if (now - hitAt < 120) { beneath = null; trail = window.setTimeout(queueScroll, 130); return; }
      hitAt = now;
      beneath = mouse && !modal ? document.elementFromPoint(x, y) : null;
    },
    write: () => { if (beneath) hover(beneath); },
  });
  const watchModal = () => {
    modal = [...document.querySelectorAll("dialog")].some((d) => d.open);
    sync();
  };
  for (const d of document.querySelectorAll("dialog")) {
    new MutationObserver(watchModal).observe(d, { attributes: true, attributeFilter: ["open"] });
  }
  // Leaving the page: remember where the pointer is, so the next page can draw the cursor there before it moves.
  addEventListener("pagehide", () => {
    if (!mouse || root.classList.contains("cursor-out")) return;
    try { sessionStorage.setItem(KEY, JSON.stringify({ x, y, t: Date.now() })); } catch { /* storage refused */ }
  });
  // Back from the history cache the pointer may be anywhere, often on the browser's own buttons: wait for it to move.
  addEventListener("pageshow", (e) => { if (e.persisted) { mouse = false; sync(); } });
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as { x: number; y: number; t: number } | null;
    sessionStorage.removeItem(KEY);
    if (saved && Date.now() - saved.t < 8000 && saved.x >= 0 && saved.y >= 0 && saved.x < innerWidth && saved.y < innerHeight) {
      x = saved.x; y = saved.y;
      mouse = true;
      jump();
      sync();
      hover(document.elementFromPoint(x, y));
    }
  } catch { /* storage refused or unreadable: the cursor shows on the first move */ }
  function follow() {
    rx += (x - rx) * 0.18;
    ry += (y - ry) * 0.18;
    const settled = Math.abs(x - rx) < 0.2 && Math.abs(y - ry) < 0.2;
    if (settled) { rx = x; ry = y; }
    ring.style.transform = `translate(${rx.toFixed(1)}px, ${ry.toFixed(1)}px)`;
    if (settled) moving = false;
    else requestAnimationFrame(follow);
  }
}

/** Buttons lean toward the pointer while it is over them, and spring back when it leaves. */
function magnetic(): void {
  for (const el of document.querySelectorAll<HTMLElement>("[data-magnetic]")) {
    let px = 0, py = 0, queued = false, inside = false;
    const apply = () => {
      queued = false;
      if (!inside) return; // a frame queued just before the pointer left
      const r = el.getBoundingClientRect();
      el.classList.add("pull");
      el.style.setProperty("--mx", `${((px - r.left - r.width / 2) * 0.22).toFixed(1)}px`);
      el.style.setProperty("--my", `${((py - r.top - r.height / 2) * 0.3).toFixed(1)}px`);
    };
    el.addEventListener("pointermove", (e) => {
      px = e.clientX; py = e.clientY; inside = true;
      if (!queued) { queued = true; requestAnimationFrame(apply); }
    }, { passive: true });
    el.addEventListener("pointerleave", () => {
      inside = false;
      el.classList.remove("pull");
      el.style.setProperty("--mx", "0px");
      el.style.setProperty("--my", "0px");
    });
  }
}

/** A soft light follows the pointer across a card. */
function spotlight(): void {
  for (const el of document.querySelectorAll<HTMLElement>(".card")) {
    let px = 0, py = 0, queued = false;
    const apply = () => {
      queued = false;
      const r = el.getBoundingClientRect();
      el.style.setProperty("--sx", `${(px - r.left).toFixed(0)}px`);
      el.style.setProperty("--sy", `${(py - r.top).toFixed(0)}px`);
    };
    el.addEventListener("pointermove", (e) => {
      px = e.clientX; py = e.clientY;
      if (!queued) { queued = true; requestAnimationFrame(apply); }
    }, { passive: true });
  }
}
