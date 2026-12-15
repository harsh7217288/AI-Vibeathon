"""Essential AlertManager tests. Sound playback is MOCKED here."""

import threading
import time
import unittest
from unittest import mock

from ai_engine.alerts.alert_manager import AlertManager
from ai_engine.events.event_manager import EventManager


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class Recorder:
    """Mock player: records calls, optionally blocks until released."""

    def __init__(self, block=False):
        self.calls = []
        self.started = threading.Event()
        self.release = threading.Event()
        self.block = block

    def __call__(self, frequency, duration_ms):
        self.calls.append((frequency, duration_ms))
        self.started.set()
        if self.block:
            self.release.wait(5)


def ev(event_type):
    return {"event_type": event_type, "track_id": 1}


def wait_idle(manager):
    for _ in range(200):
        if not manager._playing:
            return
        time.sleep(0.01)
    raise AssertionError("player never finished")


class AlertManagerTests(unittest.TestCase):
    def make(self, player=None, **kwargs):
        self.clock = FakeClock()
        self.player = player or Recorder()
        return AlertManager(player=self.player, clock=self.clock, **kwargs)

    def test_weapon_triggers(self):
        m = self.make()
        self.assertTrue(m.handle_events([ev("weapon_detected")]))
        wait_idle(m)
        self.assertEqual(self.player.calls, [(1000, 2500)])

    def test_fighting_motion_triggers(self):
        m = self.make()
        self.assertTrue(m.handle_events([ev("potential_fighting_motion")]))
        wait_idle(m)
        self.assertEqual(len(self.player.calls), 1)

    def test_rapid_hand_and_other_events_silent_by_default(self):
        m = self.make()
        for t in ("rapid_hand_movement", "intrusion", "crowd_density"):
            self.assertFalse(m.handle_events([ev(t)]))
        self.assertEqual(self.player.calls, [])

    def test_disable_settings(self):
        for kwargs in (
            {"enabled": False},
            {"sound_enabled": False},
            {"events": {"weapon_detected": False}},
        ):
            m = self.make(**kwargs)
            self.assertFalse(m.handle_events([ev("weapon_detected")]))
            self.assertEqual(self.player.calls, [], kwargs)

    def test_event_can_be_enabled(self):
        m = self.make(events={"rapid_hand_movement": True})
        self.assertTrue(m.handle_events([ev("rapid_hand_movement")]))

    def test_cooldown_blocks_repeat_then_allows(self):
        m = self.make(cooldown_seconds=5)
        self.assertTrue(m.handle_events([ev("weapon_detected")]))
        wait_idle(m)
        self.clock.now += 4.9
        self.assertFalse(m.handle_events([ev("weapon_detected")]))
        self.clock.now += 0.2
        self.assertTrue(m.handle_events([ev("weapon_detected")]))
        wait_idle(m)
        self.assertEqual(len(self.player.calls), 2)

    def test_no_overlap_while_playing(self):
        m = self.make(player=Recorder(block=True), cooldown_seconds=0)
        self.assertTrue(m.handle_events([ev("weapon_detected")]))
        self.player.started.wait(2)
        self.assertFalse(m.handle_events([ev("weapon_detected")]))
        self.player.release.set()
        wait_idle(m)
        self.assertEqual(len(self.player.calls), 1)

    def test_playback_does_not_block(self):
        m = self.make(player=Recorder(block=True))
        began = time.perf_counter()
        m.handle_events([ev("weapon_detected")])
        self.assertLess(time.perf_counter() - began, 0.2)
        self.player.release.set()
        wait_idle(m)

    def test_playback_error_is_swallowed(self):
        def broken(*_):
            raise OSError("no audio device")

        m = self.make(player=broken)
        with mock.patch("builtins.print"):
            self.assertTrue(m.handle_events([ev("weapon_detected")]))
            wait_idle(m)
        self.assertFalse(m._playing)

    def test_malformed_events_do_not_raise(self):
        m = self.make()
        self.assertFalse(m.handle_events([None]))

    def test_config_validation(self):
        with self.assertRaises(ValueError):
            AlertManager.from_config({"bogus": 1})
        with self.assertRaises(ValueError):
            AlertManager(cooldown_seconds=-1)


class RecordingUnaffectedTests(unittest.TestCase):
    RAW = [
        {"event_type": "weapon_detected", "track_id": 3, "confidence": 0.9},
        {"event_type": "rapid_hand_movement", "track_id": 4},
    ]

    @staticmethod
    def strip(events):
        return [
            {k: v for k, v in e.items() if k != "detected_at_utc"}
            for e in events
        ]

    def record(self, alert_manager):
        manager = EventManager()
        recorded = manager.add_events(
            [dict(e) for e in self.RAW], frame_index=7, timestamp_seconds=1.5
        )
        if alert_manager is not None:
            alert_manager.handle_events(recorded)
        return self.strip(manager.get_events())

    def test_recording_identical_with_alarm_on_off_or_failing(self):
        baseline = self.record(None)

        player = Recorder()
        on = AlertManager(player=player)
        self.assertEqual(self.record(on), baseline)
        wait_idle(on)
        self.assertEqual(len(player.calls), 1)

        off = AlertManager(enabled=False, player=Recorder())
        self.assertEqual(self.record(off), baseline)

        def broken(*_):
            raise RuntimeError("boom")

        failing = AlertManager(player=broken)
        with mock.patch("builtins.print"):
            self.assertEqual(self.record(failing), baseline)
            wait_idle(failing)

    def test_alerts_key_not_passed_to_pipeline_constructor(self):
        from ai_engine.tests._helpers import run_pipeline_module

        with run_pipeline_module() as run_pipeline:
            self._check_routing(run_pipeline)

    def _check_routing(self, run_pipeline):
        config = {
            "model_path": "x.pt",
            "alerts": {"enabled": False},
        }
        with mock.patch.object(run_pipeline, "load_config",
                               return_value=config), \
            mock.patch.object(run_pipeline,
                              "VideoAnalysisPipeline") as pipeline_cls:
            run_pipeline.main(["video.mp4", "--config", "c.json"])

        pipeline_cls.assert_called_once_with(model_path="x.pt")
        attached = pipeline_cls.return_value.alert_manager
        self.assertIsInstance(attached, AlertManager)
        self.assertFalse(attached.enabled)


if __name__ == "__main__":
    unittest.main()
