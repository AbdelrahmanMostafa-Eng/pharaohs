/* Sand on the stage (Home only). Where a mouse or pen crosses the portrait stage, it lifts a few very fine grains of
   gold sand along its path. They carry on a little in the pointer's direction, sink, are pushed aside when the pointer
   passes back through them, and fade within about a second and a half; a few catch the light as they go.

   One canvas, laid over the picture and under the words, is drawn on only while grains are alive, so a page at rest
   asks for no frames. Touch screens and readers who ask for reduced motion get no sand, and no canvas. */

export {};

const grid = document.querySelector<HTMLElement>(".hero.stage .stage-grid");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;
if (grid && !still && fine) sand(grid);

function sand(grid: HTMLElement): void {
  const canvas = document.createElement("canvas");
  canvas.className = "stage-sand";
  canvas.setAttribute("aria-hidden", "true");
  (grid.querySelector(".stage-figure") ?? grid.firstElementChild)?.after(canvas);
  const g = canvas.getContext("2d");
  if (!g) { canvas.remove(); return; }

  // Pale sand, gold, old gold, bronze: the leaf of the headdress and the collar.
  const TONES = ["#f7e9c4", "#ebcb80", "#d6a955", "#b98a3e"];
  const MAX = 520;
  const x = new Float32Array(MAX), y = new Float32Array(MAX), vx = new Float32Array(MAX), vy = new Float32Array(MAX);
  const age = new Float32Array(MAX), life = new Float32Array(MAX), size = new Float32Array(MAX), phase = new Float32Array(MAX);
  const tone = new Uint8Array(MAX), glint = new Uint8Array(MAX);
  let n = 0, w = 0, h = 0;
  // The box the last frame drew in: only that is cleared, not the whole stage.
  let bx0 = 0, by0 = 0, bx1 = -1, by1 = -1;

  const fit = () => {
    const r = canvas.getBoundingClientRect(), dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = r.width; h = r.height;
    canvas.width = Math.max(1, Math.round(w * dpr));
    canvas.height = Math.max(1, Math.round(h * dpr));
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  fit();
  new ResizeObserver(fit).observe(canvas);

  const spawn = (sx: number, sy: number, ux: number, uy: number) => {
    const i = n < MAX ? n++ : Math.floor(Math.random() * MAX); // when full, a random grain gives way
    const a = Math.random() * Math.PI * 2, spread = 0.012 + Math.random() * 0.045, carry = 0.1 + Math.random() * 0.32;
    x[i] = sx + (Math.random() - 0.5) * 7;
    y[i] = sy + (Math.random() - 0.5) * 7;
    vx[i] = ux * carry + Math.cos(a) * spread;
    vy[i] = uy * carry + Math.sin(a) * spread - 0.018;
    age[i] = 0;
    life[i] = 900 + Math.random() * 750;
    size[i] = 0.7 + Math.random() * Math.random() * 1.5;
    phase[i] = Math.random() * 6.283;
    tone[i] = Math.floor(Math.random() * TONES.length);
    glint[i] = Math.random() < 0.18 ? 1 : 0;
  };

  let px = NaN, py = NaN, pt = 0, mx = NaN, my = NaN, last = 0, running = false;
  grid.addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return;
    const r = canvas.getBoundingClientRect(), cx = e.clientX - r.left, cy = e.clientY - r.top;
    mx = cx; my = cy;
    if (Number.isNaN(px) || e.timeStamp - pt > 140) { px = cx; py = cy; pt = e.timeStamp; return; }
    const dx = cx - px, dy = cy - py, dist = Math.hypot(dx, dy), dt = Math.max(e.timeStamp - pt, 8);
    // The pointer's speed in px per ms, held to 1.5 so a flick throws the sand a short way, not across the stage.
    const speed = dist / dt, k = speed > 1.5 ? 1.5 / speed : 1;
    const ux = (dx / dt) * k, uy = (dy / dt) * k;
    for (let m = Math.min(Math.round(dist * 0.5 + Math.random()), 18); m > 0; m--) {
      const t = Math.random();
      spawn(px + dx * t, py + dy * t, ux, uy);
    }
    px = cx; py = cy; pt = e.timeStamp;
    if (!running && n > 0) { running = true; last = performance.now(); requestAnimationFrame(frame); }
  }, { passive: true });
  grid.addEventListener("pointerleave", () => { px = NaN; mx = NaN; });

  function frame(now: number): void {
    const dt = Math.min(now - last, 48);
    last = now;
    if (bx1 >= bx0) g!.clearRect(bx0 - 2, by0 - 2, bx1 - bx0 + 6, by1 - by0 + 6);
    bx0 = by0 = Infinity; bx1 = by1 = -Infinity;
    g!.globalCompositeOperation = "lighter";
    const drag = Math.pow(0.9935, dt), near = !Number.isNaN(mx);
    let j = 0;
    for (let i = 0; i < n; i++) {
      // Typed arrays always hold a number at an index below n; the checker cannot see that.
      const a = age[i]! + dt, span = life[i]!, sz = size[i]!, ph = phase[i]!, tn = tone[i]!, gl = glint[i]!;
      if (a >= span) continue;
      const ox = x[i]!, oy = y[i]!;
      let ux = vx[i]!, uy = vy[i]!;
      if (near) { // the pointer pushes the grains it passes through
        const ddx = ox - mx, ddy = oy - my, d2 = ddx * ddx + ddy * ddy;
        if (d2 < 1764 && d2 > 0.01) { const d = Math.sqrt(d2), f = (1 - d / 42) * 0.0035 * dt; ux += (ddx / d) * f; uy += (ddy / d) * f; }
      }
      ux = ux * drag + (Math.random() - 0.5) * 0.0005 * dt;
      uy = uy * drag + 0.00005 * dt; // and they sink, slowly
      const nx = ox + ux * dt, ny = oy + uy * dt;
      const p = a / span;
      let alpha = p < 0.1 ? p / 0.1 : ((1 - p) / 0.9) ** 2;
      if (gl) alpha *= 0.55 + 0.45 * Math.sin(a * 0.018 + ph);
      g!.globalAlpha = Math.min(1, Math.max(0, alpha));
      g!.fillStyle = gl ? "#fff4d6" : TONES[tn]!;
      g!.fillRect(nx, ny, sz, sz);
      if (nx < bx0) bx0 = nx; if (ny < by0) by0 = ny; if (nx > bx1) bx1 = nx; if (ny > by1) by1 = ny;
      x[j] = nx; y[j] = ny; vx[j] = ux; vy[j] = uy; age[j] = a;
      life[j] = span; size[j] = sz; phase[j] = ph; tone[j] = tn; glint[j] = gl;
      j++;
    }
    n = j;
    g!.globalAlpha = 1;
    g!.globalCompositeOperation = "source-over";
    if (n > 0) requestAnimationFrame(frame);
    else { running = false; g!.clearRect(0, 0, w, h); bx0 = by0 = 0; bx1 = by1 = -1; }
  }
}
