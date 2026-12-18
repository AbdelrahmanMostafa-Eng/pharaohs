# Design: "The Weighing"

This file comes before any component. Every page must follow it. Where the build and this file disagree, fix one of them in the same commit.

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

1. **All artwork is original SVG line art drawn for this site:** the balance, the feather silhouette and the rounded status stamp. No museum photographs, no traced artwork and no other people's illustrations.
2. **No hieroglyphs in this release.** The brief allows real glyphs only when each meaning is verified against a museum or scholarly source.
   - The source fetch for that check was blocked from the build environment, so shen (V9), djed (R11) and the feather (H6) all stay out.
   - The feather in the balance is drawn as a plain feather shape. It is not offered as a glyph or given a caption claiming one.
3. The figures are treated factually and respectfully: no jokes, no "curse", no "secrets of the tomb", no mock-ancient microcopy.
4. The credits page says that the design is Egyptian-inspired and not a claim of authenticity. It lists every source and states whether it was opened.
5. Banned imagery:
   - pyramids, sphinxes, mummies;
   - gold-and-black "luxury" palettes;
   - papyrus textures and pseudo-hieroglyph fonts;
   - hieroglyph wallpaper, desert photographs, treasure-map textures.

## 3. Colour

There are two grounds, warm limestone and warm basalt. Each is a designed theme, not an inversion of the other.

Accents follow ancient pigments, and each accent has **one job**:

| Token | Light | Dark | Job (and only this job) |
|---|---|---|---|
| `--ground` | `#f3ede2` limestone | `#1c1b19` basalt | page |
| `--band` | `#ebe3d4` | `#24231f` | alternate registers, code, input fields |
| `--ink` | `#1f1b16` carbon black | `#ece5d8` | body text |
| `--ink-2` | `#51483b` | `#b9b0a0` | secondary text, captions |
| `--rule` | `#c2b49c` | `#45423a` | hairlines; never text |
| `--blue` | `#1d3fa0` Egyptian blue | `#9db3f2` | links, focus, neutral emphasis |
| `--green` | `#1f6a4a` malachite | `#79c9a1` | the word and badge "verified", nothing else |
| `--red` | `#9b3220` red ochre | `#ec8f72` | high and critical risk, the primary action, rubric headings |
| `--gold` | `#765815` | `#d8b665` | the "released" stamp only |

**Why these colours:**

- Egyptian blue is a manufactured pigment, so it suits the one interactive colour.
- Red ochre is the scribes' red ink. Rubrics marked headings and warnings in red, so red carries danger and the primary action.
- Gold appears in one place, the final stamp, so it never turns into a "luxury" palette.
- The research notes say "carnelian" is a stone, not a pigment, so the red is named red ochre.

**Contrast:** `npm run contrast` (`scripts/contrast.mjs`) computes the WCAG ratio of every text token on both grounds and on the band, in both themes. It fails the build below 4.5:1 for text tokens. `--rule` is decorative (hairlines between registers, never the only cue for meaning), so it is held to 1.5:1; form controls use `--ink` borders, which pass the 3:1 non-text rule. There are no gradients.

## 4. Type

| Role | Face | Why |
|---|---|---|
| Display | **Cormorant** 500/600 (Christian Thalmann, OFL) | High stroke contrast and sharp, chiselled serifs; it reads as cut rather than drawn. Set large (clamp 2.6–5.2 rem) with −0.02 em tracking. It is not Papyrus, not a pseudo-Egyptian face, and not Trajan. |
| Text | **Source Sans 3** variable (Paul D. Hunt, Adobe, OFL) | A humanist sans that is calm at 17–18 px and has a true italic. It is not Inter, Roboto, Arial, system-ui or Space Grotesk. |
| Data | **IBM Plex Mono** 400/500 (IBM, OFL) | A true monospace. Its numerals are tabular by design, so every number on the site lines up. |

**How the fonts load:**

- All three are self-hosted WOFF2, subset to Latin plus the typographic punctuation the copy uses. The total is about 87 KB across six files, and only the text face is preloaded.
- `font-display: swap`.
- Each face has a metric-matched fallback: a `local()` face with `size-adjust`, `ascent-override` and `descent-override`, measured in Chromium against Liberation Serif, Sans and Mono, which share Times New Roman, Arial and Courier New metrics. This keeps layout shift near zero.

## 5. Layout: registers

- **Grid:** 12 columns, max width 82 rem, a 1.5 rem gutter, and a fluid outer margin.
- **Registers:** every page is a stack of `.register` bands separated by 1 px `--rule` hairlines.
  - Each register has a mono section number (`§ 02`), a rubric-red heading and content.
  - The heading sits in columns 1–3 and the content in columns 4–12, which gives the asymmetric layout.
- **Sidenotes:** `aside.sidenote` sits in the right gutter (columns 10–12) on wide screens and inline below 64 rem.
- **Plates:** captions read "Pl. 3. Confusion matrix, weighing dev split. Source: …". Every figure is a numbered plate, and every caption names its source file or command.
- **Breaking the grid** is allowed three times on purpose:
  - the Home balance, which spans the full bleed;
  - the catalog matrix on Canon, which runs edge to edge;
  - the ledger viewer, which hangs into the left margin.

## 6. Motion

- There is one signature motion, **the weighing**:
  1. The task's pan sinks by an angle set by the level (low 2°, medium 5°, high 9°, critical 13°).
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
- A repeated card wall is not a component here. Lists are tables or ruled rows.

## 9. Technical rules

- No inline `<script>`. The CSP forbids it, and `scripts/check-dist.mjs` fails the build on any inline script or inline event handler.
- No third-party requests at runtime, no analytics and no external fonts.
- Every example works with JavaScript off, through precomputed engine output and `:target`.
