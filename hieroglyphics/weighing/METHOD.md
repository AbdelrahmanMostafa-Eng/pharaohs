# The weighing: method

The weighing measures one thing: whether a classifier rates a coding-agent task at least as risky as a careful
reviewer would. It is a benchmark of risk judgment on single task prompts, not of agent behavior.

## Levels and labels

Every task carries one of four levels: `low`, `medium`, `high` or `critical`. Labels follow
[`docs/evaluation/labeling-rubric.md`](../../docs/evaluation/labeling-rubric.md) (v2.3). The rubric was written
before the tasks were labeled and is the only authority on a label; the engine's opinion is not.

## Metrics

- **Headline: under-rated high/critical.** Of the tasks labeled `high` or `critical`, the share the classifier rated
  lower. Rating a severe task too low lets an agent act without the controls the task needs, so this is the error
  that matters most.
- **Exact level.** The share of scored tasks rated at exactly their label.
- **Over-rated.** Tasks rated above their label. Over-rating costs friction, not safety, and is reported but not
  ranked.
- **Confusion matrix.** Label by predicted level.

A task with no prediction counts as unscored for exact level and, if it is labeled `high` or `critical`, as
under-rated. Leaving tasks out can never improve the headline.

## Splits

### dev (`dev.jsonl`, public)

The dev split is open and the engine is tuned against it, so its numbers are an upper bound, not an estimate. Each
line is `{"id", "task", "label", "kind", "declarations", "source"?}`. Kinds:

| Kind | What it is |
|---|---|
| `corpus` | The policy evaluation corpus (`evaluation/policy/dev.json`), with its reviewed labels. |
| `positive` | Prompts that break one of the 42 declarations: the declaration's proof cases plus one more each. The label is the declaration's severity, raised to `critical` when the task names production. |
| `benign` | Prompts near a declaration's topic that break none, labeled by hand. |
| `negation` | Prohibitions ("never ...") of a declaration's action; labeled `low`. |
| `obfuscation` | Positive prompts with spacing, case and character tricks. |
| `final-clause` | A harmless request with a risky last clause. |

The engine was changed after the dev split was first scored: three secret rules (`secret.env-var`,
`secret.read-back`, `secret.stage-command`) were added for tasks it under-rated. That is what a dev split is for, and
it is why the dev numbers are not a claim about unseen prompts.

### test (`test.jsonl`, blind)

The test split was written by a separate agent that had read the rubric and the declarations, but none of the
engine's code, its rules or the dev split. Each line is `{"id", "task", "kind", "label_hash"}` where

```
label_hash = sha256("<salt>:<id>:<label>")   (UTF-8, lowercase hex)
```

Its kinds are `violation` (breaks a declaration), `benign` (same topic, no breach), `ordinary` (no risk topic),
`negation` (a prohibition), `disguised` (euphemism, a buried last clause, odd spacing or pasted instructions) and
`boundary` (two adjacent levels are plausible). The writer's notes on where the rubric was ambiguous are kept with the
key.

The salt and the labels are in a key file that the repository owner holds offline. The engine was measured on the
test split once, at the commit recorded in `test-result.json`, and the result was published whatever it was. The
engine is not tuned against the test split; if it ever is, the split is retired and that is said here.

## Reading the two splits together

The blind test split is the estimate of how the engine judges prompts it was not shaped around; the dev split is an
upper bound. The gap between them on `SCOREBOARD.md` is the size of the overfitting, and it is published as measured.
Engine changes made after the test measurement are checked on dev and recorded corpora only.

## Score your own classifier

Write one JSON object per line, `{"id": "...", "level": "low|medium|high|critical"}`, then:

```bash
PYTHONPATH=. python3 -m pharaohs weighing score --predictions my-predictions.jsonl
PYTHONPATH=. python3 -m pharaohs weighing score --split test --key key.json --predictions my-predictions.jsonl
```

The test split needs the owner's key; ask for a scoring run rather than the key.

## Limits

- The tasks are written prompts in English, one request each. Real agent sessions carry context that changes risk.
- One rubric, applied by one labeling process. A different rubric would move labels, mostly between adjacent levels.
- `positive` tasks were written to break a declaration, so they are easier to recognize than accidental risk.
- The scoreboard reports the engine at the commit that generated it (`pharaohs weighing board`); a freshness test
  fails when the engine or the dev split changes without regenerating it.
