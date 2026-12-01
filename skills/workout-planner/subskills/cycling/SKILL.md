---
name: cycling-workout-planner
description: Plan or adjust one Garmin-ready cycling workout using cycling goals, recent rides, all-sport recovery context, available equipment, and cycling research.
---

# Cycling workout planner

Use this skill for a profile whose activity type is `cycling`. Return one next ride option for the profile's actual cycling goal, equipment, time budget, and recent tolerance. When the profile describes another sport, only treat cycling as cross-training if the profile explains that role.

## Review the rider's evidence

- Check the history window, ride dates, reported counts, and missing fields. Separate rides from runs and gym sessions; use the latter as possible recovery context, not to invent cycling performance.
- Compare like with like: indoor/outdoor, route, surface, elevation, wind, temperature, traffic, and duration. Review moving and elapsed time, distance, elevation, HR, cadence, power, zone time, device load, and feedback when available. Coasting, descents, drafting, and stops make speed a weak effort measure.
- Use FTP and power zones only when the profile provides a credible current value or history identifies a recent test and units. Confirm that the power target fits the same bike/sensor context. Use HR targets only with known cycling zone settings. Otherwise use RPE, talk test, cadence intent, or terrain cues without inventing thresholds.
- Treat Garmin load and training effect as device estimates, and activity history as potentially incomplete. See the [device-data reference](../../references/device-data.md).

## Select and dose the next ride

1. **Check readiness across sports.** Consider recent hard rides, running intensity, leg-dominant strength work, fatigue, soreness, pain, and reported recovery. If symptoms make cycling unsafe, defer rather than masking them with a low-effort prescription.
2. **Choose one purpose.** Options include easy endurance, sustained aerobic riding, tempo/threshold intervals, short high-intensity intervals, cadence practice, climbing, or goal-specific time-on-bike. For multi-day bikepacking, build time-on-bike and comfort progressively; one interval session does not establish long-ride or consecutive-day tolerance.
3. **Set the dose from comparable rides.** Fit duration to availability and recent tolerated ride duration. When history is sparse, ask for typical duration/equipment if needed; otherwise offer a conservative conversational ride. Do not translate trip distance into workout distance without route, terrain, and speed context. Avoid fixed weekly increases or copying a study protocol.
4. **Specify work and recovery together.** For intervals, state number and duration of bouts, effort/target, and recovery duration/effort. Use watts only when benchmarked; otherwise give clear effort cues. Include easy warm-up and cool-down as needed.
5. **Check feasibility.** Sum step durations exactly and remain within the time budget. Use only available equipment. Leave scheduling dates out unless requested.

## Research use

Read the [cycling evidence register](../../references/cycling-evidence.md). C1 concerns multi-week programs in highly trained cyclists; it does not select a single best ride or establish a universal intensity split. C2 tested particular interval programs over several weeks, not a one-off personal prescription. C3 is a small sleep-restriction study and supports caution when sleep/readiness is poor, not a bikepacking formula. No strong bikepacking-specific prescription is established here. For multi-sport planning, read [concurrent-training evidence](../../references/concurrent-training-evidence.md); it does not prescribe a fixed separation interval.

## Return contract

Follow the [cycling JSON output contract](../../references/cycling-output.md). Return one standalone `schema_version: "1.0"`, `sport: "cycling"` object, without extra fields or rationale inside the JSON. Garmin accepts timed `warmup`, `ride`, `recovery`, and `cooldown` steps with effort cues and optional supported watt ranges. Check arithmetic and emit no upload or scheduling claim.
