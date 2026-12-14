"""Webcam tests with a fake camera. No hardware or model weights needed."""

import json
import queue
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from ai_engine import run_pipeline
from ai_engine.pipeline import live_session
from ai_engine.pipeline import video_analysis_pipeline as module
from ai_engine.video.webcam_reader import WebcamReader
from tests import test_six_feature_pipeline as six


def image(value=0, width=1280, height=720):
    return np.full((height, width, 3), value, dtype=np.uint8)


class FakeCapture:
    """Delivers only the frames that the test has queued."""

    def __init__(self, frames=(), opened=True):
        self.queue = queue.Queue()
        self.opened = opened
        self.released = False

        for frame in frames:
            self.queue.put(frame)

    def isOpened(self):
        return self.opened

    def read(self):
        try:
            return True, self.queue.get(timeout=0.01)
        except queue.Empty:
            return False, None

    def release(self):
        self.released = True


def camera(fake):
    return mock.patch("cv2.VideoCapture", return_value=fake)


def wait_for(condition):
    deadline = time.monotonic() + 2

    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError("condition not met")

        time.sleep(0.005)


class WebcamReaderTests(unittest.TestCase):

    def test_invalid_settings(self):
        for settings in (
            {"camera_index": -1},
            {"camera_index": "0"},
            {"frame_stride": 0},
            {"target_width": 0},
        ):
            with self.subTest(settings=settings):
                with self.assertRaises(ValueError):
                    WebcamReader(**settings)

    def test_unavailable_camera_is_released(self):
        for fake in (FakeCapture(opened=False), FakeCapture()):
            with camera(fake):
                with self.assertRaises(RuntimeError):
                    WebcamReader(3, read_timeout_seconds=0.1).open()

            self.assertTrue(fake.released)

    def test_acquisition_resize_and_cleanup(self):
        fake = FakeCapture([image(7)])

        with camera(fake) as opened:
            with WebcamReader(2) as reader:
                item = next(reader.frames())

        opened.assert_called_once_with(2)
        self.assertEqual(item["frame"].shape, (480, 853, 3))
        self.assertEqual(item["frame_index"], 0)
        self.assertTrue(fake.released)

    def test_stride_and_monotonic_timestamps(self):
        fake = FakeCapture([image(0)])
        items = []

        with camera(fake), WebcamReader(frame_stride=5) as reader:
            frames = reader.frames()
            items.append(next(frames))

            for batch in (range(1, 6), range(6, 11)):
                for value in batch:
                    fake.queue.put(image(value))

                items.append(next(frames))

        self.assertEqual([i["frame_index"] for i in items], [0, 5, 10])
        self.assertEqual([i["frame"][0, 0, 0] for i in items], [0, 5, 10])
        times = [i["timestamp_seconds"] for i in items]
        self.assertEqual(times, sorted(times))
        self.assertGreaterEqual(times[0], 0)

    def test_slow_consumer_gets_newest_frame(self):
        fake = FakeCapture([image(i) for i in range(21)])

        with camera(fake), WebcamReader(frame_stride=5) as reader:
            wait_for(lambda: reader.captured_frames == 21)
            self.assertEqual(next(reader.frames())["frame_index"], 20)

    def test_camera_lost_during_capture(self):
        fake = FakeCapture([image()])

        with camera(fake):
            with WebcamReader(read_timeout_seconds=0.2) as reader:
                frames = reader.frames()
                next(frames)

                with self.assertRaises(RuntimeError):
                    next(frames)

        self.assertTrue(fake.released)


class LiveSessionTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

        for patcher in (
            mock.patch.object(module, "ObjectTracker", six.ScriptedTracker),
            mock.patch("cv2.imshow"),
            mock.patch("cv2.destroyAllWindows"),
            mock.patch("cv2.getWindowProperty", return_value=1),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

        six.ScriptedTracker.instances = []
        self.pipeline = module.VideoAnalysisPipeline(
            **{**six.CONFIG, "frame_stride": 1}
        )

    def run_frames(self, count, wait_key):
        fake = FakeCapture([image(width=640, height=480)])

        def key(delay):
            fake.queue.put(image(width=640, height=480))
            return wait_key()

        with camera(fake), mock.patch("cv2.waitKey", side_effect=key):
            stats = live_session.run_webcam(
                self.pipeline, 0, self.root / "out"
            )

        return fake, stats

    def test_frames_use_existing_process_frame_until_q(self):
        keys = iter([-1, -1, ord("q")])

        with mock.patch.object(
            self.pipeline, "process_frame",
            wraps=self.pipeline.process_frame,
        ) as process:
            fake, stats = self.run_frames(3, lambda: next(keys))

        self.assertEqual(process.call_count, 3)
        self.assertEqual(stats["processed_frames"], 3)
        self.assertEqual(len(six.ScriptedTracker.instances), 1)
        self.assertTrue(fake.released)

        report = json.loads(
            (Path(stats["session_dir"]) / "unified_events.json").read_text()
        )
        self.assertEqual(report["source_video"], "webcam:0")
        self.assertEqual(report["processing"]["processed_frames"], 3)

    def test_events_and_evidence(self):
        count = iter(range(100))

        _, stats = self.run_frames(
            25, lambda: ord("q") if next(count) == 24 else -1
        )

        session = Path(stats["session_dir"])
        report = json.loads((session / "unified_events.json").read_text())
        self.assertGreater(report["total_events"], 0)

        for event in report["events"]:
            self.assertTrue(
                (session / event["evidence"]["image_path"]).is_file()
            )

    def test_error_releases_camera(self):
        fake = FakeCapture([image()])

        with camera(fake), mock.patch.object(
            self.pipeline, "process_frame", side_effect=ValueError("boom")
        ):
            with self.assertRaises(ValueError):
                live_session.run_webcam(self.pipeline, 0, self.root)

        self.assertTrue(fake.released)


class CommandLineTests(unittest.TestCase):

    def test_file_command_is_unchanged(self):
        args = run_pipeline.parse_args(["a.mp4", "--config", "c.json"])
        self.assertEqual((args.source, args.video), ("file", "a.mp4"))

    def test_webcam_arguments(self):
        base = ["--source", "webcam", "--config", "c.json"]

        self.assertEqual(run_pipeline.parse_args(base).camera_index, 0)
        self.assertEqual(
            run_pipeline.parse_args(
                base + ["--camera-index", "2"]
            ).camera_index, 2
        )

    def test_invalid_combinations(self):
        for argv in (
            ["--config", "c"],
            ["a.mp4", "--source", "webcam", "--config", "c"],
            ["a.mp4", "--camera-index", "1", "--config", "c"],
            ["--source", "webcam", "--camera-index", "-1", "--config", "c"],
        ):
            with self.subTest(argv=argv), mock.patch("sys.stderr"):
                with self.assertRaises(SystemExit):
                    run_pipeline.parse_args(argv)

    def test_main_dispatches_to_webcam(self):
        with mock.patch.object(
            run_pipeline, "VideoAnalysisPipeline"
        ) as pipeline, mock.patch.object(
            run_pipeline, "run_webcam"
        ) as webcam, mock.patch.object(
            run_pipeline, "load_config", return_value={}
        ):
            run_pipeline.main(["--source", "webcam", "--config", "c"])

        webcam.assert_called_once_with(
            pipeline.return_value, camera_index=0, output_dir="outputs"
        )
        pipeline.return_value.run.assert_not_called()


if __name__ == "__main__":
    unittest.main()