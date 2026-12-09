"""Read and compact documented Garmin recovery data for local workout planning."""

import argparse
from datetime import date, timedelta
import json
import math
import re
import sys
from urllib.parse import urlencode

from workoutplanner.garmin import personal


MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_SHAPE_DEPTH = 5
MAX_OBJECT_FIELDS = 50
SENSITIVE_FIELD = re.compile(
    r"user|owner|account|device|activity|email|latitude|longitude|location|coordinate|"
    r"(^|[^a-z])(lat|lon|lng|id|name|token|key|profile)([^a-z]|$)",
    re.IGNORECASE,
)
RECOVERY_FIELDS = {
    "sleep": ("sleep_seconds", "deep_sleep_seconds", "light_sleep_seconds",
              "rem_sleep_seconds", "awake_sleep_seconds", "nap_seconds",
              "average_sleep_stress", "sleep_score", "sleep_score_qualifier"),
    "hrv": ("last_night_avg_ms", "weekly_avg_ms", "status",
            "baseline_balanced_low_ms", "baseline_balanced_upper_ms",
            "baseline_low_upper_ms"),
    "body_battery": ("charged", "drained"),
    "stress": ("overall_stress_level", "low_stress_seconds",
               "medium_stress_seconds", "high_stress_seconds", "rest_stress_seconds"),
}


def _date(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Dates must use YYYY-MM-DD.") from None


def endpoint_paths(start_date, end_date):
    """Return only the Garmin Personal API documented reads used by the sync."""
    start = _date(start_date)
    end = _date(end_date)
    if start > end:
        raise ValueError("Start date must be on or before end date.")
    if (end - start).days >= 14:
        raise ValueError("Recovery sync is limited to 14 calendar days.")

    start_text, end_text = start.isoformat(), end.isoformat()
    query = urlencode({"startDate": start_text, "endDate": end_text})
    return {
        "sleep": "/sleep-service/sleep/dailySleepSummariesByDate?" + query,
        "hrv": f"/hrv-service/hrv/daily/{start_text}/{end_text}",
        "body_battery": "/wellness-service/wellness/bodyBattery/reports/daily?" + query,
        "stress": f"/usersummary-service/stats/stress/daily/{start_text}/{end_text}",
    }


def _number(source, key):
    value = source.get(key) if isinstance(source, dict) else None
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return value
    return None


def _label(source, key):
    value = source.get(key) if isinstance(source, dict) else None
    if isinstance(value, str) and len(value) <= 48 and re.fullmatch(r"[A-Za-z0-9 _-]+", value):
        return value
    return None


def _put_number(target, output_key, source, source_key):
    value = _number(source, source_key)
    if value is not None:
        target[output_key] = value


def _record_date(row, name):
    key = "date" if name == "body_battery" else "calendarDate"
    value = row.get(key) if isinstance(row, dict) else None
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _rows(name, payload):
    if name == "hrv":
        if not isinstance(payload, dict) or not isinstance(payload.get("hrvSummaries"), list):
            return None
        return payload["hrvSummaries"]
    if not isinstance(payload, list):
        return None
    return payload


def normalize_recovery_payloads(payloads, start_date, end_date):
    """Map Garmin response samples to a small, identity-free daily schema."""
    start, end = _date(start_date), _date(end_date)
    endpoint_paths(start, end)
    days = {}
    coverage = {}

    for name in RECOVERY_FIELDS:
        payload = payloads.get(name)
        if payload is None:
            coverage[name] = "unavailable"
            continue
        rows = _rows(name, payload)
        if rows is None:
            coverage[name] = "unrecognized_response"
            continue
        coverage[name] = "available"
        for row in rows:
            day = _record_date(row, name)
            if day is None or not start <= day <= end:
                continue
            selected = {}
            if name == "sleep":
                for out_key, in_key in (
                    ("sleep_seconds", "sleepTimeSeconds"),
                    ("deep_sleep_seconds", "deepSleepSeconds"),
                    ("light_sleep_seconds", "lightSleepSeconds"),
                    ("rem_sleep_seconds", "remSleepSeconds"),
                    ("awake_sleep_seconds", "awakeSleepSeconds"),
                    ("nap_seconds", "napTimeSeconds"),
                    ("average_sleep_stress", "avgSleepStress"),
                ):
                    _put_number(selected, out_key, row, in_key)
                scores = row.get("sleepScores")
                overall = scores.get("overall") if isinstance(scores, dict) else None
                _put_number(selected, "sleep_score", overall, "value")
                qualifier = _label(overall, "qualifierKey")
                if qualifier is not None:
                    selected["sleep_score_qualifier"] = qualifier
            elif name == "hrv":
                for out_key, in_key in (
                    ("last_night_avg_ms", "lastNightAvg"),
                    ("weekly_avg_ms", "weeklyAvg"),
                ):
                    _put_number(selected, out_key, row, in_key)
                status = _label(row, "status")
                if status is not None:
                    selected["status"] = status
                baseline = row.get("baseline")
                if isinstance(baseline, dict):
                    for out_key, in_key in (
                        ("baseline_balanced_low_ms", "balancedLow"),
                        ("baseline_balanced_upper_ms", "balancedUpper"),
                        ("baseline_low_upper_ms", "lowUpper"),
                    ):
                        _put_number(selected, out_key, baseline, in_key)
            elif name == "body_battery":
                _put_number(selected, "charged", row, "charged")
                _put_number(selected, "drained", row, "drained")
            else:
                values = row.get("values")
                for out_key, in_key in (
                    ("overall_stress_level", "overallStressLevel"),
                    ("low_stress_seconds", "lowStressDuration"),
                    ("medium_stress_seconds", "mediumStressDuration"),
                    ("high_stress_seconds", "highStressDuration"),
                    ("rest_stress_seconds", "restStressDuration"),
                ):
                    _put_number(selected, out_key, values, in_key)
            if selected:
                days.setdefault(day.isoformat(), {})[name] = selected

    return {
        "source": "garmin_personal_api",
        "date_range": {"start_date": start.isoformat(), "end_date": end.isoformat()},
        "coverage": coverage,
        "days": [{"date": day, **values} for day, values in sorted(days.items())],
    }


def fetch_recovery_context(authorization, start_date, end_date):
    """Fetch the documented daily recovery endpoints and return compact data."""
    paths = endpoint_paths(start_date, end_date)
    payloads = {}
    request_failed = set()
    for name, path in paths.items():
        try:
            raw = personal.request(
                "GET", path, authorization, optional=True, limit=MAX_RESPONSE_BYTES,
            )
        except (OSError, RuntimeError):
            payloads[name] = None
            request_failed.add(name)
            continue
        if not raw:
            payloads[name] = None
            continue
        try:
            payloads[name] = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            payloads[name] = "invalid_json"
    result = normalize_recovery_payloads(payloads, start_date, end_date)
    for name in request_failed:
        result["coverage"][name] = "request_failed"
    return result


def compact_recovery_context(context, start_date, end_date):
    """Allowlist recent recovery fields before adding the context to an LLM prompt."""
    start, end = _date(start_date), _date(end_date)
    if not isinstance(context, dict):
        return {"availability": "not_synced", "days": []}

    coverage_in = context.get("coverage")
    coverage = {
        name: (coverage_in.get(name) if isinstance(coverage_in, dict)
               and coverage_in.get(name) in ("available", "unavailable", "unrecognized_response", "request_failed")
               else "unavailable")
        for name in RECOVERY_FIELDS
    }
    daily = []
    for row in context.get("days", []):
        if not isinstance(row, dict):
            continue
        try:
            day = date.fromisoformat(row.get("date", ""))
        except (TypeError, ValueError):
            continue
        if not start <= day <= end:
            continue
        clean = {"date": day.isoformat()}
        for name, fields in RECOVERY_FIELDS.items():
            source = row.get(name)
            if not isinstance(source, dict):
                continue
            selected = {}
            for key in fields:
                if key == "status" or key == "sleep_score_qualifier":
                    value = source.get(key)
                    if isinstance(value, str) and len(value) <= 48 and re.fullmatch(r"[A-Za-z0-9 _-]+", value):
                        selected[key] = value
                else:
                    value = source.get(key)
                    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                        selected[key] = value
            if selected:
                clean[name] = selected
        if len(clean) > 1:
            daily.append(clean)
    # Keep detailed sleep stages and stress-duration breakdowns for the three
    # most recent represented days. Core daily indicators remain available for
    # the whole window, which keeps the multi-sport prompt within its byte cap.
    daily.sort(key=lambda row: row["date"])
    detailed_recovery_days = [row["date"] for row in daily[-3:]]
    detailed_day_set = set(detailed_recovery_days)
    for row in daily:
        if row["date"] in detailed_day_set:
            continue
        sleep = row.get("sleep")
        if isinstance(sleep, dict):
            for key in (
                "deep_sleep_seconds", "light_sleep_seconds", "rem_sleep_seconds",
                "awake_sleep_seconds", "nap_seconds", "average_sleep_stress",
            ):
                sleep.pop(key, None)
            if not sleep:
                row.pop("sleep", None)
        stress = row.get("stress")
        if isinstance(stress, dict):
            for key in (
                "low_stress_seconds", "medium_stress_seconds",
                "high_stress_seconds", "rest_stress_seconds",
            ):
                stress.pop(key, None)
            if not stress:
                row.pop("stress", None)

    return {
        "availability": "available" if daily else "no_recent_data",
        "source": "garmin_personal_api",
        "date_range": {"start_date": start.isoformat(), "end_date": end.isoformat()},
        "coverage": coverage,
        "detailed_recovery_days": detailed_recovery_days,
        "days": daily,
    }


def describe_shape(value, depth=0):
    """Describe JSON structure without exposing metric values or sensitive keys."""
    if depth >= MAX_SHAPE_DEPTH:
        return {"type": type(value).__name__, "nested": "depth_limit"}
    if isinstance(value, dict):
        fields = {}
        for key in sorted(value):
            if not isinstance(key, str) or SENSITIVE_FIELD.search(key):
                continue
            if len(fields) >= MAX_OBJECT_FIELDS:
                break
            fields[key] = describe_shape(value[key], depth + 1)
        result = {"type": "object", "fields": fields}
        if len(value) > len(fields):
            result["additional_fields_omitted"] = True
        return result
    if isinstance(value, list):
        result = {"type": "array", "item_count": len(value)}
        if value:
            result["item_shape"] = describe_shape(value[0], depth + 1)
        return result
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "boolean"}
    if isinstance(value, (int, float)):
        return {"type": "number"}
    if isinstance(value, str):
        return {"type": "string"}
    return {"type": "unsupported"}


def inspect_recovery(start_date, end_date):
    """Fetch documented recovery endpoints and return response shapes only."""
    paths = endpoint_paths(start_date, end_date)
    authorization = "Bearer " + personal.exchange(personal.load_key())
    result = {}
    for name, path in paths.items():
        raw = personal.request(
            "GET", path, authorization, optional=True, limit=MAX_RESPONSE_BYTES,
        )
        if not raw:
            result[name] = {"available": False, "reason": "empty_or_not_found"}
            continue
        try:
            payload = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise RuntimeError(f"Garmin returned an invalid {name} JSON response.") from None
        result[name] = {"available": True, "shape": describe_shape(payload)}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=14,
                        help="number of recent calendar days to inspect (1-14; default: 14)")
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today(),
                        help="inclusive end date in YYYY-MM-DD format (default: today)")
    args = parser.parse_args(argv)
    if not 1 <= args.days <= 14:
        parser.error("--days must be from 1 to 14")

    end = args.as_of
    start = end - timedelta(days=args.days - 1)
    try:
        result = inspect_recovery(start, end)
        print(json.dumps({
            "range": {"start_date": start.isoformat(), "end_date": end.isoformat()},
            "values_printed": False,
            "endpoints": result,
        }, indent=2, ensure_ascii=False))
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
