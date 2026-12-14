"""
Live camera capture that yields the same frame dictionaries as VideoReader.

A background thread drains the camera and keeps only the newest selected
frame. When processing is slower than the camera, old frames are dropped
instead of queueing up, so the picture does not fall behind.
"""

import threading
import time

import cv2

from ai_engine.video.video_reader import resize_to_fit


class WebcamReader:

    def __init__(
        self,
        camera_index=0,
        target_width=854,
        target_height=480,
        frame_stride=5,
        read_timeout_seconds=5.0,
    ):
        if not isinstance(camera_index, int) or camera_index < 0:
            raise ValueError("camera_index must be a non-negative integer")

        if frame_stride < 1:
            raise ValueError("frame_stride must be at least 1")

        if target_width < 1 or target_height < 1:
            raise ValueError("Target dimensions must be positive")

        self.camera_index = camera_index
        self.target_width = target_width
        self.target_height = target_height
        self.frame_stride = frame_stride
        self.read_timeout_seconds = read_timeout_seconds

        self.cap = None
        self.captured_frames = 0
        self._thread = None
        self._condition = threading.Condition()
        self._stop = threading.Event()
        self._latest = None
        self._error = None
        self._start_time = None
        self._last_time = None

    def open(self):
        """Open the camera and confirm that it delivers a frame."""
        cap = cv2.VideoCapture(self.camera_index)
        success, frame = False, None

        if cap.isOpened():
            # Some cameras return empty reads while warming up.
            deadline = time.monotonic() + self.read_timeout_seconds

            while not success and time.monotonic() < deadline:
                success, frame = cap.read()

                if not success:
                    time.sleep(0.05)

        if not success:
            cap.release()
            raise RuntimeError(
                f"Camera {self.camera_index} is unavailable. Check the "
                "index, camera permissions, and that no other app is using it."
            )

        self.cap = cap
        self.captured_frames = 0
        self._latest = None
        self._error = None
        self._stop.clear()
        self._start_time = time.monotonic()
        self._store(frame)

        self._thread = threading.Thread(target=self._capture, daemon=True)
        self._thread.start()

        return self

    def _store(self, frame):
        now = time.monotonic()

        with self._condition:
            index = self.captured_frames
            self.captured_frames += 1
            self._last_time = now

            if index % self.frame_stride == 0:
                self._latest = (index, now - self._start_time, frame)
                self._condition.notify_all()

    def _capture(self):
        cap = self.cap
        failing_since = None

        try:
            while not self._stop.is_set():
                success, frame = cap.read()

                if success:
                    failing_since = None
                    self._store(frame)
                    continue

                failing_since = failing_since or time.monotonic()

                if (
                    time.monotonic() - failing_since
                    >= self.read_timeout_seconds
                ):
                    raise RuntimeError("Camera stopped delivering frames")

                time.sleep(0.02)

        except Exception as error:
            self._error = error

        finally:
            # Released by the thread that reads, never during a read.
            cap.release()

            with self._condition:
                self._condition.notify_all()

    def frames(self):
        """Yield the newest selected frame until the camera is closed."""
        if self._thread is None:
            raise RuntimeError("Camera is not open")

        waiting_since = time.monotonic()

        while not self._stop.is_set():
            with self._condition:
                if self._latest is None and self._error is None:
                    self._condition.wait(0.1)

                item, self._latest = self._latest, None

            if item is None:
                if self._error is not None:
                    raise RuntimeError(str(self._error))

                if (
                    time.monotonic() - waiting_since
                    > self.read_timeout_seconds
                ):
                    raise RuntimeError("Timed out waiting for the camera")

                continue

            index, timestamp, frame = item

            yield {
                "frame_index": index,
                "timestamp_seconds": timestamp,
                "frame": resize_to_fit(
                    frame, self.target_width, self.target_height
                ),
            }

            waiting_since = time.monotonic()

    def capture_fps(self):
        """Average rate at which the camera delivered frames."""
        if self.captured_frames < 2:
            return 0.0

        elapsed = self._last_time - self._start_time

        return (self.captured_frames - 1) / elapsed if elapsed > 0 else 0.0

    def close(self):
        """Stop capturing and release the camera."""
        self._stop.set()

        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

        self.cap = None

    def __enter__(self):
        return self.open()

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
