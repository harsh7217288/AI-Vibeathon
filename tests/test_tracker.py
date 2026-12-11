
from ai_engine.video.video_reader import VideoReader
from ai_engine.tracking.tracker import ObjectTracker

video_path = "sample_videos/sample_cctv.mp4"

tracker = ObjectTracker()

with VideoReader(video_path, frame_stride=5) as reader:

    for frame_data in reader.frames():

        frame = frame_data["frame"]

        tracks = tracker.track(frame)

        print(
            "Frame:", frame_data["frame_index"],
            "| Tracks:", tracks
        )
