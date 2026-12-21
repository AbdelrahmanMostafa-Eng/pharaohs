# Site version 3.1: fixes, a new footer and sturdier features

Date: 2026-12-18. Branch `claude/happy-fermat-ge8bac`. Code commits:
- `40e1a6f`: quick search fixes from the independent review.
- `e5b0e27`: layout, tap targets, iOS zoom and older-browser fallbacks.
- `617f42e`: the footer.
- `5cda6d8`: small labels at 11 px or more.
- `3d1251a`: the assessor function accepts any 2,000-character task.
- `2764f2d`: live features that hold up when the network or the function fails.
- `18fc5bf`: header and dialog blur, printing, closed sign outlines, no glows.
- `7ecdb89`: carving to the end, menus, the theme button and button states.
- `71206c1`: fixes from the independent review.

Version 3 was merged (PR 12, merge commit `4ece553`) before the independent review's fixes were in, so production runs version 3 with the bugs below.

## How the bugs were found

- **The independent review of version 3** reported five quick search and header bugs.
- **A scripted audit** loaded 62 pages in seven setups: 320, 390, 768, 1024 and 1440 px in light; 390 and 1280 px in dark; reduced motion; and touch below 800 px. On each page it looked for:
  - horizontal overflow;
  - elements outside the screen or clipped by a parent;
  - tap targets under 24 px;
  - text under 11 px;
  - text fields that make iOS zoom in;
  - broken images;
  - console errors.
- **A compatibility pass** read the CSS and scripts for features older Safari and Firefox lack.

## What was wrong, and the fix

| Where | Bug | Fix | Test |
|---|---|---|---|
| Quick search | Enter straight after typing opened a result for the previous text | Enter waits for the current results | e2e "quick search Enter right after typing" |
| Quick search | The highlighted option had no `aria-selected` | Options carry `aria-selected` | e2e "marks the active option selected" |
| Quick search, phones | No way to close it without an Esc key | A Close button replaces the Esc hint | e2e "closes from a button on a phone" |
| Quick search, reduced motion | A result on the current page did not scroll to it or move focus to it | Navigates after the dialog closes, then focuses the target | e2e "stays on a same-page result" |
| Header, reduced motion | The mark turned and shone on hover | Off under reduced motion | e2e "the header mark does not turn or shine" |
| Docs pages, phones | Cut off at the right: the article's `1fr` track grew to its widest line, 424 to 695 px on a 320 px screen, and the register clipped it | `minmax(0, 1fr)`, `min-width: 0`, long lines wrap | e2e "content fits a 320px screen" |
| The Weighing, phones | The signals, routing and confusion tables ran past the screen | Each scrolls in its own labelled region | same |
| Home, phones | The example chips ran past the screen | They shrink, and long tasks end in an ellipsis | same |
| Canon skill pages | A long skill id in the title spilled out of its box | Headings break long words | same |
| Docs pages, 320 px | The papyrus sign and the group label did not fit on one line | The label wraps under the sign | same |
| Footer | The gold name spilled past its box on phones and on screens wider than about 1,600 px | Sized with container units to the footer's width | same; also measured at 320 to 2,560 px by a scratch script |
| Touch | Small targets: footer links, the docs menu (`.doc-all`), claim links (24×10 px) and summaries (22 px) | Larger padding, and an invisible tap area on claims | re-check below |
| Small text | Frieze captions 9.9 px, the version badge, level badges, the live badge, sprint ledger tags, claim ids 8 px, code inside table headings 9.9 px | At least 11 px (0.7 rem) | re-check below |
| iOS | Text fields at 12.8 to 15.2 px make Safari zoom in on focus | At least 16 px on coarse pointers | re-check below |
| Older Safari and Firefox | Rolling labels used `content: attr(data-t) / ""`, which Safari before 17.4 and Firefox before 128 drop, so the label vanished on hover | The second label is markup | by reading; those browsers were not run |
| Older browsers | No fallback for `dvh`, `color-mix()` or `:has()` | `vh` and solid colours first; the phone menu also sets a class on the page (the `:has()` fallback first failed: see the review rows below) | by reading; those browsers were not run |
| Social card | A glow behind the mark, which the brief bans | Removed; `assets/social-preview.png` regenerated | `tools/social_preview.py --check` |
| Footer links | "Back to top" pointed at `#top`, which no element had | `<body id="top">` | e2e link check |
| Header, Chrome and Firefox | No blur at all: the minifier kept only `-webkit-backdrop-filter`, and the header's `view-transition-name` made it a backdrop root | `backdrop-filter` alone, prefixed copy for old Safari in its own rule, the name moved onto the bar | e2e "the header bar blurs what passes beneath it" |
| Search dialog | The backdrop and the dialog did not blur, for the same minifier reason | Same | e2e "the search dialog and its backdrop blur the page" |
| Printing | Blocks below the first screen printed blank: they wait, hidden, to be revealed on scroll | Print shows them, and drops the header, footer and decoration | e2e "a printed page shows every block…" |
| Signs | A dashed outline leaves a notch where each contour starts and ends | The dash ends as `none` once the line is drawn | frames filmed by a scratch script |
| Theme | A theme chosen on the site left the phone's browser bar in the system colour | `theme.js` updates `theme-color` | by reading; the phone's browser bar was not seen |
| Home | Two soft white halos behind panels, a banned glowing blob | Removed | by reading |
| Theme button | On a dark system with no theme chosen, it showed the light state, and the icon sat off centre | Redrawn as a sun disk that eclipses into a crescent; it follows the system theme too | screenshots in both themes and the system dark theme |
| Assessor | A function that hung kept the button busy for ever | Gives up after 12 seconds (the function's limit is 10) | by reading |
| Assessor | A dropped connection or a function starting up (502 to 504) failed at once | One more try after 0.7 s | e2e "assessor retries once when the function is starting up" |
| Assessor | The note showed raw errors ("Failed to fetch", a script error) and offered no way to retry | Says why in words, has a Try again button, and is read out | e2e "a fault says why and Try again weighs again" |
| Assessor | An answer missing fields broke half-way through drawing | The answer is checked before it is drawn | e2e "an answer with missing fields is not drawn" |
| Assessor | An example chosen while an answer was on its way was replaced by it | Choosing an example cancels the request | e2e "an example chosen while waiting is not replaced by the late answer" |
| Assessor | Ctrl+Enter added a new line; the count read 0 when the browser restored the text | Ctrl+Enter or Cmd+Enter weighs; the count is set on load | e2e "Ctrl+Enter weighs from the box"; the count by reading |
| Function | A 2,000-character task of accented letters was refused when the client escaped non-ASCII: 6 bytes a letter is more than the 8 KiB body limit | The limit is 32 KiB, which holds any 2,000 characters however they are escaped | unit test `test_any_task_within_the_limit_fits_the_body_however_it_is_escaped` |
| Quick search | When the catalog failed to download, the whole search failed, though the site's own index had loaded | The index still answers, and the status says the catalog is missing | e2e "quick search without the catalog still lists results" |
| Both searches | No time limit, and an error page was parsed as JSON | 10 s limit; a non-2xx answer is refused | by reading |
| Copy | Where the clipboard was refused, it said "Select and copy" but selected nothing, and quick clicks raced the reset | Selects the command, names the keys and reads the result out; one timer per button | e2e "a refused clipboard selects the command" |
| Ledger verifier | Two quick submits ran two checks; a page without Web Crypto failed with a raw error; a verifier fault was reported as a bad anchor whenever an anchor was given | One check at a time; a plain message; the two codes kept apart | the e2e check on all 37 ledger vectors still agrees; the rest by reading |
| Older browsers, from the review | The `:has()` fallbacks never applied: a browser without `:has()` drops a whole selector list that holds one, and the minifier merges rules with the same body into such lists. The phone menu stayed trapped in the header bar and the page kept scrolling; the live assessor result never appeared (in production since Phase 4, commit `448edd5`) | Each `:has()` rule in `@supports selector(:has(a))`, apart from its fallback | e2e "no selector list puts a :has() selector beside its fallback" |
| Safari 15.4 to 17, from the review | Solid header and dialog although it can blur: the minifier rewrote `@supports not (a or -webkit-a)` as `not (a)` | Solid by default, glass inside `@supports` rules | e2e "no @supports not (backdrop-filter …) in the built CSS" |
| Printing, dark theme, from the review | Pale grey text on white paper; filled parts would print light text on nothing | Paper uses the light tokens, keeps the fills, and runs no transitions | e2e "a page printed from the dark theme has readable text throughout" |
| Try again, from the review | Focus fell to the page when the button hid itself | Focus moves to the task box first | e2e "Try again keeps keyboard focus in the form" |
| Magnetic buttons, from the review | The new press transition made them trail the pointer on a 600 ms spring | The close-follow rule is restated after it | by reading |
| Verifier, from the review | Without Web Crypto an empty ledger was reported broken, and "Tampered" blamed the ledger for the browser | Hashing is tried first; a browser limit reads "Could not check the ledger" | by reading |
| Small items, from the review | The Copy status region was created already filled, which screen readers may skip; the theme label did not follow a system change; the disclosure caret ignored reduced motion; a busy Verify showed no sign; a failed search prefetch was an unhandled rejection; the assessor refused to try when the browser said it was offline | Each fixed | by reading |
| e2e teardown | Unread fetch bodies crashed Node after all checks had passed, so the suite could exit 1 | Bodies are read | the suite exits 0 |

**Re-check.** After the fixes, a scratch script loaded all 62 pages at 390 px with touch emulation:
- No visible text was under 11 px, and no text field was under 16 px.
- The only targets under 24 px were text links: links inside a sentence, and links alone on a line with no other target near them. WCAG 2.5.8 allows both, and axe's target-size rule passes on every page.
- The tap area added to claim links is a pseudo-element, which the script cannot measure. It was checked by reading the CSS.

The ten new e2e checks for the blur, printing and the failure paths were run against a build of `5cda6d8`, the commit before these fixes: all ten failed. The four checks added after the independent review (focus after Try again, dark-theme printing, and the two built-CSS traps) failed against the build before their fixes. The escaped-task unit test failed before the limit was raised.

The 320 px check failed before each of its fixes:
- on 22 docs pages, Home and The Weighing, before the layout fixes;
- on the footer name, the docs sign and one Canon title, once it also counted text spilling out of its box.

## The independent review

A reviewer subagent that had not written the change read the whole diff since version 3. It reported nine findings. The first eight are fixed, and the rows marked "from the review" above give each with its test. Of the ninth group:
- Commit `2764f2d` says the assessor "gives up after 12 seconds". Each try stops waiting after 12 seconds, and a 504 earns one more try, so the longest wait is about 25 seconds. The commit is published and stays as it is; the changelog and this report give the correct figure.
- Claim C-002 now names the commit it was measured at.
- The theme label, the busy Verify button, the offline refusal and the prefetch rejection are fixed (the "Small items" row).

The reviewer also noted gaps that remain: no e2e check waits out the 12-second time-out or tries a double submit, and the blur checks read computed styles, which shows the property is set, not that the blur draws. The first two checks were added after the merge (see below).

## Upgrades asked for during the work

- **Glass header.** A thinner tint over a stronger blur that keeps the colour of what passes beneath, a lit top edge, and a gold glint along its foot once it tightens on scroll. The search dialog is frosted glass over a blurred, dimmed page.
- **Carving to the end.** The footer's chamber list and frieze, the menus and the Home statement now carve their signs too. Signs that arrive together are carved in reading order: on a wide screen the frieze carves left to right, and on a phone each seal carves as it is swiped in.
- **Theme button.** A sun disk with a dotted ring of rays. Choosing the dark theme slides a shadow across it, leaving a crescent, and a small star appears; the rays draw in. It follows the system theme until a theme is chosen.
- **Buttons.** Every button gives a little under the finger and springs back. Copy turns to ink with a drawn tick, and Weigh it shows a turning ring while the engine works. Under reduced motion there is no spring and the ring turns slowly.
- **Sturdier features.** At the owner's request, the live features were made to hold up when the network or the function fails; the rows above from the assessor down list each case.
- **Menus.** The Chambers arrow dips on hover and turns over without a bounce, and the menu carves its signs in gold each time it opens. Disclosures have a drawn caret and unfold smoothly where the browser supports it.

## The footer

At the owner's request, the footer was made more premium and the symbols beside the name were removed. It is now a dark stone slab in both themes. It has:
- rounded top corners and a gold edge along the top;
- the name and version, with a one-line description;
- three link columns (Chambers with their signs, Read, Project) under gold lozenge headings;
- a frieze of the thirteen signs on seals between two gold rules, which becomes a scrolling strip on narrower screens, with the next seal showing at the edge;
- a licence bar with a Back to top pill;
- the name cast in gold, fading into the stone.

Screenshots at 1440 px in light and dark and at 390 px were checked by eye.

## Evidence

All on the build of commit `71206c1`:
- `npm run typecheck`: 0 errors, 0 hints.
- `npm run build`: contrast passed on 44 pairs, including the dark tokens the footer uses. check-dist passed on 63 pages: no inline scripts, styles or handlers; no third-party resources; no banned words.
- `node tests/e2e.mjs`: 48 checks passed, exit 0. The checks:
  - axe in both themes on every page at 1280 px and the main pages at 360 px;
  - the assessor from the keyboard, its failure note, and the six failure-path checks;
  - the 37 ledger vectors through the browser verifier;
  - quick search, including without the catalog, and the clipboard fallback;
  - the 320 px fit check on 62 pages;
  - reduced motion;
  - the header and dialog blur, printing in both themes, and the two built-CSS traps;
  - links and anchors;
  - headers.
- `make check`: exit 0. 785 tests ran, OK (1 skipped). Policy evaluation passed 486/486.
- Lighthouse 13.9.0, mobile, all four categories, two runs each, with gzip (`reports/site/lighthouse-v3.1.txt`). Home, Canon, Declarations, The Weighing and Docs: Method scored 100 in performance, accessibility, best practices and SEO in every run. LCP was 0.9 to 1.1 s and CLS was 0.
- Bytes (`reports/site/budgets.md`): the shared stylesheet is 80,235 B (16,717 B with `gzip -9`), against 69,482 B (14,656 B) for version 3 as merged. Home loads 10,874 B of JavaScript gzipped.
- The theme button was screenshotted in light, dark, the system dark theme, on hover and mid-switch; its icon is centred in the button to 0 px, and its label and state were read in each. The Copied and busy states were screenshotted too.

## After the merge

Pull request 13 deployed to https://pharaohs-agents.vercel.app, which served the same stylesheet hash as the build. Checked there:
- The CSP and HSTS headers are present.
- Six pages ran with no console errors.
- The header blur draws.
- The live assessor answered.
- Quick search returned results.
- The new theme button is served.

One check failed: at 320 px the page scrolled sideways. Home scrolled to 357 px; The Weighing, Docs: Method and Canon scrolled to 360 px.
- **Cause:** the header row needs about 335 px of bar. On screens under about 382 px its buttons stuck out past the bar's rounded end; at 375 px by about 1 px and at 360 px by 16 px, still on the screen. Under 360 px they pushed the page sideways. From 26rem up the version tag pushed the row out of the bar again, at 420 to 450 px. (The independent review measured these with the fix undone; an earlier draft of this report said the page scrolled sideways up to 382 px, which was wrong.)
- **Why the tests missed it:** the 320 px fit check read only text in the main content and the footer.
- **Fix:**
  - Under 25rem the menu button shows only its lines. The word "Menu" stays for screen readers.
  - The mark is 2.5rem there, and the gaps are tighter.
  - The version tag now hides under 30rem instead of 26rem.

New checks. Each failed before its fix:
- The 320 px fit check now also reads the header's items and the page's scroll width. It failed on all 63 pages before the fix.
- The header row must fit its bar at 46 widths from 320 px to 1,100 px: 10 px steps to 520 px, then 30 px steps, plus the breakpoint edges 400/401, 480/481 and 1024/1025. It runs with reduced motion, so the intro and the bar's width transition cannot hide an overflow, and it checks that each window size took. It failed at 420 to 450 px with the first half of the fix alone.
- Two assessor checks:
  - A second submit while the first is waiting sends no second request.
  - A function that never answers is given up on after 12 seconds and the form is free again. This runs on a fake clock that is paused once the page loads, so only the test moves time and a slow runner cannot make it flake.
  - Both failed on a build with the in-flight guard removed and the time-out raised to 60 seconds.

On the fix:
- `npm run typecheck`: 0 errors.
- The build passed contrast on 44 pairs and check-dist on 63 pages.
- `node tests/e2e.mjs`: 51 checks passed, exit 0.
- Screenshots at 320, 375 and 401 px showed the header, closed and open, inside its bar.

### The review after the merge

A usage limit stopped the independent review before PR 14 merged; it finished on the merged code. Nothing was blocking. It found:
- A wrong claim in the Cause above (fixed): the page scrolled sideways only under 360 px; between 360 and 382 px the buttons stuck out of the bar but stayed on the screen.
- The width sweep ran with motion on, so the intro and the bar's width transition could hide an overflow of 1 to 3 px, and it never landed on the breakpoint edges. Both are fixed; the sweep still fails on a build with the narrow-screen rules removed.
- The fake clock kept running between steps, which left a slow runner about 0.8 s of margin. It is now paused once the page loads; the check still fails on a build with the time-out raised to 60 seconds.
- A nit, left as it is: the hidden menu word repeats the visually hidden rule, as the search button's label already does, because a media query cannot add a class.

## Unverified

- Browsers other than Chromium. Firefox, Safari and Windows browsers were not run. The fallbacks are checked by reading the code and, for the two minifier traps, by reading the built CSS.
- The blur checks read computed styles. That shows the property is set, not that the blur draws; screenshots showed it does draw in Chromium.
- Sticky hover on touch screens (a hover style left on after a tap) was not looked at.
- Lighthouse was not rerun after the header fix below.
- The header fix on the deployed site, until it is checked after its own merge.
- The Egyptology, as in version 3.
