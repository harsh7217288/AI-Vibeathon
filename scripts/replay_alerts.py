"""
Replay a recorded unified_events.json through the real AlertManager.

No camera, YOLO, ByteTrack or VideoAnalysisPipeline is used. Events are fed
to AlertManager.handle_events() exactly as the live pipeline does (one call
per frame's events), in timestamp order.

Time model: the AlertManager clock is driven by the *recorded video time*, so
the 5-second cooldown is judged on the event timeline whatever --speed is.
Real waiting between events is (video gap / speed). Beep playback itself still
takes real time, so at high speeds a later event can find the previous beep
still playing; that is reported separately from the cooldown.

Usage (from the project root):
    python scripts\\replay_alerts.py unified_events.json
    python scripts\\replay_alerts.py unified_events.json --config ai_engine\\pipeline_config.eight_features.example.json --speed 10
    python scripts\\replay_alerts.py unified_events.json --dry-run --speed 100
"""

import argparse
import json
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai_engine.alerts.alert_manager import AlertManager  # noqa: E402

ALARM_THREAD_NAME = "nexusvision-alarm"


class VideoClock:
    """Clock for AlertManager that reports recorded video time."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def load_events(path):
    """Return the event records from a unified_events.json report."""
    with open(path, encoding="utf-8") as file:
        data = json.load(file)

    events = data.get("events") if isinstance(data, dict) else data

    if not isinstance(events, list):
        raise ValueError(f"{path}: no 'events' list found")

    for event in events:
        if "event_type" not in event or "timestamp_seconds" not in event:
            raise ValueError(
                f"{path}: event without event_type/timestamp_seconds: "
                f"{event.get('event_id', event)}"
            )

    return events


def load_alert_config(path):
    """Return the optional top-level "alerts" block of a pipeline config.

    Same convention as run_pipeline: alert settings live under "alerts".
    """
    if path is None:
        return None

    with open(path, encoding="utf-8") as file:
        return json.load(file).get("alerts")


def config_suppression(manager, event_type):
    """Why configuration alone silences this event type, or None."""
    if not manager.enabled:
        return "global alarm disabled"

    if not manager.sound_enabled:
        return "sound muted"

    if not manager.events.get(event_type, False):
        return "event type not enabled in alerts.events"

    return None


def group_by_frame(events):
    """Timestamp-ordered batches, one per frame (as the live loop emits)."""
    ordered = sorted(
        events,
        key=lambda e: (
            e["timestamp_seconds"],
            e.get("evidence", {}).get("frame_index", 0),
            e.get("event_id", ""),
        ),
    )
    batches = []

    for event in ordered:
        key = (
            event["timestamp_seconds"],
            event.get("evidence", {}).get("frame_index"),
        )

        if batches and batches[-1][0] == key:
            batches[-1][1].append(event)
        else:
            batches.append((key, [event]))

    return [(key[0], batch) for key, batch in batches]


def replay(events, manager, clock, speed=1.0, sleep=time.sleep, out=print):
    """Feed events to manager.handle_events(); return per-event results."""
    if speed <= 0:
        raise ValueError("speed must be greater than 0")

    results = []
    previous_time = None
    last_alarm_time = None

    for video_time, batch in group_by_frame(events):
        if previous_time is not None:
            sleep(max(0.0, video_time - previous_time) / speed)

        previous_time = video_time
        clock.now = video_time

        eligible = [
            e for e in batch
            if config_suppression(manager, e["event_type"]) is None
        ]
        triggered = manager.handle_events(batch)

        if triggered:
            last_alarm_time = video_time

        for event in batch:
            reason = config_suppression(manager, event["event_type"])

            if reason is not None:
                status, detail = "suppressed_config", reason
            elif triggered and event is eligible[0]:
                status, detail = "alarm", "beep started"
            elif triggered:
                status, detail = "covered", "same frame as the alarm above"
            elif (
                last_alarm_time is not None
                and video_time - last_alarm_time < manager.cooldown_seconds
            ):
                remaining = manager.cooldown_seconds - (
                    video_time - last_alarm_time
                )
                status = "suppressed_cooldown"
                detail = f"cooldown, {remaining:.1f}s remaining"
            else:
                status = "suppressed_playing"
                detail = "previous beep still playing (or alarm error)"

            results.append(
                {
                    "event_id": event.get("event_id", "?"),
                    "event_type": event["event_type"],
                    "timestamp_seconds": event["timestamp_seconds"],
                    "triggered": status == "alarm",
                    "status": status,
                    "detail": detail,
                }
            )
            out(
                f"{results[-1]['event_id']}  "
                f"{event['event_type']:<30} "
                f"t={event['timestamp_seconds']:>9.2f}s  "
                f"alarm={'YES' if status == 'alarm' else 'no ':<3}  "
                f"{detail}"
            )

    return results


def shutdown(manager):
    """Wait for any beep in progress. AlertManager has no stop method; its
    worker is a daemon thread that ends on its own after duration_ms."""
    timeout = manager.duration_ms / 1000 + 1.0

    for thread in threading.enumerate():
        if thread.name == ALARM_THREAD_NAME and thread.is_alive():
            thread.join(timeout)


def dry_run_player(frequency_hz, duration_ms):
    """Silent stand-in passed through AlertManager's own player= seam."""


def summarize(results, out=print):
    def count(status): return sum(r["status"] == status for r in results)

    out("\n========== REPLAY SUMMARY ==========")
    out(f"events replayed:            {len(results)}")
    out(f"alarms triggered:           {count('alarm')}")
    out(f"covered by same-frame beep: {count('covered')}")
    out(f"suppressed by configuration:{count('suppressed_config'):>3}")
    out(f"suppressed by cooldown:     {count('suppressed_cooldown')}")
    out(f"suppressed, beep playing:   {count('suppressed_playing')}")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Replay unified_events.json through AlertManager."
    )
    parser.add_argument("events_json", help="Path to unified_events.json")
    parser.add_argument(
        "--config",
        help="Pipeline JSON config; its 'alerts' block is used "
        "(defaults apply if omitted or absent)",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Replay speed multiplier (1 = real time, 10 = 10x faster)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Silent: do not play sound (logic is still the real AlertManager)",
    )
    args = parser.parse_args(argv)

    if args.speed <= 0:
        parser.error("--speed must be greater than 0")

    return args


def main(argv=None):
    args = parse_args(argv)
    events = load_events(args.events_json)
    clock = VideoClock()

    overrides = {"clock": clock}

    if args.dry_run:
        overrides["player"] = dry_run_player

    manager = AlertManager.from_config(
        load_alert_config(args.config), **overrides
    )

    print(
        f"Replaying {len(events)} events at {args.speed}x | "
        f"enabled={manager.enabled} sound={manager.sound_enabled} "
        f"duration={manager.duration_ms}ms "
        f"cooldown={manager.cooldown_seconds}s "
        f"alarm events={[k for k, v in manager.events.items() if v]}"
        f"{' | DRY RUN (no sound)' if args.dry_run else ''}\n"
    )

    results = []

    try:
        results = replay(events, manager, clock, speed=args.speed)
    except KeyboardInterrupt:
        print("\nReplay interrupted.")
    finally:
        shutdown(manager)

    summarize(results)
    return results


if __name__ == "__main__":
    main()
