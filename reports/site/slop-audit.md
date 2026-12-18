# Slop audit (brief section 9.6)

The builder graded these rounds. The Gate 4 reviewers re-grade from the same screenshots and are not bound by these grades.
The screenshots show the first screen of Home, The Weighing and Rosetta at 360, 768, 1280 and 1728 px wide, in the light and dark themes (24 per round):

- `round-1/` is the build as first finished.
- `round-3/` is the build after the fixes.

Round 2 was an intermediate pass. Its screenshots were replaced by round 3 and are not kept.
Full-page screenshots were also taken and reviewed in each round. They are not committed because of their size (18 MB per round).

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
| Component originality | A− | The site uses: the balance driven by a CSS custom property; the level stamp; the governance path drawn as cartouche-like steps; the ledger strip of entries appended in a visit; a confusion matrix plate; the catalog matrix (■ □ ·) that shows most entries are scaffolds; and the facts column. There are no cards in a grid and no pill badges in the hero. |
| Data honesty | A | Every figure is pulled from `docs/claims.md` with `fromClaim()`, and the build fails if a value is missing or its pattern does not match. Two tamper tests confirm this (see budgets.md). Blind and failing numbers sit beside the good ones. The badges say "verified 0". |
| Cultural care | B+ | The site is Egyptian-inspired, without claiming authenticity: no hieroglyphs, no pyramids, no gold-on-black, and no "ancient secrets". The Method page explains the myth once. **Unverified:** none of the Egyptological sources could be opened from this environment (403, 429 or empty responses), so the credits list them as unverified, and no glyph or motif was drawn from them. |

Every dimension is at B+ or better, so the gate passes after three rounds.

## Automatic fails, checked

- Decorative gradients: none (`grep gradient site/src` finds nothing).
- Centered hero with a pill and two buttons: no. The hero is left-aligned text with the working assessor beside it.
- Three-column icon grid: none. The closest call is the badge key on Rosetta: three short definitions in text beside the register heading, with no icons. It was kept because each item is a definition someone needs.
- Tailwind or shadcn look: no utility framework; the CSS is hand-authored in cascade layers.
- Fake statistics: none (see data honesty).
- Repeated cards: none. Lists are tables, definition lists or registers.
- Egyptian cliché: none.
