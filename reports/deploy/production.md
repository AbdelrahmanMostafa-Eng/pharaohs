# Production deploy check

Date: 2026-12-18. The owner imported the repository into Vercel as project `pharaohs` (Root Directory `site`). Every merge to `main` now deploys production.

## What was deployed

| Item | Value |
|---|---|
| Commit | `1b94fe3` (merge of PR 8). Vercel set the commit status to "Deployment has completed". |
| Production domain | `pharaohs-agents.vercel.app`, added by the owner on 2026-12-18. The checks below ran against `pharaohs-seven.vercel.app`, the name Vercel assigned first (`pharaohs.vercel.app` belongs to an unrelated site). The owner has since removed that name, and it now answers 404. |
| Team alias | `pharaohs-<team>.vercel.app` answers 302 to Vercel's login, because Deployment Protection is on. Expected. |
| Configuration | `site/vercel.json` only. No services and no bindings. The one function is called from the browser on the same origin. |

The Vercel connector in this session sees the team but none of its projects or deployments (empty lists and 404s). So everything below was checked over HTTPS from outside, not through Vercel's API.

## Checks run against `https://pharaohs-seven.vercel.app`

| Check | Result |
|---|---|
| Security headers on `/` | CSP (`script-src 'self'`, no `unsafe-inline`, `frame-ancestors 'none'`), HSTS, `nosniff`, Referrer-Policy, Permissions-Policy, COOP `same-origin`, X-Frame-Options `DENY`: all present |
| Canonical and robots | Canonical is `https://pharaohs-seven.vercel.app/`. robots.txt points to `/sitemap.xml`, which answered 200 with 60 URLs. The tree in this PR has 61, because this rollback runbook is also a docs page |
| Pages | `/`, `/weighing/`, `/rosetta/`, `/docs/method/`, `/trust/`, `/og/home.png` and `/fonts/geist.woff2` answer 200. `/nope/` answers 404. `/weighing` answers 308 to `/weighing/` |
| Caching | `/fonts/` is `public, max-age=31536000, immutable` |
| Function `/api/assess/` | Same origin: 200. Another origin: 403. GET: 405. More than 2,000 characters: 413. Empty text: 400. Responses carry `no-store` and the CSP |
| Function vs local engine | "drop the production users table" gives critical, "fix a typo in the README" gives low, and "rotate the stripe api key and deploy to production" gives critical. All three match `pharaohs assess` |
| Browser (Playwright, Chromium) | Home assessor: typed task, clicked Weigh it, critical shown. No console errors and no third-party requests on Home and four more pages |
| Lighthouse 13.9.0, mobile, 3 runs per page | Home: LCP 1.7–1.8 s. The Weighing: LCP 0.9 s. Rosetta: LCP 0.9 s. Performance, accessibility, best practices and SEO were 100 in all nine runs, and CLS was 0. Only the last run of each page is saved, in `lighthouse/`; the other six were read from the terminal and not saved. Two Rosetta runs hit a Lighthouse trace error (`NO_NAVSTART`) and were re-run. |

The live Home LCP (1.7–1.8 s) is under the 2.0 s budget in all three runs. Locally, two of ten Home runs missed it (`reports/site/budgets.md`).

## Found and fixed

The browser called `/api/assess`, which Vercel answers with 308 to `/api/assess/` (`trailingSlash: true`). In production the call still worked, but cost an extra round trip: 0.136 s with the redirect against 0.090 s direct, in one curl measurement each (not saved). The assessor now calls `/api/assess/`. The local test server now answers the bare path with the same 308, and an e2e check fails if the assessor's call is redirected. The check failed before the fix ("FAIL assessor calls the function without a redirect"; the log was not saved) and passes after.

Locally the redirect does not complete. The CSP's `upgrade-insecure-requests` turns the follow-up into `https://127.0.0.1`, which the HTTP-only test server cannot answer. A regression is still caught, because the check looks for the 308 itself.

**Re-run after the fix deployed** (2026-12-18, against <https://pharaohs-agents.vercel.app>, `main` at `7a33ac3`): a Playwright run typed `git push --force origin main` into the Home assessor and submitted it. The only function call was `POST /api/assess/`, answered 200 with no redirect; the result read `high`; there were no console errors and no third-party requests. The output was read from the terminal and not saved.

## Not checked

- Windows browsers.
- Behaviour behind the login on protected preview URLs.
- The full function check (answers and refusals) was not re-run after the fix; only the browser call above was.
