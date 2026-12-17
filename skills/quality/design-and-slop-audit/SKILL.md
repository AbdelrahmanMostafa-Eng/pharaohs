---
name: design-and-slop-audit
description: Use to audit a user interface or page copy against its design system and for generic machine-made filler, such as stock phrases, decorative gradients, inconsistent spacing and unearned claims. Use before shipping UI or marketing copy.
metadata:
  id: quality.design-and-slop-audit
  title: Design System and Slop Audit
  version: 1.0.0
  status: stable
  summary: Grade a page against its design tokens, accessibility basics and a list of generic filler patterns, and report specific fixes with evidence.
  domains: quality
  capabilities: design-review, copy-review, accessibility-review
  skill_type: procedure
  keywords: design audit, slop audit, ai slop, generic copy, design system audit, design tokens, ui review, visual consistency, marketing copy review, filler text
  inputs: page-or-screens, design-tokens, copy
  outputs: graded-audit, fix-list
  risk.level: low
  risk.confirmation: never
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: quality.browser-qa, quality.performance-and-accessibility
  upholds: D37, D42
  quality.maturity: production
  quality.test_status: scenario-tested
---
# Design System and Slop Audit

Generic output is easy to spot and hard to trust. This audit checks that a page follows its own system and that its words say something specific and true.

## When to Use

Use before shipping a page, a component library change, or copy that represents the product. Use when a page "looks like every other page" and nobody can say why.

## Inputs

- The rendered page or screenshots at the sizes that matter.
- The design tokens: type scale, spacing scale, colors, radii, motion.
- The copy, and the evidence for every number or claim in it.

## Procedure

1. Check tokens: every font size, spacing value, color and radius on the page comes from the system. List each value that does not.
2. Check hierarchy: one clear primary action per view; headings follow the outline; nothing competes for attention without reason.
3. Check copy for filler: stock superlatives, vague verbs, claims with no subject, and sentences that would fit any product. Quote each one.
4. Check every number and claim against its source. A number without a source is a finding (D42).
5. Check accessibility basics: contrast of text and controls, focus visibility, alt text, target sizes, reduced motion.
6. Grade each area pass, needs work or fail, with the quoted evidence.
7. Write fixes as replacements: the exact token, the exact rewritten sentence, the source to cite.

## Decision Points

- **A claim cannot be sourced**: cut it or label it unverified; do not soften it into something vaguer.
- **The design system lacks a needed token**: propose adding it rather than hard-coding a one-off.
- **Taste disagreements**: record them as advisory; only system breaches, false claims and accessibility failures block.

## Verification

- Each finding quotes the element or sentence and names the token or rule it breaks.
- Every number on the page has a cited source or an "unverified" label.
- Text contrast meets 4.5:1 (3:1 for large text), measured with a tool and recorded.
- The grade for each area matches its findings.

## Safety and Boundaries

The audit recommends; it does not publish. Do not invent testimonials, metrics or logos to fill a gap the audit finds.
