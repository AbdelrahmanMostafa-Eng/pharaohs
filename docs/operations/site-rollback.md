# Rolling back the website

The site deploys from `main` through Vercel's Git integration (project `pharaohs`, Root Directory `site`). Every merge to `main` makes a new production deployment.

## Fast path: put back the previous deployment

1. Open the project in Vercel and go to **Deployments**.
2. Find the last deployment that worked. Its commit is on `main`.
3. Open its menu and choose **Instant Rollback** (or **Promote to Production**).

No rebuild is needed: the old build output is served again within seconds.

**After an Instant Rollback, Vercel stops assigning the production domain to new deployments.** Later merges to `main` still build, but they do not go live until you undo the rollback. To do that, promote a newer deployment to production in the dashboard (its menu → **Promote to Production**), or run `vercel promote <deployment-url>`. Do this once the fix is merged, or the fix will never reach users.

## Durable path: revert on `main`

1. Revert the merge commit in a pull request: `git revert -m 1 <merge-sha>`.
2. Let CI pass, then merge. Vercel builds the reverted tree.
3. If you used Instant Rollback first, promote this new deployment to production, as described above. Otherwise it is not served.

Use this path when the fault is in the code, so the next deploy does not bring it back.

## After either path

Re-run the checks in `reports/deploy/production.md` against the production domain: headers, the `/api/assess/` smoke test and one Lighthouse run. Record what you did in the pull request or the incident notes.
