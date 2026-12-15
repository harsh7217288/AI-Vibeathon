"""Essential tests for scripts/replay_alerts.py (sound is never played)."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ai_engine.alerts.alert_manager import AlertManager
from scripts import replay_alerts

ROOT = Path(__file__).resolve().parents[2]


def event(event_id, event_type, t, frame):
    return {
        "event_id": event_id,
        "event_type": event_type,
        "track_id": 1,
        "timestamp_seconds": t,
        "details": {},
        "evidence": {"frame_index": frame},
    }


EVENTS = [  # deliberately out of order
    event("E4", "weapon_detected", 16.0, 400),
    event("E1", "weapon_detected", 10.0, 250),
    event("E2", "weapon_detected", 12.0, 300),
    event("E3", "rapid_hand_movement", 13.0, 325),
]


def run(alert_config=None, events=EVENTS):
    clock = replay_alerts.VideoClock()
    manager = AlertManager.from_config(
        alert_config, clock=clock, player=replay_alerts.dry_run_player
    )
    sleeps = []
    results = replay_alerts.replay(
        events, manager, clock, speed=10, sleep=sleeps.append,
        out=lambda *_: None,
    )
    replay_alerts.shutdown(manager)
    return results, sleeps


class ReplayTests(unittest.TestCase):
    def test_order_cooldown_and_default_config(self):
        results, _ = run()
        self.assertEqual([r["event_id"] for r in results],
                         ["E1", "E2", "E3", "E4"])
        self.assertEqual([r["status"] for r in results], [
            "alarm",                # t=10
            "suppressed_cooldown",  # t=12, 2s after
            "suppressed_config",    # rapid_hand_movement off by default
            "alarm",                # t=16, 6s after
        ])

    def test_speed_scales_waiting_not_cooldown(self):
        _, sleeps = run()
        self.assertEqual(sleeps, [0.2, 0.1, 0.3])  # video gaps / 10

    def test_config_disables(self):
        results, _ = run({"enabled": False})
        self.assertTrue(all(r["status"] == "suppressed_config"
                            for r in results))
        results, _ = run({"events": {"rapid_hand_movement": True,
                                     "weapon_detected": False}})
        self.assertEqual([r["status"] for r in results],
                         ["suppressed_config", "suppressed_config",
                          "alarm", "suppressed_config"])

    def test_same_frame_events_share_one_beep(self):
        same = [event("A", "weapon_detected", 5.0, 100),
                event("B", "potential_fighting_motion", 5.0, 100)]
        results, _ = run(events=same)
        self.assertEqual([r["status"] for r in results],
                         ["alarm", "covered"])


class ScriptTests(unittest.TestCase):
    def test_cli_leaves_json_unchanged_and_avoids_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "unified_events.json"
            path.write_text(json.dumps({"events": EVENTS}), encoding="utf-8")
            before = hashlib.sha256(path.read_bytes()).hexdigest()

            code = (
                "import sys; from scripts import replay_alerts as r; "
                f"r.main([{str(path)!r}, '--speed', '1000', '--dry-run']); "
                "bad = [m for m in ('cv2', 'ultralytics', 'torch') "
                "if m in sys.modules] + "
                "[m for m in sys.modules if m.startswith("
                "'ai_engine.pipeline') or m.startswith('ai_engine.tracking')"
                " or m.startswith('ai_engine.detection')]; "
                "print('LEAKED', bad); sys.exit(1 if bad else 0)"
            )
            proc = subprocess.run(
                [sys.executable, "-c", code], cwd=ROOT,
                capture_output=True, text=True,
            )

            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("alarms triggered:           2", proc.stdout)
            self.assertEqual(
                before, hashlib.sha256(path.read_bytes()).hexdigest()
            )


if __name__ == "__main__":
    unittest.main()
