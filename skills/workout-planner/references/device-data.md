# Device and activity data

This register covers interpretation of device records, not training-effect evidence.

| ID and source | What it supports and limits | Planning use |
| --- | --- | --- |
| G1. Garmin, [Understanding and customizing heart-rate zones](https://support.garmin.com/en-US/?faq=w8qlOr7BQ16Z82HVrevpw9) | Product support documentation; zone basis and configuration vary by device and sport profile. | Read zone time only with the athlete's actual settings. A zone label alone does not provide a valid BPM boundary. |
| G2. Evenson and Spade (2020), [Review of Garmin activity trackers](https://doi.org/10.1123/jmpb.2019-0035) | Review of selected Garmin devices and validation studies; accuracy varies by metric, device, activity, and protocol. It does not validate every model or derived training metric. | Treat wearable values as estimates with metric-specific limits; preserve source names and units. Do not infer missing thresholds, recovery, calories, or strength sets. |
| G3. Reddy et al. (2018), [Accuracy of wrist-worn activity monitors](https://doi.org/10.2196/10338) | Evaluation of selected wrist monitors during common activities and structured exercise, not a validation of all Garmin devices or every activity type. | Avoid treating wrist-derived values as ground truth, especially when motion and activity conditions differ from validation settings. Cross-check with comparable history and athlete feedback. |

A value's presence in an export does not by itself establish accuracy, completeness, or physiological meaning. Missing fields are unknown, not zero.
