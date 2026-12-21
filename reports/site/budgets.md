# Site budgets

## Version 3.1 (2026-12-18 to 19)

Measured on commit 71206c1, with `gzip -9 -c`:
- The shared stylesheet is 80,235 B (16,717 B), up from 69,482 B (14,656 B) at commit d8cf94c, version 3 as merged. The growth pays for the footer, the glass, the theme button, the button states, the disclosures, print styles and the older-browser fallbacks.
- Home also loads an 8,588 B page stylesheet (2,510 B). Home's HTML is 66,081 B (17,048 B).
- JavaScript on Home: 10,874 B in all, from `theme.js` 1,276 B, the shared script (header, quick search, copy buttons) 5,380 B, the assessor 3,623 B and the fetch helper they share 595 B. The budget is about 60 KB.

Lighthouse in all four categories, two runs per page, with gzip (`lighthouse-v3.1.txt`):

| Page | Performance | Accessibility | Best practices | SEO | LCP | CLS | TBT |
|---|---|---|---|---|---|---|---|
| Home | 100, 100 | 100, 100 | 100, 100 | 100, 100 | 1.1 s | 0 | 20–50 ms |
| Canon | 100, 100 | 100, 100 | 100, 100 | 100, 100 | 1.1 s | 0 | 50–60 ms |
| Declarations | 100, 100 | 100, 100 | 100, 100 | 100, 100 | 1.1 s | 0 | 20 ms |
| The Weighing | 100, 100 | 100, 100 | 100, 100 | 100, 100 | 1.1 s | 0 | 0 ms |
| Docs: Method | 100, 100 | 100, 100 | 100, 100 | 100, 100 | 0.9 s | 0 | 0 ms |

An earlier round on commit 617f42e, before the glass, the buttons and the review fixes, gave the same scores.

The version 3 section below gave 69,434 B, 14,642 B and 8,744 B. Those figures came from a working tree before the last version 3 commit; the commit as merged measured 69,482 B, 14,656 B and 8,742 B.

## Version 3 design (2026-12-18)

Version 3 adds a gold finish, the hieroglyph signs, a richer header and a search dialog, so the shared stylesheet grew from 36,826 B to 69,434 B (14,642 B with `gzip -9`), and Home also loads an 8,744 B page stylesheet. The first build inlined every sign's outline at each use, which made the Home HTML 113,579 B; the outlines are now in one sprite per page (`GlyphSprite.astro`), and Home is 62,867 B.

Version 2 (commit 90a4c40) and version 3 were built side by side and measured with the same Lighthouse settings as below, performance only, on two scratch servers: one that gzips text, as Vercel does, and one that does not, as `tests/serve.py`. `lighthouse-v3.txt` has every run.

| Page | v2, gzip | v3, gzip | v2, no compression | v3, no compression |
|---|---|---|---|---|
| Home | 99–100; LCP 1.0–2.0 s (3 runs) | 100; LCP 1.1 s (3 runs) | 100; LCP 1.1–1.2 s (2) | 99; LCP 1.7 s (2) |
| Canon | 100; LCP 0.9 s (2) | 100; LCP 1.1 s (2) | not run | not run |
| The Weighing | 100; LCP 1.0 s (2) | 100; LCP 1.1 s (2) | not run | not run |
| Rosetta | 100; LCP 0.9 s (1) | 100; LCP 1.1 s (1) | not run | not run |

CLS was 0 in every run. TBT was 0–70 ms in version 3 and 0 in version 2.

**What this means.** With compression, version 3 meets the budget on every page measured, and Home no longer has the slow outliers; the other pages paint 0.1–0.2 s later than in version 2, the cost of the larger stylesheet. Without compression the stylesheet costs about 0.5 s on Home. The deployed site is measured again after release.

## Version 2 design (2026-12-18)

After the template-led redesign (`site/DESIGN.md` section 0) and both review rounds, Lighthouse 13.9.0 was run with the same settings as below. Every run scored 100 for accessibility, best practices and SEO, and CLS was 0 in every run.

| Page | Runs | LCP | Performance |
|---|---|---|---|
| Home `/` | 10 | 1.1–1.2 s in 8 runs; 2.3 s and 2.4 s in 2 | 100, or 98 in the two slow runs |
| The Weighing `/weighing/` | 6 | 1.2–1.4 s | 100 |
| Rosetta `/rosetta/` | 6 | 1.2–1.4 s | 100 |

**The budget (LCP under 2.0 s) is not met on every Home run.** Two Home runs in ten came in at 2.3 to 2.4 s. Before Geist Mono was preloaded, Rosetta and The Weighing showed the same 2.4 s outlier; there the largest paint is a paragraph that contains claim ids and badges in the mono face. Preloading the Newsreader italic as well made no difference (one slow run in six), so it is not preloaded. The cause of the remaining Home outlier is not known; it is open for the Phase 5 measurement on the deployed site.

The JSON files beside this one are from the last of those runs. Fonts are now five WOFF2 files, 140,528 B in all (`du -cb site/dist/fonts/*.woff2`), three of them preloaded (Newsreader, Geist and Geist Mono). The copy-button script grew by 2 bytes gzipped because it now finds its command through the code card. The sections below record the version 1 measurements.


Measured on 2026-12-18 against `site/dist` served by `site/tests/serve.py`, which applies the `vercel.json` headers and runs the real `api/assess.py` handler.
This is a local server with no CDN. Phase 5 measures the deployed preview again.

## Lighthouse, mobile (Lighthouse 13.9.0, Chromium 1243, default mobile emulation and throttling)

`lighthouse-runs.txt` records the five final rounds, one line per run as Lighthouse printed it. The JSON of the last run of each page is saved as `lighthouse-home.json`, `lighthouse-weighing.json` and `lighthouse-rosetta.json`.

| Page | Performance | Accessibility | Best practices | SEO | LCP | CLS |
|---|---|---|---|---|---|---|
| Home `/` | 100 | 100 | 100 | 100 | 1.1 s | 0 |
| The Weighing `/weighing/` | 100 | 100 | 100 | 100 | 1.2–1.4 s | 0 |
| Rosetta `/rosetta/` | 100 | 100 | 100 | 100 | 1.1–1.2 s | 0 |

Budget: ≥95 in every category, LCP under 2.0 s, CLS under 0.02. All three pages meet it in all 15 recorded runs.

These runs led to six fixes:

- **Theme button (CLS 0.053).** The script revealed the button and pushed the page down on phones. It now keeps its box from first paint and sits on the wordmark row.
- **Assessor form (CLS 0.039, LCP 2.0 s).** The form did the same on The Weighing, and its revealed placeholder counted as a late LCP. The form is now drawn at first paint when JavaScript is on.
- **Italic face.** The italic phrase in the Home lede rewrapped when the font arrived. The italic face is now preloaded.
- **Heading order.** The examples heading on Home skipped a level, from h1 to h3. It is now an h2 there.
- **Wordmark and headings.** Before the preloads, runs split between about 1.2 s and about 2.0 s. In the slow runs the LCP was the wordmark, a heading or text that contains a claim id or badge, and it waited on a font found only after the CSS loaded: Cormorant 600 or IBM Plex Mono. Those three faces are now preloaded. With them, no recorded run came in above 1.4 s.

## JavaScript, `gzip -9 -c`, every script a page loads

| Page | JS | Files |
|---|---|---|
| Home | 3,758 B | `theme.js` 573, assessor 2,898, copy buttons 287 |
| The Weighing | 3,756 B | the same three |
| Rosetta | 860 B | `theme.js` 573, copy buttons 287 |

Budget: Home JS under about 60 KB gzipped. The pages load no framework runtime.
An earlier draft of this file gave 3,608 B for Home, measured with Python's `gzip.compress(level=9)`. The `gzip` CLI writes a larger header, and the table now uses the CLI, so it reproduces exactly.

## Headers (`curl -sI` on the local server)

`headers.txt` holds the output. It shows CSP with `script-src 'self'` and no `unsafe-inline`, plus HSTS, `nosniff`, Referrer-Policy, Permissions-Policy, COOP and `X-Frame-Options: DENY`.
**Unverified on Vercel** until the Phase 5 preview, where `curl -I` is run again.

## Build-time guards

- Every claim a page quotes is checked: `check-data.mjs` fails when a page quotes a claim that no check covers. It compares C-001, C-002, C-012, C-025 and C-026 with figures that `tools/site_data.py` recomputes from the repository. C-003 is checked in CI by `tools/check_claims.py --coverage`, which also reruns the suite for C-002.
- Tamper test 3 changed C-002 to 781 in `docs/claims.md`, as the Gate 4 reviewer did. The check exited 1: "the test collection (unittest discover -s tests) has 780".
- Tamper test 4 changed the standard catch rate in C-025 to 77.9%. The check exited 1 against `evaluation/hooks/results.json`.
- Tamper test 1 raised the declaration count in `site/src/data/chambers.json` by one. `scripts/check-data.mjs` exited 1: "C-021: claims.md says "42 of 42" but hieroglyphics/chambers.json gives "42 of 43"".
- Tamper test 2 changed C-021 in `docs/claims.md` to 999. The check exited 1 and reported both the stale `claims.json` and the mismatch.
- Both files were restored afterwards, and the check passed again.
