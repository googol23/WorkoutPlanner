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


if __name__ == "__main__":
    unittest.main()
