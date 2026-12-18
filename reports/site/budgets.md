# Site budgets

Measured on 2026-12-18 against `site/dist` served by `site/tests/serve.py`, which applies the `vercel.json` headers and runs the real `api/assess.py` handler.
This is a local server with no CDN. Phase 5 measures the deployed preview again.

## Lighthouse, mobile (Lighthouse 13.9.0, Chromium 1243, default mobile emulation and throttling)

The last run is saved as `lighthouse-home.json`, `lighthouse-weighing.json` and `lighthouse-rosetta.json`.
The table lists the range over the final five runs of each page, which were taken after the last change to the layout.

| Page | Performance | Accessibility | Best practices | SEO | LCP | CLS |
|---|---|---|---|---|---|---|
| Home `/` | 99–100 | 100 | 100 | 100 | 1.1–1.8 s | 0 |
| The Weighing `/weighing/` | 100 | 100 | 100 | 100 | 1.2–1.3 s | 0 |
| Rosetta `/rosetta/` | 99–100 | 100 | 100 | 100 | 1.1–1.8 s | 0 |

Budget: ≥95 in every category, LCP under 2.0 s, CLS under 0.02. All three pages meet it on every run recorded here.

Four fixes came out of these runs:

- The theme button was revealed by script and pushed the page down on phones (CLS 0.053). It now keeps its box from first paint and sits on the wordmark row.
- The assessor form behaved the same way on The Weighing (CLS 0.039). Its revealed placeholder also counted as a late LCP (2.0 s). The form is now drawn at first paint when JavaScript is on.
- The italic face is preloaded, because the italic phrase in the Home lede rewrapped when the font arrived.
- The examples heading on Home skipped a level (h1 to h3). It is now an h2 there.

## JavaScript, gzip -9, every script a page loads (static imports followed)

| Page | JS | CSS | HTML |
|---|---|---|---|
| Home | 3,608 B | 6,541 B | 5,735 B |
| The Weighing | 3,608 B | 6,541 B | 9,972 B |
| Rosetta | 795 B | 6,541 B | 4,612 B |

Budget: Home JS under about 60 KB gzipped. The pages ship no framework runtime. Astro emits each page's own module script, and the scripts are `theme.js`, the copy button and the assessor.

## Headers (`curl -sI` on the local server)

`headers.txt` holds the output. It shows CSP with `script-src 'self'` and no `unsafe-inline`, plus HSTS, `nosniff`, Referrer-Policy, Permissions-Policy, COOP and `X-Frame-Options: DENY`.
**Unverified on Vercel** until the Phase 5 preview, where `curl -I` is run again.

## Build-time guards

- Tamper test 1 raised the declaration count in `site/src/data/chambers.json` by one. `scripts/check-data.mjs` exited 1: "C-021: claims.md says "42 of 42" but hieroglyphics/chambers.json gives "42 of 43"".
- Tamper test 2 changed C-021 in `docs/claims.md` to 999. The check exited 1 and reported both the stale `claims.json` and the mismatch.
- Both files were restored afterwards, and the check passed again.
