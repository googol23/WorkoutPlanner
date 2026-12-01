---
name: running-workout-planner
description: Plan or adjust one Garmin-ready running workout using the runner's goals, recent running, cross-training load, recovery feedback, and running research.
---

# Running workout planner

Use this skill for a profile whose activity type is `running`. Produce one next run option that serves the profile goal and fits its stated time and constraints. For multi-profile planning, coordinate with the WorkoutPlanner root skill and consider all other sports as context.

## Review the runner's evidence

- Confirm history dates, export window, and reported activity counts. Separate running sessions from cycling, strength, walking, and unknown types. A missing run in a partial export does not establish rest.
- For comparable runs, review frequency and duration first, then distance, pace/speed, heart rate, elevation, splits, intervals, training-effect/load fields, and feedback when present. Distinguish moving from elapsed time. Consider surface, hills, weather, indoor mode, and GPS quality before comparing pace.
- Use the athlete's actual running heart-rate zones and zone basis when supplied. Zone labels alone do not justify numeric BPM targets. Do not estimate threshold pace or max HR from one activity's average or peak.
- Treat Garmin load and training-effect fields as device estimates, not complete physiological load. See the [device-data reference](../../references/device-data.md).

## Select and dose the next run

1. **Check readiness.** Give recent pain, fatigue, illness, sleep/stress notes, and hard sessions across sports appropriate weight. If pain changes gait or worsens while running, defer and ask about symptoms or suggest professional assessment as appropriate. Do not diagnose.
2. **Choose one purpose.** Match the goal and recent pattern: easy aerobic running, longer easy running, run-walk, controlled tempo/threshold work, short intervals, hills, or recovery-oriented work. Avoid another hard session when recent running or cross-sport loading suggests incomplete recovery. Do not add intensity just because enough data exist to calculate a target.
3. **Set a defensible dose.** Anchor duration to availability and a recently tolerated comparable run, adjusted for feedback and other training. With sparse history, choose a conservative easy/run-walk session and use talk-test or perceived-effort cues. Avoid fixed percentage progressions and universal weekly intensity ratios. Change only a small number of session demands at once.
4. **Specify intensity.** Use pace or heart-rate targets only when the profile or comparable recent sport-specific data supports them. Prefer effort cues when data are stale, conditions differ, or zone settings are unknown. Keep easy work conversational. For intervals, state work duration and effort plus recovery duration and effort.
5. **Build and check the session.** Include practical warm-up and cool-down when appropriate. Calculate repeated work/recovery into the total. Stay inside the time budget, including warm-up and cool-down. Do not prescribe a schedule date unless requested.

## Research use

Read the [running evidence register](../../references/running-evidence.md). R1 compares multi-week intensity-distribution approaches and does not establish a fixed ratio or the best individual run. R2 does not support universal progression thresholds. R3 supports using self-reported response with device data. R4 supports talk-test/perceived-effort cues when physiological anchors are unavailable. Cite only the IDs that materially support the choice and preserve their limits. For multi-sport recommendations, also read [concurrent-training evidence](../../references/concurrent-training-evidence.md); it concerns chronic adaptation and does not define acute workout spacing.

## Return contract

Read and follow the [running JSON output contract](../../references/running-output.md). Return one standalone `schema_version: "1.0"`, `sport: "running"` object. Keep rationale outside the JSON. The JSON is consumed by WorkoutPlanner's validator and Garmin encoder; do not add unsupported fields, prose, or upload claims.
