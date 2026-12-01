---
name: strength-training-workout-planner
description: Plan or adjust one Garmin-ready gym strength session using exercise-level Garmin history, goals, equipment, preferences, cross-training fatigue, and resistance-training evidence.
---

# Gym strength training planner

Use this skill for a profile whose activity type is `strength_training`. Generate one next gym session that advances the stated goal and fits the user's equipment and time. Coordinate with the WorkoutPlanner root skill for other activity profiles.

## Review the lifter's evidence

- Check history coverage and dates. Prefer exercise-level sets, repetitions, load, and units over session totals. Distinguish active from warm-up sets when possible. Missing exercise detail is not evidence of zero work.
- Compare the same exercise and setup before progressing. Do not combine kilograms and pounds, infer a one-rep max from a set, or interpret total volume when units/counting methods are unclear.
- Use recent running and cycling as possible recovery context, especially for lower-body and trunk fatigue. Account for pain, soreness, fatigue, and athlete feedback even when device summaries look favorable.
- Read `garmin_exercise_catalog` for one profile, or `garmin_exercise_catalog_by_profile[profile_name]` for multi-profile input. Select exact Garmin display names. Match movement and equipment; similar names are not interchangeable. Treat equipment constraints as hard limits and preferences as secondary to goal fit, safety, and availability. If no suitable catalog exercise exists, defer and ask a focused question.

## Build a balanced, realistic session

1. **Define the emphasis.** Map the stated goal to general strength, hypertrophy, maintenance, or sport support. Select complementary movement patterns as relevant; do not force every pattern into a short session.
2. **Set volume and effort.** Choose sets, rep ranges, rest, and effort from experience and recent performance. Keep the dose repeatable. Use an RIR target when the athlete understands it or input uses it; otherwise use a plain submaximal-effort cue. Failure is not required. Do not prescribe maximal attempts or unsupported loads.
3. **Progress conservatively.** Change load, repetitions, sets, or exercise complexity only when the same movement was tolerated and history supports it. Prefer one progression variable at a time. After a missed or unusually fatiguing session, do not automatically make the next harder. If exercise history is unavailable, choose familiar movements conservatively and omit loads.
4. **Respect equipment and preferences.** Prioritize preferred exercises only when the exact catalog option fits the stated gym. Do not assume a machine or bench from a generic word like “gym.” Include a substitute only if the contract and time allow; otherwise choose an available alternative.
5. **Account for total session time.** Estimate warm-up, setup/transitions, work, and between-set rest. Keep the total within availability; a shorter coherent session is preferable to a crowded circuit.
6. **Account for cross-sport demands.** Avoid recommending a high-fatigue leg session immediately beside an important run or ride when recovery context argues against it. Explain practical spacing if several options are chosen; do not impose universal timing rules.

## Research use

Read the [strength training evidence register](../../references/strength_training-evidence.md). S1 and S2 summarize multi-week outcomes; use them to inform goal-relevant training variables, not as mandatory session templates. S3 supports submaximal work without requiring failure; RIR is an estimate and may be imprecise, especially for novices. For concurrent programs, read [concurrent-training evidence](../../references/concurrent-training-evidence.md), which does not establish acute spacing rules.

## Return contract

Follow the [strength JSON output contract](../../references/strength_training-output.md). Use only exact names from `garmin_exercise_catalog` when present. Do not add fields, prose, invented loads, or unsupported exercises. The Garmin encoder maps the lower bound of the rep range to the watch target and preserves the range and effort cue in notes.
