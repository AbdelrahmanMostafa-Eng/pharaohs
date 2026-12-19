// In-browser ledger verification with the repository's own verifier (src/vendor/verify.js is a byte copy of
// hieroglyphics/ledger/verify.js). Nothing leaves the page.
import { parseAnchor, verifyLedger } from "../vendor/verify.js";

interface Sample { name: string; about: string; anchor: string; text: string }
interface Result { valid: boolean; count: number; head: { seq: number; hash: string } | null; error: { code: string; line: number | null; message: string } | null }

const form = document.querySelector<HTMLFormElement>("[data-verifier]");
if (form) {
  const samples: Sample[] = JSON.parse(document.getElementById("ledger-samples")?.textContent ?? "[]");
  const select = form.querySelector<HTMLSelectElement>("[data-sample]")!;
  const text = form.querySelector<HTMLTextAreaElement>("[data-text]")!;
  const anchor = form.querySelector<HTMLInputElement>("[data-anchor]")!;
  const about = form.querySelector<HTMLElement>("[data-about]")!;
  const out = form.querySelector<HTMLOutputElement>("[data-out]")!;

  select.addEventListener("change", () => {
    const s = samples.find((x) => x.name === select.value);
    if (!s) return;
    text.value = s.text;
    anchor.value = s.anchor;
    about.textContent = s.about;
    out.textContent = "";
    out.className = "v-out";
  });

  const button = form.querySelector<HTMLButtonElement>("button[type=submit]");
  let busy = false;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy) return; // one check at a time; a long ledger takes a moment to hash
    busy = true;
    button?.setAttribute("aria-busy", "true");
    if (button) button.disabled = true;
    const fail = (code: string, error: unknown): Result =>
      ({ valid: false, count: 0, head: null, error: { code, line: null, message: error instanceof Error ? error.message : String(error) } });
    let result: Result | null = null;
    let parsed: ReturnType<typeof parseAnchor> | null = null;
    const raw = anchor.value.trim();
    try {
      if (raw) { try { parsed = parseAnchor(raw); } catch (error) { result = fail("anchor-format", error); } }
      if (!result) result = await verifyLedger(text.value, { anchor: parsed });
    } catch (error) {
      // Only a ledger that needs hashing reaches Web Crypto, so an empty one still passes on such a page.
      result = fail("verifier-error", globalThis.crypto?.subtle ? error : "this browser cannot hash on this page, because Web Crypto needs HTTPS.");
    } finally {
      busy = false;
      button?.removeAttribute("aria-busy");
      if (button) button.disabled = false;
    }
    result ??= fail("verifier-error", "No result.");
    out.className = `v-out ${result.valid ? "ok" : "bad"}`;
    out.dataset.code = result.error?.code ?? "ok";
    out.textContent = result.valid
      ? `Intact: ${result.count} ${result.count === 1 ? "entry" : "entries"}${result.head ? `; head is entry ${result.head.seq}, ${result.head.hash.slice(0, 12)}…` : ""}.`
      : result.error?.code === "verifier-error"
        ? `Could not check the ledger: ${result.error.message}`
        : `Tampered or malformed: ${result.error?.code}${result.error?.line ? ` at line ${result.error.line}` : ""}. ${result.error?.message ?? ""}`;
  });
}
