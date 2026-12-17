// In-browser ledger verification with the repository's own verifier (src/vendor/verify.js is a byte copy of
// hieroglyphics/ledger/verify.js). Nothing leaves the page.
// @ts-expect-error -- plain JavaScript module without type declarations
import { verifyLedger } from "../vendor/verify.js";

interface Sample { name: string; about: string; anchor: string; text: string }
interface Result { valid: boolean; count: number; head: string | null; error: { code: string; line: number | null; message: string } | null }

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

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    let result: Result;
    try {
      result = await verifyLedger(text.value, { anchor: anchor.value.trim() || null });
    } catch (error) {
      result = { valid: false, count: 0, head: null, error: { code: "verifier-error", line: null, message: String(error) } };
    }
    out.className = `v-out ${result.valid ? "ok" : "bad"}`;
    out.dataset.code = result.error?.code ?? "ok";
    out.textContent = result.valid
      ? `Intact: ${result.count} ${result.count === 1 ? "entry" : "entries"}${result.head ? `, head ${result.head.slice(0, 12)}…` : ""}.`
      : `Tampered or malformed: ${result.error?.code}${result.error?.line ? ` at line ${result.error.line}` : ""}. ${result.error?.message ?? ""}`;
  });
}
