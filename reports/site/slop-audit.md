# Slop audit (brief section 9.6)

## Version 2 (template-led redesign)

`round-v2/` holds the first screen of Home, The Weighing and Rosetta at 360, 768, 1280 and 1728 px in both themes (24 JPEGs). The builder checked them against the brief's banned list:

| Banned pattern | Version 2 |
|---|---|
| Decorative gradients, glowing blobs, glass | None. The templates' glows were dropped; the only coloured edge (the Home panel's top) is the current risk level. |
| Centred hero with pill badge, two buttons and a screenshot | The hero is left-aligned beside a working assessor. It has two buttons, no badge and no screenshot. |
| One card component repeated down the page | Repeated cards appear in one register, the Home figures. The other raised surfaces are single objects with one job each: the assessor panel, the page-title fact box, a code card, the changelog. Sidenotes, levels and lists stay ruled rows; the sprint is a process diagram. The spec review found the first draft also boxed sidenotes and the levels list; both went back to ruled rows. |
| Egyptian cliché | Unchanged from version 1: original line art only, no glyphs, no gold-and-black palette (the dark theme is warm basalt with gold confined to the released stamp). |
| Copy that would fit any product | The new copy is five short strings: the meta strip ("Risk checks, declarations and a ledger for coding agents", "Works offline") and the button labels "Install it", "Read the method", "Source". |

Fixed during the round: the Home panel's controls overlapped (they kept their outer grid areas), the phone header pushed the Source button onto its own row, the sprint ran to one column on phones, and the docs sidebar clipped its current-page pill.


The builder graded these rounds. The Gate 4 reviewers re-grade from the same screenshots and are not bound by these grades.
The screenshots show the first screen of Home, The Weighing and Rosetta at 360, 768, 1280 and 1728 px wide, in the light and dark themes (24 per round):

- `round-1/` is the build as first finished, with all eight pages built.
- `round-3/` is the build after the fixes.
- `round-3/full/` holds full-page JPEGs of Home, Declarations, The Weighing, Ledger, Canon, Rosetta and Trust at 1280 px (light). It also holds Home, The Weighing and Rosetta at 1280 and 360 px in dark. These are the evidence for the grades below that rest on content below the first screen: the confusion matrix, the catalog matrix, the ledger view and the declarations tables.

**Not kept.** The plan asked for a `round-0/` of the shell and Home before the other pages were built. Home was reviewed from screenshots at that point (they led to the hero restructure), but those screenshots stayed in a scratch folder and were not committed. The round-2 screenshots were replaced by round 3. Both gaps are recorded in the plan's decision log.

## Round 1 findings

| # | Finding | Where | Fix |
|---|---|---|---|
| 1 | On tablet and phone, the drawing of the balance filled the screen, so the playground input sat below the first screen. | The Weighing at 360 and 768; Home at 768 | In one column the input now comes before the drawing on The Weighing, and the drawing is capped at 24rem. |
| 2 | The theme button appeared after load and pushed the page 53 px down on phones. This is a layout shift a reader sees. | every page at 412 px (Lighthouse CLS 0.053) | The button keeps its box from first paint and sits on the wordmark row. |
| 3 | The examples heading on Home skipped a level. | Home | It is an h2 when the assessor is the hero. |

## Round 2 findings

| # | Finding | Where | Fix |
|---|---|---|---|
| 4 | On wide screens the page titles left the right half of the first screen empty. | The Weighing and Rosetta at 1280 and 1728 | Three figures now sit beside the title, each taken from the claims ledger with its claim id. The Weighing shows the failing blind numbers next to the dev number. Rosetta shows how many agents can block a call and the standard hook's catch rate. |
| 5 | The form, when revealed, moved the page and made the placeholder a late LCP. | The Weighing (CLS 0.039, LCP 2.0 s) | The form is drawn at first paint when JavaScript is on. |

## Grades after round 3

| Dimension | Grade | Evidence |
|---|---|---|
| Typography | A− | Cormorant for display only, Source Sans 3 for text and IBM Plex Mono for data, all self-hosted subsets (87 KB). The fallbacks are measured with size-adjust and ascent overrides, so swapping fonts moves no line on the first screen (CLS 0). Mono is used only for numbers, commands and identifiers. |
| Colour | A− | Warm paper and ink, with one job per accent: red for risk and the current page, green for "verified" only, gold for "released" only, blue for links. `scripts/contrast.mjs` checks 30 text and rule pairs in both themes at build time. No gradients anywhere. |
| Layout rhythm | B+ | The site uses registers on a 12-column grid with banded rows, sidenotes and numbered plates, plus three deliberate grid breaks (DESIGN.md). After round 3 the first screen is full at every width. Most of the remaining pages use the same register pattern, so a long page can feel uniform. |
| Copy | A− | Plain declarative sentences that name limits, for example "None has passed yet", "fails the bar". The banned-word gate in `check-dist.mjs` passes on 61 pages. |
| Imagery | A− | One drawing, the balance, made for the site as hand-authored SVG, with a document in one pan and a feather in the other. No stock images, no illustrations of people, no icon set. |
| Motion | A− | One motion only: the beam settles when a level arrives (`--settle`). It is off under `prefers-reduced-motion`, which the e2e test checks. The text equivalent is the `aria-live` announcement, which the e2e test also checks. |
| Component originality | A− | Full pages in `round-3/full/` show these. The site uses: the balance driven by a CSS custom property; the level stamp; the governance path drawn as cartouche-like steps; the ledger strip of entries appended in a visit; a confusion matrix plate; the catalog matrix (■ □ ·) that shows most entries are scaffolds; and the facts column. There are no cards in a grid and no pill badges in the hero. |
| Data honesty | A | Every figure is pulled from `docs/claims.md` with `fromClaim()`, and the build fails if a value is missing or its pattern does not match. Two tamper tests confirm this (see budgets.md). Blind and failing numbers sit beside the good ones. The badges say "verified 0". |
| Cultural care | B+ | The site is Egyptian-inspired, without claiming authenticity: no hieroglyphs, no pyramids, no gold-on-black, and no "ancient secrets". After Gate 4, the Method page states no Egyptological detail as fact: it names the popular image and points to the Credits page, where each source is marked unverified. **Unverified:** none of the Egyptological sources could be opened from this environment (403, 429 or empty responses), so the credits list them as unverified, and no glyph or motif was drawn from them. |

Every dimension is at B+ or better, so the gate passes after three rounds.

## Automatic fails, checked

- Decorative gradients: none (`grep gradient site/src` finds nothing).
- Centered hero with a pill and two buttons: no. The hero is left-aligned text with the working assessor beside it.
- Three-column icon grid: none. The closest call is the badge key on Rosetta: three short definitions in text beside the register heading, with no icons. It was kept because each item is a definition someone needs.
- Tailwind or shadcn look: no utility framework; the CSS is hand-authored in cascade layers.
- Fake statistics: none (see data honesty).
- Repeated cards: none. Lists are tables, definition lists or registers.
- Egyptian cliché: none.
