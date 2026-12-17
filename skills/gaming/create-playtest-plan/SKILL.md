---
name: create-playtest-plan
description: Use when a game designer needs to validate a mechanic, level, onboarding flow, difficulty curve, or prototype with real players, or to turn playtest notes into design decisions. Not for QA bug sweeps (use create-game-test-plan) or live telemetry analysis (use analyze-player-behavior).
metadata:
  id: gaming.create-playtest-plan
  title: Create Playtest Plan
  version: 0.1.0
  status: experimental
  summary: Plan a playtest that answers specific design questions with observable evidence, then turn sessions into prioritized design changes.
  domains: gaming
  capabilities: planning, analysis, user-research
  skill_type: workflow
  keywords: playtest, playtesting, play test, user testing game, game feedback session, prototype validation, first-time user experience, FTUE, game design validation
  inputs: design-questions, build-or-prototype-description, target-player-profile, playtest-notes
  outputs: playtest-plan, observation-sheet, findings-report, prioritized-design-changes
  risk.level: low
  risk.confirmation: before recruiting participants, recording sessions, or testing with minors
  compatible_harnesses: generic, claude-code, codex, cursor
  related_skills: gaming.create-game-test-plan, gaming.analyze-gameplay, gaming.analyze-player-behavior, gaming.create-core-mechanics, gaming.create-tutorial-level, gaming.create-game-balance-report
  quality.maturity: specialized
  quality.test_status: pending
  quality.catalog_source: gaming
---
# Create Playtest Plan

A playtest exists to answer design questions, not to collect opinions. This skill produces a plan in which every task, observation, and question traces back to a question the designer needs answered, followed by a synthesis step that turns what players *did* into ranked design changes.

## When to Use

- "Is this mechanic fun / understandable?", "Where do players get stuck?", "Is level 3 too hard?"
- Validating a paper prototype, greybox level, vertical slice, or onboarding flow before investing more.
- Turning a pile of playtest notes or recordings into decisions.

Do **not** use for: bug-finding QA passes (`create-game-test-plan`), balance number-crunching from data (`create-game-balance-report`), or analytics on shipped builds (`analyze-player-behavior`).

## Procedure

### 1. Frame the questions (before anything else)

1. Ask what decision the playtest will inform and what the designer will do differently depending on the answer. If no decision hinges on it, push back.
2. Write 1–3 **design questions**, each phrased as observable behavior, e.g. "Do new players discover the dash without a prompt within the first 2 minutes?" not "Is the dash fun?"
3. For each question, state the **success signal** and **failure signal** in advance (e.g. "≥4 of 5 players dash unprompted before the first gap").
4. Record the **build state** and known issues so testers aren't blocked by unrelated bugs; list any areas to steer players away from.

### 2. Choose the test format

Match the format to the question and build fidelity:

| Question type | Format | Typical size |
|---|---|---|
| Comprehension, onboarding, "where do they get stuck" | Moderated think-aloud, 1 player | 5–8 players |
| Fun, pacing, emotional arc | Unmoderated play + short interview after | 5–10 players |
| Difficulty / balance feel | Repeated sessions or between-group comparison | 8+ per variant |
| Multiplayer / social dynamics | Group session with observers per player | 2–4 groups |
| Paper / rules prototype | Facilitated tabletop session | 3–5 groups |

Small qualitative samples find *problems*; they do not prove rates. Say so in the plan whenever numbers are reported.

### 3. Define participants

- Target player profile: experience with genre, platform, skill level, age range. Name who is explicitly **excluded** (e.g. team members, people who saw the last build) to avoid familiarity bias.
- If participants may be minors, require guardian consent and flag it for the user's confirmation.

### 4. Write the session script

1. **Intro (≤2 min):** "We're testing the game, not you. There are no wrong answers. Please think aloud." Obtain consent for any recording.
2. **Pre-questions:** only what you need to segment results (genre experience, platform).
3. **Tasks or free play:** give goals, not instructions ("Get to the tower", not "Use the grapple on the blue ledge"). Each task maps to a design question.
4. **Facilitator rules:** don't help unless the player is stuck past a defined limit (e.g. 3 minutes); log every assist, because an assist means the design failed at that point. Answer questions with a question ("What do you think it does?").
5. **Post-session interview:** open questions first ("What was that like?"), then targeted ones ("What did you think the red bar meant?"). Avoid leading or yes/no questions. Ask about specific moments, not general liking.

### 5. Build the observation sheet

One row per observable event, timestamped:

| Time | Location / task | What the player did | What they said | Design question | Severity |
|---|---|---|---|---|---|

Severity scale: **Blocker** (couldn't continue), **Major** (wrong mental model, significant frustration, or quit intent), **Minor** (hesitation, recovered alone), **Positive** (delight, emergent play worth keeping).

Prefer behavior over stated opinion. Note quotes verbatim.

### 6. Synthesize findings

1. Cluster observations across players by moment and by underlying cause, not by symptom.
2. For each cluster: how many players were affected, worst severity, representative quote, and the design question it answers.
3. Answer each design question against the pre-registered success and failure signals. Say "inconclusive" when the evidence doesn't decide it.
4. Separate **observed problems** from **player-proposed solutions**. Players are reliable about where it hurts, much less so about the fix.

### 7. Prioritize design changes

For each finding, propose the smallest design change to test next, and rank by severity × frequency × cost to fix. Each change should name the finding it addresses and the signal that would show it worked in the next playtest. Carry unresolved questions forward into the next plan.

## Output Format

1. **Playtest plan:** goals and decision, design questions with success/failure signals, format, participants and exclusions, build notes, schedule, roles (facilitator / note-taker).
2. **Session script** and **observation sheet** template.
3. **Findings report** (after sessions): answers per question, clustered findings table, notable positives, limitations (sample size, recruitment bias, build issues).
4. **Prioritized change list** with next-test signals.

## Verification

- Every task, interview question, and observation column maps to a stated design question; remove anything that doesn't.
- Success and failure signals were written **before** results were reviewed.
- Findings cite the number of players affected and are traceable to observation rows; no finding rests on a single opinion presented as consensus.
- Percentages or rates from small samples are labeled as indicative, not statistically significant.
- If synthesizing provided notes, do not invent observations, quotes, or player counts that are not in the source material; mark gaps as unknown.

## Anti-Patterns

- Asking "Did you like it?" or "Was it fun?" as the main measurement.
- Explaining the mechanic before observing whether it's discoverable.
- Testing with teammates, friends who know the project, or the same players every round.
- Treating the loudest tester's suggested fix as the design answer.
- Changing several variables between test rounds so no result can be attributed.

## Safety and Boundaries

This skill produces plans and analysis; it does not recruit, contact, or pay participants, publish builds, or upload recordings. Confirm with the user before any of those. Treat participant data (names, recordings, face/voice capture, contact details) as personal data: collect only what's needed, get informed consent for recording, anonymize participants in reports (P1, P2…), and never include identifying details in shared findings. Require guardian consent and extra care for participants under the age of majority. Respect NDAs and build confidentiality when the user indicates an unreleased title.
