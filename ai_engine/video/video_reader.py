import cv2
from pathlib import Path
from typing import Iterator, Optional


class VideoReader:
    """
    Reads prerecorded video files and extracts frames.

    Features:
    - Video validation
    - Metadata extraction
    - Frame extraction
    - Aspect-ratio-preserving frame resizing
    - Timestamp calculation
    - Configurable frame skipping
    """

    def __init__(
        self,
        video_path: str,
        target_width: int = 854,
        target_height: int = 480,
        frame_stride: int = 1
    ):
        self.video_path = Path(video_path)
        self.target_width = target_width
        self.target_height = target_height
        self.frame_stride = frame_stride

        self.cap: Optional[cv2.VideoCapture] = None

        if frame_stride < 1:
            raise ValueError("frame_stride must be at least 1")

        if target_width < 1 or target_height < 1:
            raise ValueError("Target dimensions must be positive")

    def open(self):
        """Open and validate the video."""

        if not self.video_path.is_file():
            raise FileNotFoundError(
                f"Video not found: {self.video_path}"
            )

        self.cap = cv2.VideoCapture(str(self.video_path))

        if not self.cap.isOpened():
            self.cap.release()
            self.cap = None
            raise RuntimeError("Unable to open video file")

        return self

    def get_metadata(self):
        """Return basic video metadata."""

        if self.cap is None or not self.cap.isOpened():
            raise RuntimeError("Video is not open")

        fps = self.cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(
            self.cap.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        duration = total_frames / fps if fps > 0 else None

        return {
            "source": str(self.video_path),
            "fps": fps,
            "total_frames": total_frames,
            "width": width,
            "height": height,
            "duration_seconds": duration
        }

    def frames(self) -> Iterator[dict]:
        """Extract selected, resized video frames."""

        if self.cap is None or not self.cap.isOpened():
            raise RuntimeError("Video is not open")

        metadata = self.get_metadata()
        fps = metadata["fps"]

        if fps <= 0:
            raise RuntimeError("Invalid video FPS")

        frame_index = 0

        while True:
            success, frame = self.cap.read()

            if not success:
                break

            current_index = frame_index
            frame_index += 1

            if current_index % self.frame_stride != 0:
                continue

            # --- Aspect-ratio-preserving resize ---
            # target_width / target_height now act as *maximum* bounds.
            # The frame is scaled uniformly so it fits inside that box.
            original_height, original_width = frame.shape[:2]

            scale = min(
                self.target_width / original_width,
                self.target_height / original_height
            )

            new_width = int(original_width * scale)
            new_height = int(original_height * scale)

            resized_frame = cv2.resize(
                frame,
                (new_width, new_height),
                interpolation=cv2.INTER_AREA
            )
            # --------------------------------------

            timestamp = current_index / fps

            yield {
                "frame_index": current_index,
                "timestamp_seconds": timestamp,
                "frame": resized_frame
            }

    def close(self):
        """Release video resources."""

        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def __enter__(self):
        return self.open()

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
