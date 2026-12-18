# Site version 2: the template-led redesign

The owner supplied three website templates (Tessera, Ox and Icessia, mirrored Framer sites) and asked for the best of each, applied to the site's UI and UX only.

## Changed

- `site/DESIGN.md` section 0 records what each template contributed as a pattern, and where the brief overrode it. Sections 3 (colour), 4 (type) and 5 (layout) are rewritten.
- Type: Newsreader (display, with italic), Geist (text and the oversized Home heads) and Geist Mono (data), built by `site/scripts/make_fonts.py` from google/fonts with fontTools. Five WOFF2 files (Newsreader roman and italic, Geist roman and italic, Geist Mono), 140,528 B. Cormorant, Source Sans 3 and IBM Plex Mono are removed. The OG images use static instances of the new faces.
- Colour: the same token names and jobs, with a paper-like limestone and a deeper warm basalt, plus a `--panel` token for raised surfaces. `scripts/contrast.mjs` now also checks every text token on `--panel` (44 pairs pass).
- Layout: a ruled frame around every register, a floating pill header with a "Source" call to action, a meta strip and split hero on Home, an "ask" panel for the Home assessor whose top edge takes the level colour, oversized uppercase Home section heads, the sprint as numbered circles, rounded figure cards with the blind-split failure inverted, code cards with a header bar, and a docs sidebar with a current-page pill.
- `THIRD_PARTY_NOTICES.md` and the credits page list the new fonts and say that the templates were design reference only.
- `assets/social-preview.png` is regenerated from the new build.

Nothing was copied from the templates: they were studied offline from screenshots taken with JavaScript and the network off.

## Evidence

- `npm run typecheck`: 0 errors. `npm run build`: exit 0; check-data 29 claims, contrast 44 pairs, check-dist 61 pages ok.
- `node tests/e2e.mjs`: 24 checks passed (axe on every page in both themes, keyboard, no-JS, verifier vectors, headers, 2,634 internal links).
- Lighthouse after the review fixes: CLS 0 and 100 for accessibility, best practices and SEO in every run. LCP was 1.1–1.4 s, except two Home runs in ten at 2.3–2.4 s, which miss the 2.0 s budget (`reports/site/budgets.md`).
- `python tools/social_preview.py --check`: 1280x640, equal to the build.
- Screenshots: `reports/site/round-v2/` (24).

## Unverified

- Windows browsers; the deployed site (Phase 5 has not run its preview checks).
- `make_fonts.py` was run once, on Linux, with fontTools 4.55.3.
