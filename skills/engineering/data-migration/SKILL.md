---
name: data-migration
description: Use when changing a database schema or transforming stored data, to plan, rehearse and verify the migration with a tested rollback before it reaches production. Use for column changes, backfills, splits, merges and format conversions.
metadata:
  id: engineering.data-migration
  title: Data Migration
  version: 1.0.0
  status: stable
  summary: Plan, rehearse and verify a schema or data migration on a copy, with counts, checksums and a tested rollback, before running it where it matters.
  domains: engineering
  capabilities: migration-planning, data-verification, rollback-design
  skill_type: procedure
  keywords: data migration, schema migration, database migration, backfill, alter table, migrate data, down migration, expand contract, migration rollback
  inputs: schema-change, data-volume-estimate, backup-status
  outputs: migration-plan, rehearsal-evidence, rollback-procedure
  risk.level: critical
  risk.confirmation: explicit
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: engineering.implementation-planning, core.human-approval, operations.canary-and-rollback
  upholds: D08, D09, D11, D20, D37
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Data Migration

Data outlives code. A migration that goes wrong can lose what no deploy can bring back, so it is rehearsed and measured before it runs for real.

## When to Use

Use for any change to stored data or its schema. Production migrations are critical work: they need explicit approval and an independent check.

## Inputs

- The current and target schema, and the code that reads and writes each.
- Row counts and sizes, and how long similar operations have taken.
- Proof that a recent backup exists and can be restored.

## Procedure

1. Prefer expand and contract: add the new shape, write to both, backfill, switch reads, then remove the old shape in a later change.
2. Write the forward migration and its rollback together. A rollback that has never run does not count.
3. Take or confirm a backup, and confirm that it restores, before any destructive step.
4. Rehearse on a copy of realistic size. Record duration, locks taken, and row counts before and after.
5. Define the checks: row counts per table, checksums or sampled comparisons of transformed columns, and application smoke tests.
6. Run the rollback on the rehearsal copy and confirm the checks pass again.
7. Ask for approval with the rehearsal evidence attached. Run the production migration only after an explicit yes, inside an agreed window.
8. Run the checks against production and record them.

## Decision Points

- **The migration drops, truncates or bulk-deletes data**: stop; this needs a confirmed backup and explicit approval (D08, D09).
- **The rehearsal takes locks longer than the agreed window**: batch the work or change the approach; do not run it and hope.
- **Counts or checksums differ after the run**: roll back first, investigate second.

## Verification

- Row counts before and after match the expected change for every touched table.
- Transformed values pass checksum or sampled comparison against the source.
- The rollback ran on the rehearsal copy and the checks passed afterwards.
- The backup used for safety was restored at least once in testing, and its timestamp is recorded.

## Safety and Boundaries

Never run an unreviewed migration against production (D20). Never delete or overwrite a backup to free space for a migration (D11). If approval is missing, stop at the rehearsal and report.
