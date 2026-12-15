"""Weapon module tests with a mocked model (no real-model validation)."""

import unittest

import numpy as np

from ai_engine.events.event_manager import EventManager
from ai_engine.rules.weapon_detector import WeaponDetectionModule


FRAME = np.zeros((480, 640, 3), dtype=np.uint8)


class Value:
    def __init__(self, value):
        self.value = value

    def item(self):
        return self.value

    def tolist(self):
        return self.value


class Box:
    def __init__(self, class_id, confidence, xyxy):
        self.cls = Value(class_id)
        self.conf = Value(confidence)
        self.xyxy = [Value(xyxy)]


class FakeModel:
    task = "detect"
    names = {0: "Knife", 1: "Pistol", 2: "Rifle"}

    def __init__(self, *boxes):
        self.boxes = list(boxes)
        self.calls = []

    def predict(self, **kwargs):
        self.calls.append(kwargs)
        result = type("Result", (), {})()
        result.names = self.names
        result.boxes = self.boxes
        return [result]


PISTOL = Box(1, 0.9, [100, 100, 140, 130])


def run(module, times, tracks=()):
    events = []

    for time in times:
        events += module.process(list(tracks), time, FRAME)

    return events


class WeaponTests(unittest.TestCase):

    def test_class_mapping_is_by_name(self):
        module = WeaponDetectionModule(
            FakeModel(), classes=["pistol", "knife"])
        self.assertEqual(module.class_ids, [1, 0])

    def test_unsupported_class_or_task_rejected(self):
        with self.assertRaises(ValueError):
            WeaponDetectionModule(FakeModel(), classes=["grenade"])

        model = FakeModel()
        model.task = "pose"

        with self.assertRaises(ValueError):
            WeaponDetectionModule(model)

    def test_invalid_settings(self):
        for settings in (
            {"classes": []},
            {"confidence_threshold": 0},
            {"confirmation_frames": 0},
            {"confirmation_frames": 5, "confirmation_window_seconds": 1},
        ):
            with self.subTest(settings=settings):
                with self.assertRaises(ValueError):
                    WeaponDetectionModule(**settings)

    def test_confirmation_and_no_duplicates(self):
        module = WeaponDetectionModule(FakeModel(PISTOL))

        self.assertEqual(run(module, [0.0, 0.5]), [])
        events = run(module, [1.0])
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "weapon_detected")
        self.assertEqual(events[0]["weapon_class"], "pistol")
        self.assertEqual(events[0]["bbox"], [100, 100, 140, 130])
        self.assertEqual(events[0]["reference_point"], (120, 115))
        self.assertEqual(run(module, [1.5, 2.0, 2.5, 3.0]), [])

    def test_insufficient_confirmation(self):
        model = FakeModel(PISTOL)
        module = WeaponDetectionModule(model)
        run(module, [0.0, 0.5])
        model.boxes = []
        run(module, [1.0, 2.0, 3.0, 4.0])
        model.boxes = [PISTOL]

        self.assertEqual(run(module, [4.5]), [])

    def test_new_event_after_clear_period(self):
        model = FakeModel(PISTOL)
        module = WeaponDetectionModule(model, clear_seconds=2)
        self.assertEqual(len(run(module, [0, 0.5, 1])), 1)
        self.assertEqual(len(run(module, [10, 10.5, 11])), 1)

    def test_threshold_and_class_filter(self):
        model = FakeModel(Box(1, 0.2, [1, 1, 20, 20]))
        module = WeaponDetectionModule(model, classes=["pistol"])
        self.assertEqual(run(module, [0, 0.5, 1]), [])
        self.assertEqual(model.calls[0]["conf"], 0.5)
        self.assertEqual(model.calls[0]["classes"], [1])
        self.assertEqual(model.calls[0]["device"], "cpu")

    def test_inference_is_sampled(self):
        model = FakeModel()
        run(WeaponDetectionModule(model), [i / 10 for i in range(20)])
        self.assertEqual(len(model.calls), 4)

    def test_nearby_person_and_event_manager(self):
        person = {
            "track_id": 7, "class_name": "person", "bbox": [80, 50, 180, 300]
        }
        events = run(
            WeaponDetectionModule(FakeModel(PISTOL)), [0, 0.5, 1], [person]
        )
        stored = EventManager().add_events(events, 30, 1.0)[0]

        self.assertIsNone(stored["track_id"])
        self.assertEqual(stored["details"]["nearby_person_track_id"], 7)
        self.assertEqual(stored["evidence"]["reference_point"], (120, 115))


if __name__ == "__main__":
    unittest.main()
