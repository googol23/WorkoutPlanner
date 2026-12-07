"""Inspect documented Garmin recovery endpoints without printing metric values.

This local diagnostic reveals response field names and JSON types only. It
does not save or print Garmin response values, credentials, or identifiers.
"""

import argparse
from datetime import date, timedelta
import json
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


def _date(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("Dates must use YYYY-MM-DD.") from None


def endpoint_paths(start_date, end_date):
    """Return only the Garmin Personal API documented reads used by this probe."""
    start = _date(start_date)
    end = _date(end_date)
    if start > end:
        raise ValueError("Start date must be on or before end date.")
    if (end - start).days >= 14:
        raise ValueError("Recovery inspection is limited to 14 calendar days.")

    start_text, end_text = start.isoformat(), end.isoformat()
    query = urlencode({"startDate": start_text, "endDate": end_text})
    return {
        "sleep": "/sleep-service/sleep/dailySleepSummariesByDate?" + query,
        "hrv": f"/hrv-service/hrv/daily/{start_text}/{end_text}",
        "body_battery": "/wellness-service/wellness/bodyBattery/reports/daily?" + query,
        "stress": f"/usersummary-service/stats/stress/daily/{start_text}/{end_text}",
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
