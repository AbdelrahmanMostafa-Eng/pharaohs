// Fetching JSON with a time limit, for the scripts that talk to the site's own files and function.

/** navigator.onLine is false only when the device knows it has no connection; true proves nothing. */
const offline = (): boolean => navigator.onLine === false;

export type FailKind = "offline" | "network" | "timeout" | "aborted" | "http" | "parse";

/** Why a request failed, in a form the page can explain to a reader. */
export class FetchError extends Error {
  constructor(
    readonly kind: FailKind,
    message: string,
    readonly status = 0,
    readonly body: unknown = null,
  ) {
    super(message);
    this.name = "FetchError";
  }
}

/** GET or POST and parse JSON. Rejects with a FetchError on no connection, a time-out, a caller's abort, a non-2xx
    answer (with the parsed body, when it has one) or a body that is not JSON. */
export async function fetchJSON<T>(url: string, init: RequestInit = {}, ms = 10_000, signal?: AbortSignal): Promise<T> {
  if (offline()) throw new FetchError("offline", "You are offline.");
  const ctrl = new AbortController();
  let timedOut = false;
  const timer = window.setTimeout(() => { timedOut = true; ctrl.abort(); }, ms);
  const forward = () => ctrl.abort();
  if (signal?.aborted) ctrl.abort();
  signal?.addEventListener("abort", forward, { once: true });
  try {
    let response: Response;
    try {
      response = await fetch(url, { ...init, signal: ctrl.signal });
    } catch {
      if (timedOut) throw new FetchError("timeout", `No answer within ${Math.round(ms / 1000)} seconds.`);
      if (signal?.aborted) throw new FetchError("aborted", "Cancelled.");
      throw new FetchError(offline() ? "offline" : "network", "The connection failed.");
    }
    let body: unknown = null;
    let parsed = true;
    try { body = await response.json(); } catch {
      parsed = false;
      if (timedOut) throw new FetchError("timeout", `No answer within ${Math.round(ms / 1000)} seconds.`);
      if (signal?.aborted) throw new FetchError("aborted", "Cancelled.");
    }
    if (!response.ok) throw new FetchError("http", `HTTP ${response.status}`, response.status, body);
    if (!parsed) throw new FetchError("parse", "The answer was not JSON.", response.status);
    return body as T;
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener("abort", forward);
  }
}

/** Waits ms, or less if the signal aborts. */
export const pause = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve) => {
    const t = window.setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => { window.clearTimeout(t); resolve(); }, { once: true });
  });
