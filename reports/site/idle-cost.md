# Idle and scroll cost, before and after the 1.0.0 speed work

Measured with `reports/site/perf/measure.cjs` against the built site served by `site/tests/serve.py 4391`: Chromium
from Playwright, a 1366×800 window, the CPU slowed four times through the DevTools protocol to stand in for an
ordinary laptop. After the page loads the pointer rests on it; "idle" is the main thread's work over the next 3 s
(Performance.getMetrics `TaskDuration`, `ScriptDuration`, `RecalcStyleDuration`), "scroll" over thirty wheel steps.
Headless Chromium rasterises in software, so the scroll figures overstate what a GPU pays; the idle figures do not
depend on it. The idle window opens 4 s after load, once the first screen's reveals have finished. Single runs on a
shared container: read the idle column for its size, not its last digit.

## Before (commit b1b49a9, built from a separate checkout and served on port 4392 with `BASE=http://127.0.0.1:4392`)

| page | idle task ms | idle script ms | idle style ms | scroll task ms | frame p50 ms | frame p95 ms |
|---|---|---|---|---|---|---|
| / | 1202 | 94 | 185 | 2660 | 33.3 | 66.5 |
| /rosetta/ | 120 | 23 | 0 | 1350 | 16.7 | 33.4 |
| /canon/ | 143 | 29 | 0 | 1659 | 16.7 | 33.4 |
| /install/ | 98 | 21 | 0 | 1467 | 16.7 | 33.4 |

## After (the working tree, served on port 4391), measured right after, under the same conditions

| page | idle task ms | idle script ms | idle style ms | scroll task ms | frame p50 ms | frame p95 ms |
|---|---|---|---|---|---|---|
| / | 4 | 0 | 0 | 2190 | 33.3 | 50.0 |
| /rosetta/ | 0 | 0 | 0 | 1392 | 16.7 | 33.3 |
| /canon/ | 1 | 0 | 0 | 1385 | 16.7 | 33.4 |
| /install/ | 1 | 0 | 0 | 1305 | 16.7 | 33.3 |

Home's frames over 50 ms while scrolling fell from 11 to 0. The scroll totals of the other pages are within the run-to-run
spread; their gain is at rest.

The same check that `site/tests/e2e.mjs` 6c runs, applied to both builds (animation frames requested in 1.5 s at rest,
and endless animations that change anything but transform or opacity):

| page | before | after |
|---|---|---|
| / | 180 frames; a box-shadow loop | 0; none |
| /rosetta/ | 90 frames | 0 |
| /canon/ | 90 frames | 0 |
| /install/ | 90 frames | 0 |

## What changed

See the 1.0.0 entry in `CHANGELOG.md` (Site). `site/tests/e2e.mjs` check 6c keeps it: no animation frames requested at
rest, and no endless animation that repaints.
