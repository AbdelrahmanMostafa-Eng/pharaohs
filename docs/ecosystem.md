# Pharaohs ecosystem

Pharaohs keeps `skills/**/SKILL.md` as the canonical product and adds deterministic control-plane intelligence around it. The runtime is intentionally dependency-free and scales through generated indexes rather than a service database.

## Quality

`pharaohs quality .` scores seven dimensions out of 100: specialization (20), scenario evidence (20), verification specificity (15), risk honesty (15), procedure depth (15), valid references (5) and a size bound (10). A section that appears in three or more skills with only the skill's name changed counts as templated and earns no specialization, procedure or verification points. Scores are explainable and never promote a skill automatically. `pharaohs quality . --gate` fails when a `stable` skill scores under 80 or lacks passing positive and negative routing scenarios in `evaluation/skills/`; `--summary` prints the score distribution.

## Discovery intelligence

`duplicates` uses an inverted index to find exact, near, and high-overlap candidates without quadratic comparisons. It recommends merge, keep separate, or link as related; it never deletes content. `relationships` validates `related_skills` and `requires` references. `coverage` reports counts by domain, lifecycle, and risk, which are measurable indicators rather than subjective percentages.

## Packs and exports

Curated packs live in `packs/packs.json` and are validated against the canonical registry. `pharaohs export --agent <name> --root . --output <directory>` creates a reproducible export containing the canonical skill tree and a manifest. It does not edit a user's global agent configuration.

## Authoring

Use `pharaohs create-skill domain.skill-slug` to create a draft with required metadata, verification, and safety boundaries. Run validation, quality, duplicate analysis, and tests before requesting promotion.
