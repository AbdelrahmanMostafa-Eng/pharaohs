## Working in this repository

Use the integrated runtime from the repository root:

```bash
PYTHONPATH=. python3 -m pharaohs assess --text "<task>"
PYTHONPATH=. python3 -m pharaohs search "<intent>" --root .
PYTHONPATH=. python3 -m pharaohs route "<task>" --root .
PYTHONPATH=. python3 -m pharaohs validate .
```

Search is for discovery; route is for selecting the smallest likely skill set while preferring stable, lower-risk entries. Neither command grants permission to perform an external side effect. Generated catalog entries are experimental until their procedures, verification cases, and safety boundaries are reviewed.

Before changing policy behavior, run `pharaohs evaluate evaluation/scenarios.json`. Add a regression scenario when a policy defect or false positive/negative is discovered.

The website lives in `site/` (Astro, Node 22). Its data is generated from the repository: after changing a number, a chamber or `pharaohs/policy/`, run `python tools/site_data.py` and commit the result, then build:

```bash
cd site && npm ci && npm run typecheck && npm run build && node tests/e2e.mjs
```

Never type a statistic into a page: take it from `docs/claims.md` with `fromClaim()`. The build fails when a value disagrees with the claims ledger. Do not add inline scripts or styles (the CSP forbids them), third-party requests or analytics.
