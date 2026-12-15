"""Hand movement tests with synthetic keypoint sequences."""

import unittest
from unittest import mock

import numpy as np

from ai_engine.events.event_manager import EventManager
from ai_engine.rules.hand_movement_detector import HandMovementDetector


FRAME = np.zeros((480, 640, 3), dtype=np.uint8)
DT = 0.1


def person(track_id, x):
    return {
        "track_id": track_id,
        "class_name": "person",
        "bbox": [x - 40, 100, x + 40, 300],
    }


def pose(x, wrist=(20, 90), elbow=(20, 50), confidence=0.9):
    """Keypoints with offsets from the right shoulder for the right arm."""
    points = [[0.0, 0.0, 0.0] for _ in range(17)]
    points[5] = [x - 20, 140, 0.9]
    points[6] = [x + 20, 140, 0.9]
    points[8] = [x + 20 + elbow[0], 140 + elbow[1], confidence]
    points[10] = [x + 20 + wrist[0], 140 + wrist[1], confidence]
    return points


GUARD = {"wrist": (20, 0), "elbow": (-5, 40)}
PUNCH = {"wrist": (90, 0), "elbow": (45, 3)}


def run(detector, arm_positions, people=None, start=0.0):
    """Feed one arm position per step for person 1 at x=200."""
    people = people or [person(1, 200)]
    events = []

    for index, arm in enumerate(arm_positions):
        poses = [(people[0]["bbox"], pose(200, **arm))]

        with mock.patch.object(
            detector, "_extract_poses", return_value=poses
        ):
            events += detector.process(people, start + index * DT, FRAME)

    return events


def detector(**settings):
    model = mock.Mock(task="pose")
    return HandMovementDetector(model, **settings)


def types(events):
    return [event["event_type"] for event in events]


class HandMovementTests(unittest.TestCase):

    def test_model_validation(self):
        with self.assertRaises(ValueError):
            HandMovementDetector(mock.Mock(task="detect"))

        with self.assertRaises(ValueError):
            HandMovementDetector(inference_interval_seconds=1.0)

    def test_keypoint_extraction(self):
        model = mock.Mock(task="pose")
        result = mock.Mock()
        result.boxes.xyxy.tolist.return_value = [[1, 2, 3, 4]]
        result.keypoints.data.tolist.return_value = [pose(200)]
        model.predict.return_value = [result]

        poses = HandMovementDetector(model)._extract_poses(FRAME)

        self.assertEqual(poses, [([1, 2, 3, 4], pose(200))])
        self.assertEqual(model.predict.call_args.kwargs["device"], "cpu")

    def test_association_uses_existing_ids(self):
        people = [person(4, 100), person(9, 400)]
        poses = [(people[1]["bbox"], "b"), (people[0]["bbox"], "a")]

        self.assertEqual(
            detector().associate(poses, people), {9: "b", 4: "a"}
        )

    def test_ambiguous_or_distant_pose_is_skipped(self):
        people = [person(1, 200), person(2, 210)]
        between = [105 + 60, 100, 165 + 80, 300]

        self.assertEqual(detector().associate([(between, "p")], people), {})
        self.assertEqual(
            detector().associate([([500, 0, 550, 50], "p")], people), {}
        )

    def test_velocity_and_acceleration(self):
        subject = detector()
        run(subject, [{"wrist": (x, 0)} for x in (0, 20, 60)])
        samples = subject.track_states[1]["arms"]["right"]["samples"]

        self.assertAlmostEqual(samples[1]["speed"], 20 / 200 / DT)
        self.assertAlmostEqual(samples[2]["speed"], 40 / 200 / DT)
        self.assertAlmostEqual(samples[2]["acceleration"], 10.0)

    def test_history_is_bounded(self):
        subject = detector(movement_history_duration=0.5)
        run(subject, [{}] * 50)

        self.assertLessEqual(
            len(subject.track_states[1]["arms"]["right"]["samples"]), 6
        )

    def test_still_and_walking_raise_nothing(self):
        self.assertEqual(run(detector(), [{}] * 20), [])

        subject = detector()

        for index in range(20):
            x = 100 + 40 * index
            walker = [person(1, x)]

            with mock.patch.object(
                subject, "_extract_poses",
                return_value=[(walker[0]["bbox"], pose(x))],
            ):
                self.assertEqual(
                    subject.process(walker, index * DT, FRAME), []
                )

    def test_rapid_movement_once(self):
        swing = [{"wrist": (x, 0)} for x in (0, 50, 100, 150, 200, 250, 300)]

        self.assertEqual(
            types(run(detector(), swing)), ["rapid_hand_movement"]
        )

    def test_insufficient_history(self):
        swing = [{"wrist": (x, 0)} for x in (0, 50, 100)]

        self.assertEqual(run(detector(), swing), [])

    def test_repetitive_movement(self):
        waving = [{"wrist": (20 * (i % 2), 0)} for i in range(12)]
        events = run(detector(), waving)

        self.assertEqual(types(events), ["rapid_hand_movement"])
        self.assertEqual(events[0]["movement_pattern"], "repetitive")

    def test_strikes_need_a_nearby_person(self):
        punches = [GUARD, PUNCH, GUARD, PUNCH, GUARD]
        pair = [person(1, 200), person(2, 300)]

        events = run(detector(), punches, pair)
        self.assertIn("potential_fighting_motion", types(events))
        fighting = events[types(events).index("potential_fighting_motion")]
        self.assertEqual(fighting["track_id"], 1)
        self.assertEqual(fighting["nearby_person_track_id"], 2)

        self.assertNotIn(
            "potential_fighting_motion", types(run(detector(), punches))
        )

    def test_one_strike_is_not_fighting(self):
        pair = [person(1, 200), person(2, 300)]

        self.assertNotIn(
            "potential_fighting_motion",
            types(run(detector(), [GUARD, PUNCH, PUNCH, PUNCH], pair)),
        )

    def test_missing_or_low_confidence_keypoints(self):
        swing = [
            {"wrist": (x, 0), "confidence": 0.1}
            for x in range(0, 400, 50)
        ]

        self.assertEqual(run(detector(), swing), [])

    def test_tracking_loss_does_not_create_speed(self):
        subject = detector()
        run(subject, [{"wrist": (0, 0)}])
        run(subject, [{"wrist": (90, 0)}], start=2.0)

        samples = subject.track_states[1]["arms"]["right"]["samples"]
        self.assertEqual(samples[-1]["speed"], 0.0)

        subject.process([], 20.0, FRAME)
        self.assertEqual(subject.track_states, {})

    def test_no_inference_without_people(self):
        subject = detector()
        subject.process([], 0.0, FRAME)
        subject.model.predict.assert_not_called()

    def test_event_manager(self):
        swing = [{"wrist": (x, 0)} for x in range(0, 350, 50)]
        stored = EventManager().add_events(
            run(detector(), swing), 3, 0.3
        )[0]

        self.assertEqual(stored["track_id"], 1)
        self.assertIn("peak_wrist_speed", stored["details"])


if __name__ == "__main__":
    unittest.main()
