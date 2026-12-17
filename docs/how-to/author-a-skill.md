# Author a skill

From the target project, run `pharaohs skill new analysis/review`. The generated draft uses the Phase 1 front matter and procedure layout. Its positive and negative scenario lists start empty. Supply domain-specific procedures, verifiable outputs, honest risk metadata and representative success and rejection queries before checking it.

Use `pharaohs skill check skills/analysis/review` to run Phase 1 validation and quality gates. Use `pharaohs skill promote --dry-run skills/analysis/review` for the same read-only eligibility review. The project’s existing stable systematic-debugging skill is a completed example. Exit 1 identifies missing requirements or invalid input, and exit 0 indicates success.

Use `pharaohs catalog dedupe` for clusters connected by at least 85% Jaccard similarity of four-word body shingles. Counts describe members of a connected component. A chain can include two endpoints below the pairwise threshold. Each result includes up to five skill IDs. Commands accept `--root` and `--json`.
