# Pharaohs ecosystem

Pharaohs keeps `skills/**/SKILL.md` as the canonical product and adds deterministic control-plane intelligence around it. The runtime is intentionally dependency-free and scales through generated indexes rather than a service database.

## Quality

`pharaohs quality .` scores metadata, clarity, actionability, workflow completeness, verification, examples, uniqueness, and compatibility. Scores are explainable and never promote a skill automatically. Stable skills require evidence and a score of at least 80 with no critical quality issue.

## Discovery intelligence

`duplicates` uses an inverted index to find exact, near, and high-overlap candidates without quadratic comparisons. It recommends merge, keep separate, or link as related; it never deletes content. `relationships` validates `related_skills` and `requires` references. `coverage` reports counts by domain, lifecycle, and risk, which are measurable indicators rather than subjective percentages.

## Packs and exports

Curated packs live in `packs/packs.json` and are validated against the canonical registry. `pharaohs export --agent <name> --root . --output <directory>` creates a reproducible export containing the canonical skill tree and a manifest. It does not edit a user's global agent configuration.

## Authoring

Use `pharaohs create-skill domain.skill-slug` to create a draft with required metadata, verification, and safety boundaries. Run validation, quality, duplicate analysis, and tests before requesting promotion.
