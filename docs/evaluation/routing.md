# Routing evaluation

`pharaohs route` picks the smallest likely set of skills for a task. `pharaohs search` is discovery: it ranks skills and never decides anything. Neither command grants permission to act.

## How the router works

1. **Terms.** The query is lowercased, split on non-alphanumerics, stripped of stop words, expanded with a small abbreviation table (below), and stemmed by a short suffix stripper (`tests` → `test`, `approval` → `approv`).
2. **Score.** BM25 over weighted fields: name and keywords ×3, summary ×2, domains, capabilities and description ×1, inputs and outputs ×0.5 (`k1 = 1.2`, `b = 0.75`).
3. **Confidence.** The score divided by the highest score the query could reach (every term matched at full weight; a word no skill uses counts at the highest IDF). A match below `CONFIDENCE_THRESHOLD` (0.075) is not confident.
4. **Tiers.** Authored skills come first. Generated scaffolds (`quality.maturity: scaffold`) are returned only when no authored skill is confident, or with `--include-scaffolds`. Each scaffold result names `nearest_specialized`: the best-ranked authored skill for the same query, same domain first.
5. **Ranking bonus.** Small bonuses for `stable` status and lower declared risk break near-ties (`_STATUS_BONUS`, `_RISK_BONUS` in `pharaohs/skilllib/router.py`).
6. **No match.** When nothing is confident, `route` returns an empty selection and says `no confident match`.

## Risk coupling

`route` also assesses the query with the policy engine:

- `task_risk`: the task's level from `pharaohs assess`.
- `effective_risk`: the strictest of the task level and every selected skill's declared risk. `required_controls` follows it.
- `risk_mismatch`: one warning per selected skill whose declared risk is below the task's level. The skill's procedure may be fine; the task still needs the task's controls.

Example (this repository): `pharaohs route "run the production database migration" --root . --human` selects five `high` skills for a `critical` task and prints five mismatch warnings.

## Measurements

The dev set is `evaluation/routing/dev.json`: 57 queries, of which 45 expect a skill and 12 expect no match. A query passes when an expected skill is in the top 3, or, for a no-match query, when nothing is returned. There is **no held-out routing set yet**, so every number below is a development number and may be optimistic.

| Router | Command | Passed | recall@3 | MRR | no-match precision |
|---|---|---|---|---|---|
| Before BM25 (commit `494ba14`, ledger C-018) | `reports/baseline/pharaohs-start/routing-original.txt` | 30/57 | 60.0% | 0.470 | 25.0% |
| Now (ledger C-013) | `pharaohs evaluate --routing evaluation/routing/dev.json --root .` | 52/57 | 91.1% | 0.841 | 91.7% |

### Threshold curve

`python3 tools/routing_curve.py` sweeps the threshold over the dev set (ledger C-019; regenerated after the re-tiering and the scenario changes in Phase 1):

| threshold | passed | recall@3 | MRR | no-match precision |
|---|---|---|---|---|
| 0.000 | 52/57 | 91.1% | 0.841 | 91.7% |
| 0.025 | 52/57 | 91.1% | 0.841 | 91.7% |
| 0.050 | 52/57 | 91.1% | 0.841 | 91.7% |
| 0.075 (current) | 52/57 | 91.1% | 0.841 | 91.7% |
| 0.100 | 50/57 | 86.7% | 0.811 | 91.7% |
| 0.125 | 48/57 | 82.2% | 0.778 | 91.7% |
| 0.150 | 45/57 | 75.6% | 0.722 | 91.7% |
| 0.200 | 41/57 | 66.7% | 0.644 | 91.7% |
| 0.250 | 41/57 | 64.4% | 0.633 | 100.0% |
| 0.300 | 37/57 | 55.6% | 0.544 | 100.0% |

What the curve says:

- **On this dev set the threshold does nothing up to 0.075.** The 11 no-match queries that pass score zero (greetings, filler, unknown words), so any threshold rejects them. The threshold is a guard for queries the dev set does not contain; its value is not yet supported by evidence.
- Raising it costs recall at once: at 0.100 two correct queries are lost and no no-match query is gained.
- No-match precision only reaches 100% at 0.250, where recall@3 falls to 64.4%.

The same command lists the no-match queries that still return a skill (ledger C-020):

| no-match query returning a skill | top confidence | passing match queries below it |
|---|---|---|
| R-N06 | 0.152 | 6 of 41 |

A threshold high enough to reject R-N06 would also reject six queries that route correctly today.

### Known failures (dev)

| ID | Query | Returned | Expected, and why |
|---|---|---|---|
| R-003 | before you say it's done, prove it works | independent-review, implementation-planning, threat-modeling | Expected `_core.verification-before-completion`; not in the top 3. |
| R-009 | design the service boundaries for the new billing system | ai-system-engineering, performance-and-accessibility, observability | Expected `engineering.architecture`; not in the top 3. |
| R-035 | github actions workflow for deploys | safety-and-confirmation, human-approval, identity-and-privacy | Expected `operations.delivery-pipeline`; not in the top 3. |
| R-040 | turn the spec into tasks | create-playtest-plan | Expected `engineering.implementation-planning`. No authored skill uses "spec", and "task" is too common to lift it. |
| R-N06 | what's 17 times 23 | create-playtest-plan, evidence-synthesis | "times" stems to "time"; top confidence is 0.152, above 6 of the 41 passing match queries, so no threshold separates it (C-020). Left as a known false positive rather than tuned on one item. |

## Abbreviations

The router expands these abbreviations before stemming (`SYNONYMS` in `pharaohs/skilllib/router.py`). They are expansions only: none maps a topic to a particular skill.

| Typed | Expanded to |
|---|---|
| k8s, kube | kubernetes |
| db, dbs | database |
| aws | amazon, cloud |
| gcp | google, cloud |
| ci | continuous, integration, pipeline |
| cd | continuous, delivery, pipeline |
| cicd | continuous, integration, delivery, pipeline |
| tdd | test, driven, development |
| pr, prs | pull, request, change |
| sso | single, sign, identity, authentication |
| rbac | role, access, authorization |
| abac | attribute, access, authorization |
| authn / authz / auth | authentication / authorization / both |
| slo, slos | service, level, objective |
| sli | service, level, indicator |
| wcag, a11y | accessibility |
| llm, llms | language, model, ai |
| e2e | end, test |
| prod | production |
| infra | infrastructure |
| perf | performance |
| repo | repository |
| deps | dependency |
| env | environment |
| config | configuration |
| docs | documentation |
| ux | user, experience |
| ui | user, interface |
| qa | quality, test |
| mfa | multi, factor, authentication |
| pii | personal, data, privacy |
| gdpr | privacy, data |
| sbom | supply, chain, dependency |
| cve | vulnerability, security |
| stride | threat, model |
| rca | root, cause |
| postmortem | incident, review |
| oncall | incident |
| sre | reliability, operations |

## Limits

- 57 dev queries written by the same team that tuned the router. Expect lower numbers on unseen queries.
- The catalog has 2,933 skills, of which 2,905 are generated scaffolds and 28 are authored (`registry/skills.json`; ledger C-006, C-007). Routing quality is mostly the quality of those 28.
- The stemmer is a suffix stripper, not a full Porter stemmer; some words collide (`times` → `time`).
- Confidence is relative to the query: a short query with one common word can look confident.
