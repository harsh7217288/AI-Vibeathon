
"""
Smoke tests with real weights. They prove the models load and run on CPU;
they do NOT measure detection accuracy.

Model weights are stored in the project's models/ directory.
"""

import unittest
from pathlib import Path

import cv2
import ultralytics
from ultralytics import YOLO

from ai_engine.rules.hand_movement_detector import HandMovementDetector
from ai_engine.rules.weapon_detector import WeaponDetectionModule


ROOT = Path(__file__).resolve().parents[1]
POSE = ROOT / "models" / "yolo11n-pose.pt"
WEAPON = ROOT / "models" / "weapon_yolo11n.pt"
IMAGE = Path(ultralytics.__file__).parent / "assets" / "bus.jpg"


class RealModelTests(unittest.TestCase):

    @unittest.skipUnless(POSE.exists(), "pose weights not available")
    def test_pose_keypoints_match_person_boxes(self):
        frame = cv2.imread(str(IMAGE))
        detector = HandMovementDetector(YOLO(str(POSE)))
        poses = detector._extract_poses(frame)
        people = [
            {"track_id": i, "class_name": "person", "bbox": box}
            for i, (box, _) in enumerate(poses, 1)
        ]

        self.assertGreaterEqual(len(poses), 3)
        self.assertEqual(len(poses[0][1]), 17)
        self.assertGreaterEqual(len(detector.associate(poses, people)), 3)
        self.assertEqual(detector.process(people, 0.0, frame), [])

    @unittest.skipUnless(WEAPON.exists(), "weapon weights not available")
    def test_weapon_model_loads_and_runs(self):
        module = WeaponDetectionModule(YOLO(str(WEAPON)))
        frame = cv2.imread(str(IMAGE))

        self.assertEqual(module.class_ids, [0, 1, 2])

        for time in (0.0, 0.5, 1.0):
            module.process([], time, frame)


if __name__ == "__main__":
    unittest.main()
