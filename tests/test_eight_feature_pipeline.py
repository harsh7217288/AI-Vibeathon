"""
Eight modules through one pipeline.

Video, VideoReader, rules, EventManager and outputs are real. The tracker
and the two optional models are scripted, so results are exact.
"""

import json
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np

from ai_engine.pipeline import video_analysis_pipeline as module
from tests import test_six_feature_pipeline as six
from tests.test_weapon_detector import Box, FakeModel


ALL_TYPES, CONFIG = six.ALL_TYPES, six.CONFIG
NEW_TYPES = {"weapon_detected", "rapid_hand_movement"}


class FakePoseModel:
    """The wrist of track 1 (at x=80, feet y=200) swings for one second."""

    task = "pose"

    def __init__(self):
        self.calls = 0

    def predict(self, **kwargs):
        index = self.calls
        self.calls += 1
        points = [[0.0, 0.0, 0.0] for _ in range(17)]
        points[5] = [70.0, 140.0, 0.9]
        points[6] = [90.0, 140.0, 0.9]
        x = 90 + (min(index - 20, 10) * 20 if index > 20 else 0)
        points[10] = [float(x), 160.0, 0.9]
        result = mock.Mock()
        result.boxes.xyxy.tolist.return_value = [[65, 120, 95, 200]]
        result.keypoints.data.tolist.return_value = [points]
        return [result]


class EightFeaturePipelineTests(unittest.TestCase):

    def setUp(self):
        six.SixFeaturePipelineTests.setUp(self)
        self.weights = self.root / "weights.pt"
        self.weights.write_bytes(b"placeholder")
        self.models = {
            "weapon.pt": FakeModel(Box(1, 0.9, [300, 100, 340, 130])),
            "pose.pt": FakePoseModel(),
        }

        for name in self.models:
            (self.root / name).write_bytes(b"placeholder")

        patcher = mock.patch.object(
            module, "YOLO", lambda path: self.models[Path(path).name]
        )
        self.yolo = patcher.start()
        self.addCleanup(patcher.stop)

    def config(self, **extra):
        return {
            **CONFIG,
            "weapon": {"model_path": str(self.root / "weapon.pt")},
            "hand_movement": {
                "pose_model_path": str(self.root / "pose.pt")
            },
            **extra,
        }

    def analyse(self, config, name="out"):
        pipeline = module.VideoAnalysisPipeline(**config)
        output = self.root / name
        return pipeline, pipeline.run(self.video, output), output

    def test_all_eight_share_one_pass_and_event_manager(self):
        with mock.patch.object(
            module, "VideoReader", wraps=module.VideoReader
        ) as reader:
            pipeline, summary, output = self.analyse(self.config())

        self.assertEqual(reader.call_count, 1)
        self.assertEqual(len(six.ScriptedTracker.instances), 1)
        self.assertEqual(len(pipeline.active_detectors()), 8)
        self.assertEqual(
            set(summary["event_counts"]), ALL_TYPES | NEW_TYPES
        )
        self.assertEqual(summary["total_events"], 9)
        self.assertEqual(summary["events"], pipeline.event_manager.events)
        self.assertEqual(
            [e["event_id"] for e in summary["events"]],
            [f"EVT-{i:06d}" for i in range(1, 10)],
        )
        self.assertEqual(len(summary["enabled_features"]), 8)
        self.assertNotIn("unavailable_features", summary)

        report = json.loads((output / "unified_events.json").read_text())

        for event in report["events"]:
            self.assertEqual(set(event), {
                "event_id", "event_type", "track_id", "timestamp_seconds",
                "detected_at_utc", "details", "evidence",
            })
            self.assertGreaterEqual(event["timestamp_seconds"], 0)
            self.assertTrue(
                (output / event["evidence"]["image_path"]).is_file()
            )

        self.assertTrue((output / "unified_analysis.mp4").stat().st_size)

    def test_repeated_runs_start_fresh(self):
        pipeline, first, _ = self.analyse(self.config())
        self.models["pose.pt"].calls = 0
        second = pipeline.run(self.video, self.root / "again")

        self.assertEqual(first["event_counts"], second["event_counts"])

    def test_disabled_modules_load_and_run_nothing(self):
        _, summary, _ = self.analyse(self.config(enabled_features={
            "weapon_detection": False, "hand_movement": False,
        }))

        self.assertEqual(set(summary["event_counts"]), ALL_TYPES)
        self.assertEqual(self.models["weapon.pt"].calls, [])
        self.assertEqual(self.models["pose.pt"].calls, 0)

    def test_six_feature_report_has_no_new_keys(self):
        _, summary, _ = self.analyse(CONFIG)

        self.assertEqual(len(summary["enabled_features"]), 6)

    def test_missing_weights_do_not_break_other_modules(self):
        for path in (str(self.root / "absent.pt"), str(self.root)):
            with self.subTest(path=path):
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    _, summary, _ = self.analyse(self.config(
                        weapon={"model_path": path},
                        hand_movement={"pose_model_path": path},
                    ))

                self.assertEqual(set(summary["event_counts"]), ALL_TYPES)
                self.assertEqual(
                    set(summary["unavailable_features"]),
                    {"weapon_detection", "hand_movement"},
                )
                self.assertEqual(len(caught), 2)

    def test_invalid_configuration_fails_clearly(self):
        for extra in (
            {"weapon": {}},
            {"weapon": None,
             "enabled_features": {"weapon_detection": True}},
            {"weapon": {"model_path": "x", "typo": 1}},
            {"hand_movement": {"rapid_movement_threshold": -1}},
        ):
            with self.subTest(extra=extra):
                with self.assertRaises((ValueError, TypeError)):
                    module.VideoAnalysisPipeline(**self.config(**extra))

    def test_process_frame_interface(self):
        pipeline = module.VideoAnalysisPipeline(**self.config())
        pipeline.initialize_rules(640, 480)
        tracks, events = pipeline.process_frame(
            np.zeros((480, 640, 3), dtype=np.uint8), 0.0
        )

        self.assertTrue(tracks)
        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()
