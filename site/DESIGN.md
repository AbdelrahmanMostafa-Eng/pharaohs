# Design: "The Weighing" (version 3)

This file comes before any component. Every page must follow it. Where the build and this file disagree, fix one of them in the same commit.

## 0. Version 3: closer to the templates, real signs, a gold finish

The owner rejected version 2 and asked for three things, in their words: use the templates, add "hieroglyphic symbols beside related stuff for premium feel", and make "everything more premium… only upgrades, no downgrades". Version 3 keeps the version 2 structure (registers, the assessor, every page and check) and changes the surface.

- **Templates, more literally.** Light grey ground (`#ebebeb`) with white panels, big Geist 650 headings with a Newsreader italic accent, pill buttons with a round arrow chip that turns on hover, magnetic buttons, card grids with a pointer spotlight (Ox); the command pill above the headline and code cards with a header bar (Tessera); the dark rounded closing band and card footers (Icessia). Dark theme: `#0a0a0a` ground, `#161616` panels.
- **Signs.** Thirteen real hieroglyphs from Noto Sans Egyptian Hieroglyphs (OFL), extracted by `scripts/make_glyphs.py` into `src/data/glyphs.json` and drawn from one SVG sprite per page (`GlyphSprite`, `Glyph`, `Sign`), so a repeated sign adds no weight. Each chamber has one: Declarations H6 feather, The Weighing F34 heart, Ledger Y3 palette, Canon R11 djed, Rosetta V10 cartouche, Docs Y1 papyrus, Trust D10 eye; the live check uses U38 scales. Captions give the Gardiner number and what the sign depicts. The mark is O1 over O29 (*pr-ꜥꜣ*, "great house", from standard references). The credits page lists every sign and says the meanings are sign-list readings not checked against a primary source.
- **The finish (`src/styles/finish.css`).** Each sign sits on a seal: a domed tile lit from the top left with an inner rim and a pressed-in sign. On hover the seal turns to black stone with a gold sign and a gold rim runs round it. Signs are carved in: the outline runs in gold, then fills with ink. Page titles and the Home check carry a large sign as a gold double-line engraving that drifts as the page scrolls. Section markers are gold lozenges; ink buttons have a lit top edge; chamber cards catch a gold edge under the pointer; the page ground has a fine neutral grain. **Gold is decoration only**: it never carries text, so every text colour is still one of the checked tokens.
- **Header (`src/styles/head.css`).** A floating pill of frosted glass (a thin tint over `blur(24px) saturate(1.8)`, with a lit top edge) that tightens on scroll, when a gold glint appears along its foot. Write `backdrop-filter` alone: given both spellings in one block, the minifier keeps only the prefixed one, which Chrome and Firefox ignore. The prefixed property for Safari before 18 sits in its own `@supports` rule. Never write `@supports not (a or -webkit-a)` either: the minifier turns it into `not (a)`, which matches Safari before 18 although it blurs. So the bar is solid by default and turns to glass inside `@supports` rules. Put every `:has()` rule in `@supports selector(:has(a))`, apart from its class fallback: a browser without `:has()` drops a whole selector list that holds one, and the minifier merges rules with the same body into one list (it also unwraps a lone `:is()`). The e2e suite reads the built CSS for both traps. Do not give the header (or any ancestor of the bar) a `view-transition-name`, which would make it a backdrop root; the name sits on the bar itself; a Chambers menu with each chamber's sign and a live-check card; one ink pill that glides between items; labels that roll on hover; a search pill; the theme switch, which reveals the new theme in a circle (View Transitions API); a full-screen menu on phones. Both menus are `<details>`, so they work without JavaScript.
- **Search.** `/` or Ctrl/Cmd+K opens a dialog over the page that searches pages, documents, declarations, canon skills and agents (`/search.json`) and the full skills catalog (`/catalog.json`), both built with the site. Without JavaScript the Search link goes to the catalog search on Canon.
- **Footer.** A dark stone slab in both themes, with rounded top corners and a gold edge along the top. It holds the name, the version and a one-line description; three link columns (Chambers with their signs, Read, Project) under gold lozenge headings; and a frieze of the thirteen signs on seals between two gold rules. On narrower screens the frieze becomes a scrolling strip whose right edge fades out. Below that sit a licence bar with a Back to top pill, and the name cast in gold, sinking into the stone. At the owner's request, no symbol sits beside the name.
- **Carving everywhere.** Every sign in a seal, the footer's chamber list and frieze, the menus and the Home statement is carved as it comes into view; signs that arrive together are carved in reading order, and the menus carve theirs again on each opening. The dash ends as `none`, so each outline closes with a proper join.
- **Disclosures.** A drawn caret that turns a quarter, and a smooth unfolding where `::details-content` and `interpolate-size` exist.
- **Search on phones.** The dialog shows a Close button there in place of the Esc hint, since phones have no Esc key.
- **Theme button.** An SVG sun disk (the sign ☉: a ring with a dot) inside a dotted ring of rays. For the dark theme a masked shadow slides across the disk, leaving a crescent, a small star appears, and the rays draw in. The dark state is styled for `[data-theme="dark"]` and for the system dark theme with no choice made. `theme.js` writes the label into a visually hidden span, never into the button's text, which would wipe the drawing.
- **Buttons.** One transition list for every button (`finish.css`), since a rule cannot add to another's list. A press scales to 0.96 and springs back. Copy shows a drawn tick on ink once copied; a busy button (`aria-busy="true"`) swaps its chip's arrow for a turning ring. Reduced motion: no spring or press, and the ring turns slowly, since it is the only sign of work.
- **Failure is designed too.** The live features fetch through `src/lib/net.ts` (a time limit, and errors sorted into offline, network, timeout, HTTP and unreadable). The assessor retries once on a dropped connection or a function starting up, checks the answer before drawing it, and on failure says why with a Try again button. Search falls back to the site's own index without the catalog. Copy selects the command where the clipboard is refused.
- **Motion.** Reveal on scroll, headline lines that rise, count-up figures, the Home statement darkening word by word, a dot-and-ring cursor on fine pointers, magnetic buttons, a reading line, a marquee that speeds up with the scroll, and cross-document view transitions. All of it is off under `prefers-reduced-motion: reduce`, where every element is shown in its final state. Scroll hijacking (inertial scrolling) was left out on purpose: it fights the reader's own settings and assistive technology.

### What version 3 overrides, and why

Section 2 below is the version 2 rule set. Three of its rules are overridden at the owner's explicit request and are marked there: rule 2 (no hieroglyphs), and from rule 5 the bans on a gold-and-black palette and on hieroglyph imagery as decoration. The grain is neutral noise, not a papyrus texture. Section 3's limits on gold, gradients and shadows are lifted for the gold finish. Gold still never carries body text, and glowing blobs stay banned, so the social card's glow was removed. Rules 3 and 4 stand: no jokes or mock-ancient copy, and the credits page states that the design is Egyptian-inspired and lists every source with its status.

## 0a. Version 2: what the redesign took from three reference templates

The owner supplied three commercial website templates (mirrored Framer sites) as **design direction only**. Nothing from them ships: no code, images, fonts, logos, testimonials or text. They were studied offline from screenshots taken with JavaScript and network access off. What each contributed, as a pattern re-drawn in this site's own CSS:

| Reference | Pattern taken | Where it lives here |
|---|---|---|
| Tessera (developer-docs template) | A ruled blueprint frame: vertical hairlines bound the content column and full-width rules cross them, with square nodes at the joins | every register (`.register > .wrap`) and the footer |
| Tessera | A serif display face with an italic second clause | the Home `h1`, page titles |
| Tessera | Code cards with a header bar (label left, copy right) | `Command` |
| Tessera | Docs sidebar with quiet uppercase group labels and a pill for the current page | `.doc-nav` |
| Ox (studio template) | A floating pill header with a dark call-to-action pill carrying a round arrow chip | `Base.astro` header |
| Ox | A three-part uppercase meta strip under the header | the top of Home |
| Ox | Oversized uppercase grotesk section heads with a dotted meta label | Home registers (`Register big`) |
| Ox | Process steps on dark numbered circles joined by a rule | the sprint (8 stages, 4 by 2) |
| Ox | Rounded stat cards, one of them inverted for emphasis | Numbers; the inverted card is the blind-split failure |
| Icessia (product template) | A warm near-black dark theme | the dark tokens (warm basalt, not neutral black) |
| Icessia | An "ask" panel: input, action pill with an inset arrow, suggestion chips | the Home assessor panel |

**Where the templates and the brief disagree, the brief wins:**

- The templates use glowing blobs, gradients and glass panels. The brief bans decorative gradients and glowing blobs, so there are none. The one coloured edge on the assessor panel is data: its colour is the current risk level.
- Icessia's glowing button became a flat pill. Ox's green "available" dot became an ink dot: green stays reserved for "verified".
- Ox's centred hero with a screenshot is banned; the Home hero stays a left-aligned thesis beside the working assessor.
- Ox repeats one card down the page. Repeated cards appear in one register, the Home figures. The other raised surfaces are single objects with one job each: the assessor panel, the page-title fact box, a code card, the changelog. Sidenotes, levels and lists stay ruled rows; the sprint is a process diagram.
- The templates' type (Framer-hosted faces) was not copied. The faces below are open-licence files taken from google/fonts.

## 1. Concept

The site alludes to the weighing-of-the-heart scene as it is popularly known: a balance, a feather, a scribe recording the result. None of its Egyptological detail could be verified from the build environment (see the Credits page), so no page states that detail as fact. The site maps the general image onto the product once and keeps the mapping consistent:

| Scene | Product | Where it appears |
|---|---|---|
| The weighing | the risk check (`pharaohs assess`) | the live assessor on Home and on The Weighing |
| The verdict | approve, ask or stop, set by the level | the stamp at the end of each assessment |
| The scribe's record | the evidence ledger | the Ledger page; the line appended under each assessment |
| The rounded stamp (called a cartouche in the code and copy history) | the stamp for a governance state (planned, authorized, verified, released) | the ledger viewer, the governance path, and status badges |
| Registers | the horizontal bands that organise every page | the whole layout |

**The theme is a layer, not a costume.**

- The myth is explained once, on the Method page.
- Everywhere else the words are plain product words: "risk check", "level", "ledger", "verified".
- No code identifier, CLI verb or error message uses the theme.

## 2. Cultural care (rules, not suggestions)

1. **All artwork is original SVG line art drawn for this site, or a sign from the Noto font (version 3).** No museum photographs, no traced artwork and no other people's illustrations.
2. *Overridden in version 3 at the owner's request (section 0): the site now shows thirteen signs from Noto Sans Egyptian Hieroglyphs, with their sign-list meanings marked as unchecked on the credits page.* Version 2 rule: **No hieroglyphs in this release.** The brief allows real glyphs only when each meaning is verified against a museum or scholarly source.
   - The source fetch for that check was blocked from the build environment, so shen (V9), djed (R11) and the feather (H6) all stay out.
   - The feather in the balance is drawn as a plain feather shape. It is not offered as a glyph or given a caption claiming one.
3. The figures are treated factually and respectfully: no jokes, no "curse", no "secrets of the tomb", no mock-ancient microcopy.
4. The credits page says that the design is Egyptian-inspired and not a claim of authenticity. It lists every source and states whether it was opened.
5. Banned imagery (*version 3 lifts the gold-and-black ban and uses real signs as emblems, at the owner's request; the rest stands*):
   - pyramids, sphinxes, mummies;
   - gold-and-black "luxury" palettes;
   - papyrus textures and pseudo-hieroglyph fonts;
   - hieroglyph wallpaper, desert photographs, treasure-map textures.

## 3. Colour

There are two grounds, warm limestone and warm basalt. Each is a designed theme, not an inversion of the other. Version 2 lightens the limestone toward paper and deepens the basalt toward Icessia's near-black, keeping both warm.

Accents follow ancient pigments, and each accent has **one job**:

| Token | Light | Dark | Job (and only this job) |
|---|---|---|---|
| `--ground` | `#f6f2ea` limestone | `#141310` basalt | page |
| `--band` | `#eee8dc` | `#1b1a16` | alternate registers, code, input wells |
| `--panel` | `#fcfaf6` | `#211f1b` | the raised surfaces: header pill, assessor panel, stat cards, code cards |
| `--ink` | `#1b1813` carbon black | `#efe9dd` | body text; the dark pills and numbered circles |
| `--ink-2` | `#575045` | `#aaa193` | secondary text, captions, group labels |
| `--rule` | `#c4b9a6` | `#44403a` | hairlines and the frame; never text |
| `--blue` | `#1d3fa0` Egyptian blue | `#9db3f2` | links, focus, neutral emphasis, the medium level |
| `--green` | `#1f6a4a` malachite | `#79c9a1` | the word and badge "verified", nothing else |
| `--red` | `#a1341e` red ochre | `#ee9378` | high and critical risk, the primary action, the rubric dot of a section label |
| `--gold` | `#765815` | `#d8b665` | the "released" stamp only |

**Why these colours:**

- Egyptian blue is a manufactured pigment, so it suits the one interactive colour.
- Red ochre is the scribes' red ink. Rubrics marked headings and warnings in red, so red carries danger, the primary action and the small rubric dot before each section label.
- Version 2 kept gold to one place, the final stamp. Version 3 widens it to the finish (seal rims, rules, signs and the footer name) at the owner's request, but gold still never carries body text, so the contrast check is unchanged.
- The research notes say "carnelian" is a stone, not a pigment, so the red is named red ochre.

**Contrast:** `npm run contrast` (`scripts/contrast.mjs`) computes the WCAG ratio of every text token on the ground, the band and the panel, in both themes, and fails the build below 4.5:1. `--rule` is decorative (hairlines, never the only cue for meaning), so it is held to 1.5:1; form controls use `--ink` borders, which pass the 3:1 non-text rule. Version 2 had no gradients and shadows only under the floating header pill and the Home assessor panel. Version 3 uses gradients for the gold (rims, rules, the footer name) and soft shadows under seals, cards and the footer slab. It still has no glows.

## 4. Type

| Role | Face | Why |
|---|---|---|
| Display | **Newsreader** (Production Type, OFL), variable weight 400–600, optical size fixed at 48 | A sharp, high-contrast text-and-display serif with a true italic. Its cut wedge serifs carry the "chiselled authority" the brief asks for without imitating anything Egyptian. Set large with −0.03 em tracking; the second clause of a headline is set in italic. |
| Text and grotesk heads | **Geist** (Vercel and Basement Studio, OFL), variable weight 400–700, roman and true italic | A neo-grotesque with open apertures, calm at 16–17 px. At weight 700, uppercase and tight tracking it gives the Home section heads their poster scale. It is not Inter, Roboto, Arial, system-ui or Space Grotesk. |
| Data | **Geist Mono** (same authors, OFL), variable weight 400–600 | A true monospace drawn as Geist's companion; numerals are tabular, so every figure lines up. |

**How the fonts load:**

- `scripts/make_fonts.py` (dev-only, fontTools) builds every file from the official google/fonts sources: it subsets to Latin plus the arrows, minus and comparison signs the copy uses, limits the axes, and writes WOFF2. Five files, 140,528 B in all; Newsreader roman, Geist roman and Geist Mono are preloaded (Geist Mono because claim ids and badges sit inside the paragraphs that are often the largest paint). The source fonts have no boxes or checks (■ □ ✓), Newsreader has no arrows and Geist Mono has no box-drawing lines; those few characters fall through to the local fallback face.
- `font-synthesis: none`: every weight and style the CSS asks for exists in a shipped file, so the browser never fakes bold or italic.
- The same script writes static TTF instances for the build-time OG images (`src/og/`).
- `font-display: swap`.
- Each face has a metric-matched fallback: a `local()` face with `size-adjust`, `ascent-override` and `descent-override` computed by the script from the shipped instances against Liberation Serif, Sans and Mono (metric twins of Times New Roman, Arial and Courier New).

## 5. Layout: registers in a ruled frame

- **Grid:** 12 columns, max width 82 rem, a 1.5 rem gutter, and a fluid outer margin.
- **The frame:** each register's content box is bounded by vertical hairlines, and the registers' top rules cross them, so the page reads as one ruled sheet. A small square node marks each join. Below 40 rem the side rules drop away.
- **Registers:** every page is a stack of `.register` bands.
  - The section label is mono uppercase, led by a rubric-red dot: `● 02 / Numbers`.
  - Ordinary registers put the heading (Newsreader) in columns 1–3 and the content in columns 4–12, the asymmetric layout of v1.
  - Home registers are `big`: an uppercase Geist heading across the full width, content below.
- **The header** floats: a pill on the panel colour, 0.75 rem below the top of the viewport, with the wordmark, the main navigation, the theme button and a dark "Source" pill.
- **Sidenotes:** `aside.sidenote` sits in the right gutter (columns 10–12) on wide screens and inline below 64 rem.
- **Plates:** captions read "Pl. 3. Confusion matrix, weighing dev split. Source: …". Every figure is a numbered plate, and every caption names its source file or command.
- **Breaking the grid** is allowed three times on purpose:
  - the Home assessor panel, which rises out of the frame on a raised surface;
  - the catalog matrix on Canon, which runs edge to edge;
  - the ledger viewer, which hangs into the left margin.

## 6. Motion

- There is one signature motion, **the weighing**:
  1. The task's pan sinks by an angle set by the level (low 2°, medium 5°, high 9°, critical 13°). In version 3 the scales sign (U38) tilts instead, by low 2°, medium 4°, high 7°, critical 10°.
  2. The beam settles over 560 ms on a damped curve.
  3. The verdict stamps into the rounded stamp: 180 ms scale from 1.12 to 1 with opacity.
  4. A line appends to the ledger strip: 200 ms.
- **The page-load reveal** is a 400 ms fade of the first register, and only that.
- **Micro-interactions** run 150–200 ms.
- **`prefers-reduced-motion: reduce`** sets every duration to 0 and shows the final state.
- **Screen readers:** a live region announces the verdict as text, for example: "Assessed: critical. The balance tips fully toward the task. Confirmation required." The SVG is `aria-hidden`.

## 7. Voice

- Write as a precise engineer: specific, dry, evidence-led. Every number links to its row in `docs/claims.md` (shown as a superscript claim id). Limits are stated where the number is, not in a footnote elsewhere.
- **Banned:** supercharge, unleash, seamless, next-generation, revolutionize, elevate, game-changer, cutting-edge, robust, leverage, delve, "ancient secrets", "unlock the power". `scripts/check-dist.mjs` checks the visible text of the built HTML for them and fails the build.
- **Also avoided:** rule-of-three cadences, "not just X but Y", stacked em dashes, rhetorical-question headings, empty intensifiers.

## 8. Components (hand-authored CSS, cascade layers)

- **Layers:** `@layer reset, tokens, base, layout, components, utilities;`. There are no frameworks, no Tailwind and no icon set.
- **Components:**
  - `Register`: a numbered band.
  - `Plate`: a captioned figure.
  - The state stamp: CSS on the rendered result (`.stamp`), not a component.
  - `Balance`: the SVG scale.
  - `Assessor`: the form, the precomputed examples and the result.
  - `ClaimRef`: a superscript link to a claim row.
  - `Arrow`: the one arrow glyph (SVG), used in the call-to-action chips.
  - `Command`: a code card with a header bar and a copy button.
- A repeated card wall is not a component here. Repeated cards appear in one register, the Home figures. The other raised surfaces are single objects with one job each: the assessor panel, the page-title fact box, a code card, the changelog. Sidenotes, levels and lists stay ruled rows; the sprint is a process diagram.

## 9. Technical rules

- No inline `<script>`. The CSP forbids it, and `scripts/check-dist.mjs` fails the build on any inline script or inline event handler.
- No third-party requests at runtime, no analytics and no external fonts.
- Every example works with JavaScript off, through precomputed engine output and `:target`.

## Agents' logos, Back to top, and page changes (version 3.2)

- **Agents' logos** come from Simple Icons (CC0) through `tools/agent_logos.py`. They are drawn in the ink colour on a seal, so they follow the theme and sit with the hieroglyphs.
  - An agent with no published logo gets its initial on the same seal. Never draw a logo by hand.
  - Check each icon's title and source before mapping it: Simple Icons' "amp" is the AMP web project, not the Amp agent.
  - The logos are their owners' trademarks; the Rosetta page says so.
- **Back to top** is a seal cut from the footer slab. It sits inside the footer landmark, so it takes the slab's colours in both themes.
  - Its ring is `stroke-dashoffset` driven by `--p`, which the script sets through the CSSOM (not a `style` attribute, which the CSP forbids).
  - Hidden means `visibility: hidden`, so it is out of the tab order too.
- **View transitions:** a named element's snapshot is drawn on its own, so its `backdrop-filter` has nothing behind it. The header's transition group carries the blur instead.
  - The snapshots use `object-fit: none`, so a change in width cross-fades rather than stretching the text.
