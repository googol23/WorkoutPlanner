"""Publish a local workout batch and retire its previous managed templates."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from garminconnect import (
    GarminConnectAuthenticationError, GarminConnectConnectionError,
    GarminConnectNotFoundError, GarminConnectTooManyRequestsError,
)

from workoutplanner.garmin.auth import TOKEN_DIR, open_workout_publisher
from workoutplanner.garmin.contracts import WorkoutPublisher
from workoutplanner.garmin.upload import build_workout, existing_workouts, upload_lock
from workoutplanner.planning_input import read_object
from workoutplanner.private_io import write_private
from workoutplanner.workout_schema import validate_plan


STATE = TOKEN_DIR / "workoutplanner-managed.json"


def write_state(path, state):
    write_private(path, json.dumps(state, indent=2) + "\n")


def prepare_batch(plans):
    if not plans:
        raise ValueError("The run contains no workout plans")
    digest = hashlib.sha256(json.dumps(
        plans, sort_keys=True, ensure_ascii=False, allow_nan=False,
    ).encode()).hexdigest()
    batch = {}
    for profile, plan in sorted(plans.items()):
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", profile):
            raise ValueError("Invalid profile name")
        workouts = validate_plan(plan)
        if len(workouts) != 1:
            raise ValueError(f"Profile {profile} must contain exactly one workout")
        source = workouts[0]
        marker = hashlib.sha256(f"{digest}:{profile}".encode()).hexdigest()[:24]
        name = f"[WP-{marker}] {source['name'][:60]}"
        sport = plan["sport"]
        batch[name] = build_workout({**source, "name": name}, sport=sport)
    return digest, batch


def publish_batch(api: WorkoutPublisher, state_path, digest, batch, *, preview=False):
    state = read_object(state_path) if state_path.exists() else {"active": {}, "pending": None}
    active = state["active"]
    pending = state["pending"]
    if pending is None:
        if set(active) == set(batch):
            print("This workout batch was already published.")
            return
        pending = state["pending"] = {"digest": digest, "workouts": {}}
        if not preview:
            write_state(state_path, state)
    elif pending["digest"] != digest:
        raise ValueError("A prior batch is unfinished. Publish its saved run directory again before replacing it.")

    library = existing_workouts(api)
    uploaded = pending["workouts"]
    counts = {"create": 0, "reuse": 0, "retire": 0}
    for name, payload in batch.items():
        matches = library.get(name, [])
        if len(matches) > 1:
            raise ValueError(f"Multiple Garmin workouts match managed name {name!r}")
        if name in uploaded:
            current = api.get_workout_by_id(uploaded[name])
            if not isinstance(current, dict) or current.get("workoutName") != name:
                raise ValueError("A pending workout no longer matches Garmin. Check the Garmin library before retrying.")
            if preview:
                counts["reuse"] += 1
                print(f"Would reuse: {name}")
            continue
        if matches:
            result = matches[0]
        elif preview:
            counts["create"] += 1
            print(f"Would create: {name}")
            continue
        else:
            result = api.upload_workout(payload)
        workout_id = result.get("workoutId") if isinstance(result, dict) else None
        if not str(workout_id).isdigit() or int(workout_id) < 1:
            raise ValueError("Garmin returned no valid workout ID. Check Garmin before retrying.")
        uploaded[name] = str(workout_id)
        if preview:
            counts["reuse"] += 1
            print(f"Would reuse: {name}")
        else:
            write_state(state_path, state)

    # Persist every replacement before retiring any previous template.
    for name, workout_id in list(active.items()):
        if (not re.match(r"^\[WP-[0-9a-f]{24}\] ", name)
                or not str(workout_id).isdigit() or workout_id in uploaded.values()):
            raise ValueError("Managed state contains an unexpected workout reference")
        try:
            current = api.get_workout_by_id(workout_id)
        except GarminConnectNotFoundError:
            current = None
        if current is not None:
            if not isinstance(current, dict) or current.get("workoutName") != name:
                raise ValueError("An old workout no longer matches its marker. It was left in Garmin.")
            if preview:
                counts["retire"] += 1
                print(f"Would retire: {name} (ID {workout_id})")
            else:
                api.delete_workout(workout_id)
        if preview:
            continue
        del active[name]
        write_state(state_path, state)

    if preview:
        print("Preview: {create} to create, {reuse} to reuse, {retire} to retire.".format(**counts))
        return
    write_state(state_path, {"active": uploaded, "pending": None})
    print(f"Published {len(uploaded)} managed workouts and retired the previous batch.")


def inventory_workouts(api: WorkoutPublisher, state_path):
    """Print a read-only inventory and distinguish journal-tracked templates."""
    state = read_object(state_path) if state_path.exists() else {"active": {}, "pending": None}
    active = state.get("active", {})
    pending = state.get("pending")
    if not isinstance(active, dict):
        raise ValueError("Managed state has an invalid active-workout map")
    pending_workouts = pending.get("workouts", {}) if isinstance(pending, dict) else {}
    if not isinstance(pending_workouts, dict):
        raise ValueError("Managed state has an invalid pending-workout map")

    library = existing_workouts(api)
    print("ID\tSPORT\tTRACKING\tNAME")
    counts = {"active": 0, "pending": 0, "marked_untracked": 0, "unmanaged": 0}
    for name, entries in sorted(library.items()):
        for entry in entries:
            workout_id = str(entry.get("workoutId") or "")
            sport = entry.get("sportType")
            sport_key = sport.get("sportTypeKey") if isinstance(sport, dict) else None
            if active.get(name) == workout_id:
                tracking = "active"
            elif pending_workouts.get(name) == workout_id:
                tracking = "pending"
            elif re.match(r"^\[WP-[0-9a-f]{24}\] ", name):
                tracking = "marked_untracked"
            else:
                tracking = "unmanaged"
            counts[tracking] += 1
            print(f"{workout_id}\t{sport_key or 'unknown'}\t{tracking}\t{name}")
    print(
        "Inventory: {total} templates; {active} active-managed, {pending} pending, "
        "{marked_untracked} marked-untracked, {unmanaged} unmanaged.".format(
            total=sum(counts.values()), **counts,
        )
    )


def publish(plans, *, preview=False):
    digest, batch = prepare_batch(plans)
    with upload_lock(TOKEN_DIR):
        publish_batch(open_workout_publisher(), STATE, digest, batch, preview=preview)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path, nargs="?", help="saved planner run directory to publish or retry")
    parser.add_argument("--preview", action="store_true", help="inspect Garmin and report proposed changes")
    parser.add_argument("--inventory", action="store_true",
                        help="list Garmin workout templates and whether this tool tracks them")
    args = parser.parse_args(argv)
    if args.inventory:
        if args.run_dir is not None or args.preview:
            parser.error("--inventory cannot be combined with a run directory or --preview")
    elif args.run_dir is None:
        parser.error("a saved run directory is required unless --inventory is used")
    try:
        if args.inventory:
            with upload_lock(TOKEN_DIR):
                inventory_workouts(open_workout_publisher(), STATE)
            return 0
        profiles = read_object(args.run_dir / "batch.json")["profiles"]
        if not isinstance(profiles, list) or not all(
            isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", name) for name in profiles
        ):
            raise ValueError("Invalid batch profile list")
        publish({name: read_object(args.run_dir / f"{name}.json") for name in profiles}, preview=args.preview)
        return 0
    except (OSError, ValueError, RuntimeError, KeyError, EOFError,
            GarminConnectAuthenticationError, GarminConnectConnectionError,
            GarminConnectTooManyRequestsError, GarminConnectNotFoundError) as exc:
        print(f"Error: {exc}. Check Garmin before retrying.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
