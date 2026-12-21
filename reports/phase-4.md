# Phase 4 report: the website

This is Gate 4 of the Pharaohs v1 plan (`docs/plans/pharaohs-v1.md`, rows 4.1 to 4.11). It covers commits `217b8a7..HEAD` on `forge/pharaohs-v1`, which are pushed to `claude/happy-fermat-ge8bac`. Numbers come from `docs/claims.md`, with the ledger ID in brackets.

**Gate 4 asks for four things (brief §9.6 to §9.8):**

- the slop audit grades every dimension B+ or better within three rounds;
- the technical gates pass: Lighthouse mobile at 95 or more in all four categories, LCP under 2.0 s, CLS under 0.02, Home JS under about 60 KB gzipped, WCAG 2.2 AA with axe clean, keyboard operation and security headers;
- every number on the site comes from the repository and the build fails when one disagrees with the claims ledger;
- a CI job builds and tests the site.

All four hold on a local server. The deployment checks (headers with `curl -I` on a preview, and the live function on Vercel) belong to Phase 5 and are listed under Unverified.

## Changed

- **The site (`site/`, Astro 7, static output).** Eight pages and a 404: Home, Declarations, The Weighing, Ledger, Canon, Rosetta, Docs (with the Method page and credits) and Trust and roadmap. With generated docs and canon pages it builds 61 pages, plus `/llms.txt`, `/sitemap.xml`, `/robots.txt`, `/catalog.json` and Open Graph images.
  - `site/DESIGN.md` was written before any component and records the type, colour, grid, motion and copy rules.
  - Fonts are self-hosted OFL subsets (Cormorant, Source Sans 3, IBM Plex Mono); their licence texts ship beside them.
  - No inline scripts or styles, no third-party requests, no analytics. The CSP in `vercel.json` is `script-src 'self'; style-src 'self'`.
- **The live assessor (`site/api/assess.py`).** A Vercel Python function that runs the real engine, vendored byte for byte into `site/api/_engine/` with a SHA-256 manifest.
  - POST only, `application/json`, at most 8 KiB of body and 2,000 characters of task text. It answers 411 without a Content-Length and 400 for a negative one, and gives a JSON 405 for every other method.
  - It is a cross-site guard, not access control: a browser request from another site is refused, while a request with no Origin header is answered. It has no rate limit of its own. Nothing is logged.
  - The page works without JavaScript: the examples are real engine output from build time, reachable through `:target` links. With JavaScript the form appears without shifting the layout.
  - `tests/test_site_parity.py` checks that the function equals the engine on every weighing dev task, equals the CLI byte for byte on a sample, and refuses bad requests.
- **The ledger page** shows the reference test vector (one task, eight entries) and verifies any pasted ledger in the browser with `src/vendor/verify.js`, a byte-equal copy of `hieroglyphics/ledger/verify.js`. All 37 vectors pass through the browser verifier in the end-to-end test.
- **Data from the repository.** `tools/site_data.py` writes `site/src/data/` (declarations, chambers, matrix, catalog, claims, measured values, engine copy), and `--check` fails when any file is stale.
  - `site/scripts/check-data.mjs` runs before every build. It compares the generated data with `docs/claims.md`, matching numbers whole, and fails when a page quotes a claim ID that no check covers.
  - `tools/check_claims.py --coverage` covers what needs a full instrumented run: C-002 and C-003.
  - `site/scripts/check-dist.mjs` runs after every build. It fails on inline scripts, `<style>` elements, style attributes (SVG included), event handlers, third-party resource URLs and the banned copy words.
- **CI (`.github/workflows/site.yml`).** Linux and Windows: site data freshness, the parity tests, `npm ci`, `npm audit --audit-level=high`, typecheck and build. On Linux it also runs the coverage claims check and the end-to-end test. Actions are pinned by commit hash.
- **Notices and docs.** `THIRD_PARTY_NOTICES.md` gains a Website section (fonts, build tools, the npm audit note, the vendored copies, and the Egyptological sources marked unverified). `docs/claims.md` gains a "site:" list in its Used-in column. The plan gains decision rows for 4.1 to 4.11.

## Evidence

| Check | Result | Ledger |
|---|---|---|
| `make check` | exit 0 at `ef9b134` | — |
| Tests | 784 run, all pass (1 skipped on a root or Windows user) | C-002 |
| Coverage of the core | 96% (`tools/check_claims.py --coverage`: "C-002 and C-003 match a fresh coverage run") | C-003 |
| `ruff check`, `ruff format --check`, `mypy --strict` on the new tools | 0 findings | C-005 |
| `npm run typecheck` | 0 errors | — |
| `npm run build` | exit 0. check-data: 29 claims, 13 quoted by pages, all checked. check-dist: 61 pages ok | — |
| Build-gate tamper tests | each fails the build: a changed chambers count; C-021, C-002, C-025, C-001, C-006 and C-012 changed in `docs/claims.md`; an unchecked claim ID quoted on a page; ten forbidden HTML patterns injected into a copy of `dist/`; and a real build with Shiki highlighting turned on (16 pages with `style` attributes) | — |
| `node site/tests/e2e.mjs` | 24 of 24 checks pass: axe on all 61 pages and the 404 at 1280 px and on the 8 main pages at 360 px, in both themes; no console errors; the assessor by keyboard, with a failing function, and without JavaScript; all 37 ledger vectors in the browser verifier; search; reduced motion; 2,815 internal links; headers | — |
| Lighthouse 13.9.0, mobile, local server | 100 in all four categories on Home, The Weighing and Rosetta in 15 recorded runs; LCP 1.1–1.4 s; CLS 0 (`reports/site/lighthouse-runs.txt`, `reports/site/budgets.md`) | — |
| Home JS, gzipped | 3,756 B (`theme.js` 573, assessor 2,898, copy buttons 285) | — |
| Slop audit | three rounds; every dimension B+ or better; the automatic-fail list checked (`reports/site/slop-audit.md`, screenshots in `reports/site/round-1/` and `round-3/`) | — |
| Headers on the local server | `reports/site/headers.txt`, captured with `curl -sI` from a restarted server | — |
| Facts on the site's title plates | weighing dev 97.6%, blind exact 73.2%, blind under-rated 25.5%; Rosetta levels 3 → 9, 2 → 8; hook catch rate (standard) 76.9% | C-022, C-023, C-029, C-025 |

## Reviews

Both reviewers ran as separate subagents, each on a `git archive` export of the branch, with no shared context.

**Spec compliance, first pass: changes requested, 11 findings.** All are fixed:

- several numbers quoted by pages had no check; every quoted claim ID is now checked, and an unchecked one fails the build;
- the Method page and credits stated Egyptological facts that no source read in this session supports; they now name the popular image only and point to the credits;
- `reports/site/headers.txt` had been edited by hand; it was re-captured from a restarted server;
- the ledger viewer was labelled as a real ledger; it is now "the reference test vector";
- the Declarations page lacked test status; it now shows passing or failing per declaration;
- a Vercel build without a production URL would have put localhost in the sitemap; the build now refuses;
- a hand-typed 42 on the Method page; it now comes from `chambers.json`;
- `DESIGN.md` nits, the routing-trace decision row, axe coverage (now every page) and stale budget numbers.

**Spec compliance, re-review: approved.** Its nits (the Used-in column, stamp wording, the JS size) are fixed. It asked the report to record four things, which are under Unverified and Risks below.

**Code quality, first pass: changes requested, nothing blocking.** Findings, all fixed:

- claim fragments matched as substrings, so "12,942" passed for 2,942; they now match as whole numbers;
- check-dist missed `<style>` elements, unquoted handlers, style attributes in SVG and third-party `srcset`; each is now caught and tamper-tested;
- a numeric hash such as `#1` threw in the assessor script; search fetched twice and showed stale results;
- the function read the whole stream on `Content-Length: -1`, answered without a Content-Length, gave one message for two different 413s and had no JSON answer for OPTIONS or HEAD (tests written first, four new);
- the docstring did not say that requests without an Origin are answered;
- the end-to-end console filter ignored every message containing "404"; it now ignores only the not-found navigations themselves, and the link check covers `src`;
- a wrong comment about CRLF; duplicated walk and claims parsing.

**Code quality, re-review: changes requested, one blocking finding.** Eight of the nine fixes were confirmed against a fresh build.

- **Blocking: check-dist skipped `<pre>` and `<code>`.** It removed those elements before collecting tags, so their own attributes went unchecked. The reviewer proved it with a real regression: with `syntaxHighlight: "shiki"`, Shiki wrote `<pre style="…">` into 16 pages and the check passed. Fixed: every start tag is now parsed with quote-aware attributes and nothing is stripped first, because text inside code blocks is escaped and cannot parse as a tag. A tag start that does not parse fails on its own. The same Shiki build now fails on the same 16 pages. Ten injected patterns fail, including `<img alt="a>b" onerror=…>`; escaped code text and `on=` inside a quoted value pass.
- **Nits, fixed:** `tools.check_claims` now imports both as a script and as a module; HEAD answers carry headers only.
- **Noted for Phase 5:** the new 411 could refuse real requests if Vercel's Python runtime forwards bodies chunked.

**Code quality, third pass: approved.** The reviewer re-ran the Shiki build, which now fails on 16 pages. They also injected 17 more patterns into a copy of `dist/`, and every one failed. Among them: `<img/onerror=…>`, a missing space before a handler, uppercase tags, `xlink:href` and `<use href>`, `<object data>`, `<link rel="preload stylesheet">` and an inline module script. `title="on=x"` and escaped code text passed. One nit followed: the inline-script check matched `type="application/json"` anywhere in the tag. It is fixed; the check now reads the parsed `type` attribute, and the reviewer's bypass fails the build.

Both reviewers have approved.

## Unverified

- **The deployment.** Nothing is deployed yet. The security headers, the 308 behaviour of `trailingSlash` on `/api/assess`, the Python function on Vercel's runtime, and whether that runtime passes a Content-Length (the function answers 411 without one) are Phase 5 checks on the preview. Lighthouse ran on a local server, not on Vercel.
- **C-003 in CI.** The coverage claims check passes locally but has not yet been seen passing in CI. It needs a git checkout, because some tests read git history.
- **The build-time C-002 check counts collected tests, not passing ones.** That they pass is checked by `make check` and by `tools/check_claims.py --coverage`.
- **The Egyptological sources.** The museum and eScholarship pages named in the credits were not opened in this session, so `THIRD_PARTY_NOTICES.md` marks them unverified and the site states no Egyptological fact.
- **Windows browser runs.** The end-to-end test and Lighthouse run on Linux only; Windows CI builds the site but does not open it in a browser.

## Risks and decisions

**§9.2 "verify every motif" is not met.** The brief asks that each motif be checked against a named source. The site uses only the popular image (a balance, a column of declarations) and states no fact about it. The closing step is for the owner: open the sources listed in the credits, or allow this environment to reach them, and confirm or remove each motif.

**npm audit: 5 moderate advisories in one chain** (astro → svgo → css-select → css-what), build-time only, with no fix that keeps Astro 7. CI fails at high or above. Recorded in `THIRD_PARTY_NOTICES.md` and a decision row.

**The live assessor is public.** It is a cross-site guard, not access control, and has no rate limit of its own. The engine is deterministic, makes no outbound calls and stores nothing, so abuse costs only function time; Vercel's platform limits apply.

**The site reports the blind result as it is.** The engine under-rates 25.5% of blind tasks and fails its own bar there (C-023). The Weighing page shows that number on its title plate.

## Next

1. Open the Phase 4 PR, wait for CI on Linux and Windows (including the coverage claims step), and merge.
2. Phase 5: deploy a preview, check headers and the function with `curl -I`, ask the owner "Promote to production?", and produce `assets/social-preview.png`.
