# Site version 3: templates, hieroglyphs, a gold finish, a new header and site search

## What the owner asked for

In order, in their words:

1. "I TOLD U TO USE THE TEMPLATES … AND ADD SOME HEIROGLYPHIC SYMBOLS BESIDE RELATED STUFF FOR PREMIUM FEEL … (NON-AI GENERATED)"
2. "PREMIUM STUFF LIKE SMOOTH ANIMATION.. HOVER. CURSOR. SCROLLING."
3. "a better header with better animations to it and better structure and upgrade everything"
4. "check for any bugs or issues in the webiste or anything that needs upgrades and do them"
5. "Make everything more premium / ONLY UPGRADES NO DOWNGRADES"
6. "There must be smth where people can search the stuff they want like skills and others"

**Override, recorded.** The mission brief banned hieroglyphs, Egyptian motifs and a gold-and-black palette on the site. The owner's requests 1 and 5 reverse that for the website only. `site/DESIGN.md` §0 records which rules are overridden and which stand: no mock-ancient copy, and the credits page says the design is Egyptian-inspired and lists every source. Python identifiers, CLI verbs and error messages are unchanged.

## What was built

`site/DESIGN.md` §0 has the full design record, including what each template contributed. In short:

- **Templates, more literally.** Ox: light grey ground with white panels, big Geist headings with a serif accent, pill buttons with a turning arrow chip, magnetic buttons, card grids with a pointer spotlight. Tessera: the command pill above the headline, code cards with a header bar. Icessia: the dark closing band. No template code, images, fonts, logos or text was copied.
- **Real signs, not drawn by a model.** Thirteen hieroglyphs from Noto Sans Egyptian Hieroglyphs (OFL), extracted by `site/scripts/make_glyphs.py` (pinned google/fonts commit) into `site/src/data/glyphs.json`. Each chamber has one, beside its name in the menu, its page title and its cards. The mark and favicon are O1 over O29 (*pr-ꜥꜣ*, "great house"). Each page carries each outline once in a sprite and points to it.
- **Gold finish (`finish.css`).** Seals with a gold rim that turn to black stone on hover, a gilded carve-in, gold engravings behind page titles and the Home check, lit button edges, gold card edges, a fine grain. Gold never carries text.
- **Header (`head.css`).** A floating pill that tightens on scroll, a Chambers menu with each chamber's sign, a gliding ink pill, rolling labels, a search pill, a circular theme reveal and a full-screen phone menu. The menus are `<details>`, so they work without JavaScript.
- **Site search.** `/` or Ctrl/Cmd+K opens a dialog that searches 125 entries from `/search.json` (42 declarations, 28 documents, 23 canon skills, 20 agents, 12 pages) and, from two letters, the full skills catalog (`/catalog.json`). Arrow keys move, Enter opens, Escape closes. Without JavaScript the Search link goes to the catalog search on Canon. No third-party service: both indexes are built with the site.
- **Motion.** Reveal on scroll, rising headlines, count-up figures, a dot-and-ring cursor on fine pointers, magnetic buttons, a reading line, cross-document view transitions, a scroll-linked drift on the engravings where the browser supports scroll timelines. Everything is off under reduced motion. Scroll hijacking was left out on purpose: it overrides the reader's own scrolling and assistive technology.
- **Social cards** redrawn in the new style; `assets/social-preview.png` regenerated (1280×640).

## Bugs found and fixed

- Duplicate ids on `/trust/` and `/docs/harnesses/`, where an embedded Markdown file repeated heading ids. A rehype plugin now keeps ids unique; no page has a duplicate.
- A "/" separator that could start a wrapped line under the Home buttons on phones; separators are now drawn markers.
- The header's styles sat in a lower cascade layer and lost to component rules (a menu sign rendered tiny); moved up.
- The phone menu could be trapped inside the header's blur; the blur is dropped while the menu is open.
- The nav pill was measured mid-animation and sat 18 px low; it is measured again when the animation and fonts finish.
- The wordmark's accessible name did not contain its visible text (axe `label-content-name-mismatch`).
- In the search field, the first Escape cleared the text instead of closing the dialog.
- **No downgrades.** Version 3 first made Home slower: the hero text faded in, so the header became the largest paint, the command pill grew when the Copy button appeared (CLS 0.004–0.007), and every sign's outline was inlined at each use (Home HTML 113,579 B). The lede now paints at once, the pill keeps its height, and the outlines are in a sprite (Home HTML 62,867 B).

## Evidence

- `make check`: exit 0. 784 tests ran, OK (1 skipped). Policy evaluation 486/486.
- `npm run typecheck`: 0 errors. `npm run build`: contrast 44 pairs ok; check-dist 63 pages ok (no inline scripts, styles or handlers; no third-party resources; no banned words).
- `node tests/e2e.mjs`: 28 checks passed, on the final build. They include axe in light and dark at 1280 px on 64 pages and at 360 px on 8, run after entrance animations end with every scroll-revealed block shown; the search dialog in both themes (keyboard, axe on the dialog, Enter opens `/declarations/#d03`) and without JavaScript; reduced motion; 3,542 internal links; CSP and headers.
- Lighthouse 13.9.0, mobile (`reports/site/budgets.md`, `reports/site/lighthouse-v3.txt`). Version 2 and version 3 were built side by side. With gzip, as Vercel serves pages, version 3 scores 100 for performance on Home, Canon, The Weighing and Rosetta, with LCP 1.1 s and CLS 0 in every run. Version 2 had LCP 0.9–1.0 s on the inner pages and 1.0–2.0 s on Home. Accessibility, best practices and SEO were not saved for this version; they were measured for version 3.1 (`reports/site-v3.1.md`). Without compression, version 3 Home is 99 with LCP 1.7 s, against 100 and 1.1–1.2 s for version 2: the stylesheet grew from 36,826 B to 69,434 B.
- Screenshots of the header (closed, menu open, scrolled, phone menu), cards on hover, page titles, the hero, the footer and the search dialog, in both themes, were reviewed by eye.

## Unverified

- **The Egyptology.** Sign meanings and the reading of the mark come from standard sign lists and references, not checked against a primary source. The credits page says so.
- Browsers other than Chromium: Firefox, Safari and Windows browsers were not run. The circular theme reveal needs the View Transitions API; elsewhere the theme switches without it. The engraving drift needs scroll timelines; elsewhere the engravings stay still.
- The deployed site, until it is measured after release.
