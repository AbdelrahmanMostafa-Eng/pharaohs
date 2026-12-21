# Phase 5 report: deploy

## Done

- The owner imported the repository into Vercel as `pharaohs` with Root Directory `site`. The connector cannot create projects (403, see `deploy/identity.txt`).
- Production runs at `https://pharaohs-agents.vercel.app`. The first deploy, from merge commit `1b94fe3`, ran at Vercel's assigned name `pharaohs-seven.vercel.app`, which the owner later replaced.
- Checks on the live site passed: headers, routes, caching, the function and its refusals, parity with the local engine, a browser run and Lighthouse. Details and numbers are in `deploy/production.md`.
- One defect was found live: an API call redirected by the trailing-slash rule. It was fixed test-first.
- Added the rollback runbook `docs/operations/site-rollback.md`.

## Decisions

- **No Vercel services.** The suggested multi-service `vercel.json` sent all traffic to the repository root, which is a Python library and CLI, not a web server. One Astro project with its single same-origin function needs no services and no bindings.
- **Domain.** `pharaohs.vercel.app` belongs to another site. `pharaohs-dev.vercel.app`, `getpharaohs.vercel.app`, `usepharaohs.vercel.app` and `pharaohs-agents.vercel.app` answered `DEPLOYMENT_NOT_FOUND` on 2026-12-18, which suggests they were unclaimed. Only the owner can add one, in Settings → Domains, because the connector cannot see the project. Canonical links, the sitemap and robots.txt follow the production domain on the next deploy.

## Open

- Re-run the live checks after the redirect fix deploys.
- npm audit: 5 moderate advisories, build-time only (Phase 4). GitHub's push message reported 3 moderate Dependabot alerts on `main`; the message was not saved.
