import json
import unittest
from datetime import date
from unittest.mock import patch

from workoutplanner.garmin import personal, recovery


class RecoveryInspectionTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("load_key", "local-key"), ("exchange", "bearer-token")):
            item = patch.object(personal, name, return_value=value)
            item.start()
            self.addCleanup(item.stop)

    def test_reads_four_documented_endpoints_and_returns_shapes_only(self):
        payloads = [
            {"calendarDate": "2026-11-24", "sleepScore": {"overall": {"value": 82}},
             "ownerId": 123, "sleepTimeSeconds": 25200},
            [{"calendarDate": "2026-11-24", "lastNightAvg": 48, "userId": 123}],
            {"bodyBattery": 71, "deviceName": "private watch"},
            [{"calendarDate": "2026-11-24", "averageStressLevel": 23}],
        ]
        response = [json.dumps(value).encode("utf-8") for value in payloads]
        with patch.object(personal, "request", side_effect=response) as request:
            result = recovery.inspect_recovery(date(2026, 11, 11), date(2026, 11, 24))

        self.assertEqual(list(result), ["sleep", "hrv", "body_battery", "stress"])
        self.assertTrue(all(row["available"] for row in result.values()))
        self.assertEqual(
            result["sleep"]["shape"]["fields"]["sleepScore"]["fields"]["overall"]["fields"]["value"],
            {"type": "number"},
        )
        serialized = json.dumps(result)
        for value in ("82", "25200", "48", "71", "23", "private watch", "ownerId", "userId"):
            self.assertNotIn(value, serialized)
        self.assertEqual(request.call_count, 4)
        self.assertTrue(all(call.args[0] == "GET" for call in request.call_args_list))
        self.assertTrue(all(call.args[2] == "Bearer bearer-token" for call in request.call_args_list))
        self.assertTrue(all(call.kwargs["optional"] for call in request.call_args_list))

    def test_marks_empty_endpoint_response_unavailable(self):
        with patch.object(personal, "request", side_effect=[b"", b"[]", b"{}", b"null"]):
            result = recovery.inspect_recovery("2026-11-11", "2026-11-24")
        self.assertEqual(result["sleep"], {"available": False, "reason": "empty_or_not_found"})
        self.assertTrue(result["hrv"]["available"])

    def test_rejects_ranges_longer_than_fourteen_days(self):
        with patch.object(personal, "request") as request:
            with self.assertRaisesRegex(ValueError, "limited to 14"):
                recovery.inspect_recovery("2026-11-01", "2026-11-15")
        request.assert_not_called()

    def test_rejects_reversed_dates(self):
        with self.assertRaisesRegex(ValueError, "on or before"):
            recovery.endpoint_paths("2026-11-25", "2026-11-24")

    def test_shape_redacts_sensitive_fields_and_never_returns_values(self):
        shape = recovery.describe_shape({
            "sleepTimeSeconds": 18000,
            "deviceId": 42,
            "userName": "private",
            "details": [{"score": 99}],
        })
        serialized = json.dumps(shape)
        self.assertIn("sleepTimeSeconds", serialized)
        self.assertNotIn("18000", serialized)
        self.assertNotIn("deviceId", serialized)
        self.assertNotIn("userName", serialized)
        self.assertNotIn("private", serialized)
        self.assertEqual(shape["fields"]["details"]["item_shape"]["fields"]["score"], {"type": "number"})


    def test_normalizes_documented_recovery_fields_without_raw_payload(self):
        day = "2026-12-01"
        payloads = {
            "sleep": [{"calendarDate": day, "ageGroup": "private", "ownerId": 81,
                "sleepTimeSeconds": 25000, "deepSleepSeconds": 5000,
                "lightSleepSeconds": 12000, "remSleepSeconds": 5000,
                "awakeSleepSeconds": 3000, "napTimeSeconds": 0, "avgSleepStress": 18,
                "sleepScores": {"overall": {"value": 78, "qualifierKey": "GOOD"}},
                "sleepScoreFeedback": "raw insight text"}],
            "hrv": {"hrvSummaries": [{"calendarDate": day, "lastNightAvg": 46,
                "weeklyAvg": 43, "status": "BALANCED", "baseline": {
                    "balancedLow": 35, "balancedUpper": 55, "lowUpper": 32, "markerValue": 44}}]},
            "body_battery": [{"date": day, "charged": 60, "drained": 35,
                "bodyBatteryValuesArray": [[1, 25]], "deviceName": "private watch"}],
            "stress": [{"calendarDate": day, "values": {"overallStressLevel": 27,
                "lowStressDuration": 200, "mediumStressDuration": 100,
                "highStressDuration": 50, "restStressDuration": 300}}],
        }
        result = recovery.normalize_recovery_payloads(payloads, "2026-11-24", "2026-12-07")
        self.assertEqual(set(result["coverage"].values()), {"available"})
        row = result["days"][0]
        self.assertEqual(row["sleep"]["sleep_score"], 78)
        self.assertEqual(row["sleep"]["sleep_seconds"], 25000)
        self.assertEqual(row["hrv"]["last_night_avg_ms"], 46)
        self.assertEqual(row["hrv"]["baseline_balanced_upper_ms"], 55)
        self.assertEqual(row["body_battery"], {"charged": 60, "drained": 35})
        self.assertEqual(row["stress"]["overall_stress_level"], 27)
        serialized = json.dumps(result)
        for private in ("ownerId", "ageGroup", "deviceName", "sleepScoreFeedback",
                        "raw insight text", "bodyBatteryValuesArray", "markerValue"):
            self.assertNotIn(private, serialized)

    def test_fetches_documented_endpoints_and_normalizes_their_responses(self):
        payloads = [
            json.dumps([{"calendarDate": "2026-12-01", "sleepTimeSeconds": 24000}]).encode(),
            json.dumps({"hrvSummaries": [{"calendarDate": "2026-12-01", "status": "BALANCED"}]}).encode(),
            json.dumps([{"date": "2026-12-01", "charged": 45, "drained": 25}]).encode(),
            json.dumps([{"calendarDate": "2026-12-01", "values": {"overallStressLevel": 20}}]).encode(),
        ]
        with patch.object(personal, "request", side_effect=payloads) as request:
            result = recovery.fetch_recovery_context("Bearer token", "2026-11-24", "2026-12-07")
        self.assertEqual(result["days"][0]["sleep"]["sleep_seconds"], 24000)
        self.assertEqual(request.call_count, 4)
        self.assertTrue(all(call.args[0] == "GET" for call in request.call_args_list))
        self.assertTrue(all(call.args[2] == "Bearer token" for call in request.call_args_list))
        self.assertTrue(all(call.kwargs["optional"] for call in request.call_args_list))

    def test_prompt_compactor_filters_window_and_unknown_fields(self):
        context = recovery.normalize_recovery_payloads({
            "sleep": [{"calendarDate": "2026-12-01", "sleepTimeSeconds": 24000}],
            "hrv": None, "body_battery": None, "stress": None,
        }, "2026-11-24", "2026-12-07")
        context["days"].append({"date": "2026-11-20", "sleep": {"sleep_seconds": 99999},
                                "private": "do not pass"})
        compact = recovery.compact_recovery_context(context, "2026-11-25", "2026-12-07")
        self.assertEqual(compact["availability"], "available")
        self.assertEqual(len(compact["days"]), 1)
        self.assertEqual(compact["days"][0]["sleep"]["sleep_seconds"], 24000)
        self.assertNotIn("99999", json.dumps(compact))
        self.assertNotIn("private", json.dumps(compact))

    def test_compactor_labels_missing_recovery_data(self):
        self.assertEqual(recovery.compact_recovery_context(None, "2026-11-24", "2026-12-07"),
                         {"availability": "not_synced", "days": []})


    def test_endpoint_failure_does_not_discard_other_recovery_data(self):
        with patch.object(personal, "request", side_effect=[
            json.dumps([{"calendarDate": "2026-12-01", "sleepTimeSeconds": 24000}]).encode(),
            RuntimeError("HTTP 429"),
            b"",
            b"",
        ]):
            result = recovery.fetch_recovery_context(
                "Bearer token", "2026-11-24", "2026-12-07",
            )
        self.assertEqual(result["coverage"]["sleep"], "available")
        self.assertEqual(result["coverage"]["hrv"], "request_failed")
        self.assertEqual(result["days"][0]["sleep"]["sleep_seconds"], 24000)


    def test_records_without_selected_metrics_do_not_create_empty_days(self):
        result = recovery.normalize_recovery_payloads({
            "sleep": [{"calendarDate": "2026-12-01", "ageGroup": "adult"}],
            "hrv": None, "body_battery": [], "stress": [],
        }, "2026-11-24", "2026-12-07")
        self.assertEqual(result["days"], [])


if __name__ == "__main__":
    unittest.main()
